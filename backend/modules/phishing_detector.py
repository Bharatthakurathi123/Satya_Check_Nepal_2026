# Phishing detection orchestrator.
#
# Owns the trained model and the verdict pipeline; all heavy lifting lives in
# the modules/phishing/ package (network, URL/content analysis, scoring).
# Public API: PhishingModelService, get_phishing_detector, FEATURE_COLUMNS.

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from config import MODEL_DIR
from modules.phishing import content_analysis, features, net, scoring, url_analysis
from modules.phishing.constants import CANONICAL_TRUSTED_DOMAINS, FEATURE_COLUMNS, MODEL_LABEL_MAP
from modules.phishing.domains import normalize_url, registered_domain_of
from modules.phishing.verdict import PhishingPrediction, build_trusted_prediction, verdict_for

MODEL_DIRECTORY = Path(MODEL_DIR) / 'phishing'
BEST_MODEL_PATH = MODEL_DIRECTORY / 'best_model.pkl'
FALLBACK_MODEL_PATH = MODEL_DIRECTORY / 'random_forest.pkl'
MODEL_METADATA_PATH = MODEL_DIRECTORY / 'metadata.json'


class PhishingModelService:
    def __init__(self) -> None:
        self.model_bundle = self._load_bundle()
        self.model = self.model_bundle['model']
        self.feature_columns = self.model_bundle.get('feature_columns', FEATURE_COLUMNS)
        self.model_name = self.model_bundle.get('model_name', 'unknown')
        self.metadata = self._load_metadata()

    # ------------------------------------------------------------------
    # Model loading
    # ------------------------------------------------------------------
    def _load_bundle(self) -> dict[str, Any]:
        candidates = [BEST_MODEL_PATH, FALLBACK_MODEL_PATH]
        for candidate in candidates:
            if candidate.exists():
                bundle = joblib.load(candidate)
                if isinstance(bundle, dict) and 'model' in bundle:
                    return bundle
                # Bare estimator pickle — wrap it in the bundle shape.
                return {
                    'model': bundle,
                    'model_name': candidate.stem,
                    'feature_columns': FEATURE_COLUMNS,
                }
        raise FileNotFoundError(
            f'No phishing model bundle found in {MODEL_DIRECTORY}. Run training/scripts/train_phishing.py first.'
        )

    def _load_metadata(self) -> dict[str, Any]:
        if MODEL_METADATA_PATH.exists():
            with MODEL_METADATA_PATH.open('r', encoding='utf-8') as handle:
                return json.load(handle)
        return {}

    # ------------------------------------------------------------------
    # Thin delegates — keep the analysis callable from the service (and
    # from tests) while the implementations live in modules/phishing/.
    # ------------------------------------------------------------------
    @staticmethod
    def _normalize_url(value: str) -> tuple[str, str | None, str]:
        return normalize_url(value)

    @staticmethod
    def _registered_domain(hostname: str) -> str:
        return registered_domain_of(hostname)

    def _analyze_url(self, normalized_url: str, hostname: str, redirects: list[str]) -> dict[str, Any]:
        return url_analysis.analyze_url(normalized_url, hostname, redirects)

    def _analyze_brand(self, soup, normalized_url: str, hostname: str) -> dict[str, Any]:
        return content_analysis.analyze_brand(soup, normalized_url, hostname)

    def _analyze_content(self, soup, normalized_url: str, hostname: str) -> dict[str, Any]:
        return content_analysis.analyze_content(soup, normalized_url, hostname)

    def _inspect_ssl_certificate(self, page_url: str) -> dict[str, Any]:
        return net.inspect_ssl_certificate(page_url)

    def _signal_probability(self, feature_values: dict[str, int], context: dict[str, Any]) -> float:
        return scoring.signal_probability(feature_values, context)

    @staticmethod
    def _resolve_final_probability(phishing_probability: float, signal_probability: float) -> float:
        return scoring.resolve_final_probability(phishing_probability, signal_probability)

    def extract_features(self, url: str, on_event=None) -> tuple[dict[str, int], dict[str, Any]]:
        return features.extract_features(url, on_event)

    # ------------------------------------------------------------------
    # Trusted allowlist
    # ------------------------------------------------------------------
    def _is_canonical_trusted_host(self, hostname: str) -> bool:
        """Exact canonical host match only — subdomains still get analysed."""
        hostname = hostname.lower().strip('.')
        registered_domain = registered_domain_of(hostname)
        if hostname in CANONICAL_TRUSTED_DOMAINS:
            return True
        if hostname.startswith('www.') and hostname[4:] in CANONICAL_TRUSTED_DOMAINS:
            return True
        return registered_domain in CANONICAL_TRUSTED_DOMAINS and hostname == registered_domain

    def _trusted_prediction(
        self,
        url: str,
        normalized_url: str,
        domain: str,
        registered_domain: str,
    ) -> PhishingPrediction:
        return build_trusted_prediction(normalized_url, domain, registered_domain, self.model_name, self.feature_columns)

    # ------------------------------------------------------------------
    # Main prediction flow
    # ------------------------------------------------------------------
    def _model_probability(self, feature_values: dict[str, int]) -> tuple[float, dict[str, float]]:
        """Run the trained classifier; class -1 = phishing, 1 = legitimate."""
        row = pd.DataFrame([{column: feature_values[column] for column in self.feature_columns}])
        model = self.model

        if hasattr(model, 'predict_proba'):
            probabilities = model.predict_proba(row)[0]
            class_labels = list(getattr(model, 'classes_', []))
            class_probabilities = {
                str(class_label): float(probabilities[index])
                for index, class_label in enumerate(class_labels)
            }
            if -1 in class_labels:
                phishing_probability = float(probabilities[class_labels.index(-1)])
            else:
                phishing_probability = float(max(probabilities))
            return phishing_probability, class_probabilities

        if hasattr(model, 'decision_function'):
            score = float(model.decision_function(row)[0])
            phishing_probability = 1 / (1 + pow(2.718281828, score))
            return phishing_probability, {'-1': phishing_probability, '1': 1 - phishing_probability}

        predicted_class = int(model.predict(row)[0])
        phishing_probability = 1.0 if predicted_class == -1 else 0.0
        return phishing_probability, {'-1': phishing_probability, '1': 1 - phishing_probability}

    def predict_url(self, url: str, on_event=None) -> PhishingPrediction:
        normalized_url, domain, hostname = normalize_url(url)
        registered_domain = registered_domain_of(hostname)
        if on_event:
            on_event(
                'url_normalized',
                normalized_url=normalized_url,
                domain=domain,
                hostname=hostname,
                registered_domain=registered_domain,
            )

        # Allowlist short-circuit (exact canonical hosts only).
        is_trusted = bool(normalized_url and domain and self._is_canonical_trusted_host(hostname))
        if on_event:
            on_event('allowlist_check', is_trusted=is_trusted)
        if is_trusted:
            return self._trusted_prediction(url, normalized_url, domain, registered_domain)

        # Full pipeline: fetch + analyse → ML → rules → blend.
        feature_values, context = features.extract_features(url, on_event)
        phishing_probability, class_probabilities = self._model_probability(feature_values)

        model_label = MODEL_LABEL_MAP.get(self.model_name, self.model_name.replace('_', ' ').title())
        if on_event:
            on_event(
                'ml_prediction',
                model_name=self.model_name,
                model_label=model_label,
                class_probabilities=class_probabilities,
                phishing_probability=phishing_probability,
            )

        signal_probability = scoring.signal_probability(feature_values, context)
        if on_event:
            on_event('signal_score', signal_probability=signal_probability)

        final_probability = scoring.resolve_final_probability(phishing_probability, signal_probability)
        if on_event:
            on_event(
                'final_blend',
                phishing_probability=phishing_probability,
                signal_probability=signal_probability,
                final_probability=final_probability,
            )

        risk_score = round(final_probability * 100, 1)
        confidence = round(final_probability, 2)

        # Risk bands → verdict + user-facing advice.
        verdict, recommendation = verdict_for(final_probability)

        # Lead the reasoning with the strongest human-readable signals.
        reasoning_parts = context['signals'][:4]
        if not reasoning_parts:
            reasoning_parts = ['No strong phishing indicators were triggered by the extracted features.']
        reasoning_parts.append(f'Model probability: {phishing_probability:.2f}.')
        reasoning_parts.append(f'Signal score: {signal_probability:.2f}.')
        reasoning_parts.append(f'Final score: {final_probability:.2f}.')
        reasoning = ' '.join(reasoning_parts)

        if on_event:
            on_event(
                'verdict_computed',
                verdict=verdict,
                risk_score=risk_score,
                confidence=confidence,
                recommendation=recommendation,
                reasoning=reasoning,
            )

        return PhishingPrediction(
            verdict=verdict,
            probability=phishing_probability,
            risk_score=risk_score,
            confidence=confidence,
            reasoning=reasoning,
            recommendation=recommendation,
            signals=context['signals'],
            feature_values=feature_values,
            normalized_url=context['normalized_url'],
            domain=context['domain'],
            model_name=self.model_name,
            model_label=model_label,
            page_fetch_status=context['fetch_status'],
            class_probabilities=class_probabilities,
            signal_probability=signal_probability,
            final_probability=final_probability,
            fetch_metrics=context['fetch_metrics'],
            analysis=context['analysis'],
        )


# Singleton accessor — the model bundle is loaded once per process.
_PHISHING_DETECTOR: PhishingModelService | None = None


def get_phishing_detector() -> PhishingModelService:
    global _PHISHING_DETECTOR
    if _PHISHING_DETECTOR is None:
        _PHISHING_DETECTOR = PhishingModelService()
    return _PHISHING_DETECTOR
