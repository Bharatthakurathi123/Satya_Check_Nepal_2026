import os
import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

import joblib

from config import MODEL_DIR


NEPALI_EMOTIONAL = [
    "भयावह",
    "खतरनाक",
    "सनसनी",
    "अविश्वसनीय",
    "चौंकाउने",
    "हैरान",
    "षड्यन्त्र",
    "धोका",
    "झुट",
    "नकली",
    "विवादास्पद",
    "हास्यास्पद",
    "क्रूर",
    "कट्टरपन्थी",
    "गद्दार",
    "चर्को",
]
NEPALI_VAGUE = [
    "एक सूत्रले भन्यो",
    "भनिएको छ",
    "सुनिएको छ",
    "कतिपयको भनाइ",
    "सूत्रहरूका अनुसार",
    "आलोचकहरूका अनुसार",
    "धेरैले विश्वास गर्छन्",
    "देखिन्छ",
]
ENGLISH_EMOTIONAL = [
    "shocking",
    "explosive",
    "bombshell",
    "outrageous",
    "unbelievable",
    "conspiracy",
    "exposed",
    "cover-up",
    "radical",
    "slammed",
    "blasted",
    "boasted",
    "propaganda",
    "racist",
    "leftist",
    "woke",
    "fascist",
    "marxist",
    "supremacist",
    "mob",
    "thugs",
    "fanatics",
    "cult",
    "dictator",
    "evil",
    "horrific",
    "ridiculous",
    "hysteria",
    "chaos",
    "draconian",
    "toxic",
    "smearing",
    "demonize",
    "blatant",
]
ENGLISH_VAGUE = [
    "sources say",
    "according to insiders",
    "reportedly",
    "it is claimed",
    "many people are saying",
    "alleged",
    "allegedly",
    "critics say",
    "many believe",
]

NEPALI_MODEL = MODEL_DIR / "nepali_bias_model.pkl"
ENGLISH_MODEL = MODEL_DIR / "english_bias_model.pkl"

# The TF-IDF classifiers are noisy: raw outputs sit around 0.35-0.56 for
# perfectly neutral text (sometimes HIGHER than for clickbait). Anything below
# this baseline is indistinguishable from noise.
ML_NEUTRAL_BASELINE = 0.45


@dataclass
class BiasResult:
    bias_score: float
    flags: list = field(default_factory=list)
    language_used: str = "ENGLISH"
    method: str = "rule-based"
    evidence_style_score: float | None = None
    evidence_flags: list = field(default_factory=list)


class BiasAnalyzer:
    def __init__(self):
        self.ml_ready = False
        self.nepali_clf = None
        self.english_clf = None
        self._load_models()

    def _load_models(self):
        try:
            if os.path.exists(NEPALI_MODEL) and os.path.exists(ENGLISH_MODEL):
                self.nepali_clf = joblib.load(NEPALI_MODEL)
                self.english_clf = joblib.load(ENGLISH_MODEL)
                self.ml_ready = True
                print("BiasAnalyzer: TF-IDF models loaded")
            else:
                print("BiasAnalyzer: models not found, using rule-based")
        except Exception as e:
            print(f"BiasAnalyzer load error: {e}")

    @staticmethod
    def _is_nepali(language: str) -> bool:
        return language in ["NEPALI", "ROMAN_NEPALI", "MIXED"]

    @staticmethod
    def _term_found(term: str, text: str, nepali: bool) -> bool:
        if nepali:
            # Nepali is agglutinative (षड्यन्त्रको, षड्यन्त्रमा…) — substring
            # matching is intentional.
            return term in text
        # English needs word boundaries: 'mob' must not match 'mobile',
        # 'woke' must not match 'awoken'.
        return re.search(rf'(?<!\w){re.escape(term)}(?!\w)', text) is not None

    def _rule_based(self, text, language, emitter=None):
        t = text.lower()
        nepali = self._is_nepali(language)
        flags = []
        score = 0.0
        emotional = NEPALI_EMOTIONAL if nepali else ENGLISH_EMOTIONAL
        vague = NEPALI_VAGUE if nepali else ENGLISH_VAGUE

        for w in emotional:
            if self._term_found(w, t, nepali):
                flags.append(f"emotional:{w}")
                score += 0.15
                if emitter:
                    emitter.emit_sync("bias_flag", category="emotional", word=w, language=language)

        for w in vague:
            if self._term_found(w, t, nepali):
                flags.append(f"vague:{w}")
                score += 0.20
                if emitter:
                    emitter.emit_sync("bias_flag", category="vague", word=w, language=language)

        return min(round(score, 3), 1.0), flags

    @staticmethod
    def _calibrate_ml(raw_score: float) -> float:
        """Map the classifier's raw output onto a 0-based scale."""
        return max(0.0, raw_score - ML_NEUTRAL_BASELINE) / (1.0 - ML_NEUTRAL_BASELINE)

    def analyze(self, claim: str, detected_language: str, emitter=None) -> BiasResult:
        rule_score, flags = self._rule_based(claim, detected_language, emitter)

        if not self.ml_ready:
            result = BiasResult(
                bias_score=rule_score,
                flags=flags,
                language_used=detected_language,
                method="rule-based",
            )
            if emitter:
                emitter.emit_sync(
                    "bias_score",
                    rule_score=rule_score,
                    ml_score=None,
                    combined_score=result.bias_score,
                    method=result.method,
                )
            return result

        try:
            clf = self.nepali_clf if self._is_nepali(detected_language) else self.english_clf

            proba = clf.predict_proba([claim])[0]
            ml_score = self._calibrate_ml(float(proba[1]))

            # The classifier is too noisy to create a penalty on its own —
            # it only amplifies what the lexicon already found, except when
            # it is far outside its noise band.
            if rule_score > 0:
                combined = round(min(1.0, rule_score + ml_score * 0.30), 3)
            elif ml_score >= 0.5:
                combined = round(ml_score * 0.5, 3)
            else:
                combined = 0.0

            result = BiasResult(
                bias_score=min(combined, 1.0),
                flags=flags,
                language_used=detected_language,
                method="TF-IDF+LR",
            )
            if emitter:
                emitter.emit_sync(
                    "bias_score",
                    rule_score=rule_score,
                    ml_score=ml_score,
                    combined_score=result.bias_score,
                    method=result.method,
                )
            return result
        except Exception as e:
            print(f"BiasAnalyzer ML error: {e}")
            result = BiasResult(
                bias_score=rule_score,
                flags=flags,
                language_used=detected_language,
                method="rule-based-fallback",
            )
            if emitter:
                emitter.emit_sync(
                    "bias_score",
                    rule_score=rule_score,
                    ml_score=None,
                    combined_score=result.bias_score,
                    method=result.method,
                )
            return result

    def analyze_evidence(self, evidence_list: list, emitter=None) -> tuple[float | None, list]:
        """Style-check the retrieved sources, not just the user's claim.

        'This claim is only supported by clickbait-styled sources' is a much
        stronger credibility cue than how the user happened to phrase their
        query. Returns (score 0-1, flags) or (None, []) without evidence.
        """
        if not evidence_list:
            return None, []

        per_item_scores = []
        flags = []
        for item in evidence_list[:8]:
            snippet = item.get("snippet") or (item.get("content") or "")[:300]
            text = f'{item.get("title", "")} {snippet}'
            if not text.strip():
                continue
            language = "NEPALI" if item.get("language") == "NE" else "ENGLISH"
            score, item_flags = self._rule_based(text, language)
            per_item_scores.append(min(score, 1.0))
            # Label flags with the source's hostname, not the full URL —
            # these strings render as UI chips and must stay short.
            raw_source = item.get("source") or item.get("url") or "source"
            source_name = (urlsplit(raw_source).hostname or raw_source).removeprefix("www.") if "//" in raw_source else raw_source
            flags.extend(f"{source_name} — {flag}" for flag in item_flags[:3])

        if not per_item_scores:
            return None, []

        average = sum(per_item_scores) / len(per_item_scores)
        # The share of styled sources matters more than average intensity:
        # one tabloid among five wire reports is fine; five tabloids are not.
        styled_share = sum(1 for score in per_item_scores if score >= 0.3) / len(per_item_scores)
        evidence_score = round(min(1.0, average * 0.5 + styled_share * 0.5), 3)

        if emitter:
            emitter.emit_sync(
                "evidence_style",
                evidence_style_score=evidence_score,
                styled_sources=sum(1 for score in per_item_scores if score >= 0.3),
                total_sources=len(per_item_scores),
                flags=flags[:8],
            )
        return evidence_score, flags[:8]
