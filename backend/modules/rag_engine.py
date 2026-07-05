# Gemini-backed claim verification: builds the request, streams the answer
# (re-emitting tokens to the live UI), and falls through a model list on
# failure. Parsing/sanitizing lives in modules/rag_response.py.

import json
from dataclasses import asdict

import google.generativeai as genai

from config import GEMINI_API_KEY
from modules.rag_response import (
    RAGResult,
    classify_exception,
    clean_json_response,
    extract_partial_result,
    parse_response_text,
)


class RAGEngine:
    def __init__(self):
        if GEMINI_API_KEY:
            genai.configure(api_key=GEMINI_API_KEY)
            self.model = genai.GenerativeModel("gemini-2.5-flash")
            # Tried in order when the primary model errors out.
            self.fallback_model_names = [
                "gemini-2.0-flash",
                "gemini-flash-latest",
            ]
            self.ready = True
        else:
            self.model = None
            self.fallback_model_names = []
            self.ready = False

    # ------------------------------------------------------------------
    # Canned results for unavailable / no-evidence situations
    # ------------------------------------------------------------------
    def _localized_unavailable_message(self, language: str) -> str:
        if language == "NEPALI":
            return (
                "एआई प्रमाणीकरण अस्थायी रूपमा उपलब्ध छैन किनभने मोडेलको कोटा "
                "सकिएको छ। प्रमाणहरू फेला परेका छन्, तर स्वचालित निष्कर्ष "
                "निकाल्न सकिएन।"
            )
        return (
            "AI verification is temporarily unavailable because the language "
            "model quota is exhausted. Evidence was retrieved, but automated "
            "verdict generation could not be completed."
        )

    def unavailable_result(self, language: str, error_code: str, detail: str | None = None) -> dict:
        message = self._localized_unavailable_message(language)
        if detail:
            print(f"RAG ENGINE: {error_code}: {detail}")

        return asdict(
            RAGResult(
                success=False,
                status="model_unavailable",
                error_code=error_code,
                error_message=message,
                verdict=None,
                confidence=None,
                reasoning=message,
                citations=[],
                recommendation=(
                    "केही समयपछि पुनः प्रयास गर्नुहोस्।"
                    if language == "NEPALI"
                    else "Please retry after the model quota resets."
                ),
            )
        )

    def fallback(self, language: str) -> dict:
        """Legitimate content fallback for cases where analysis ran with no evidence."""
        if language == "NEPALI":
            return asdict(
                RAGResult(
                    success=True,
                    status="ok",
                    error_code=None,
                    error_message=None,
                    verdict="अनिश्चित",
                    confidence=0.0,
                    reasoning="पर्याप्त प्रमाण भेटिएन।",
                    citations=[],
                    recommendation="विश्वसनीय स्रोतबाट जानकारी लिनुहोस्।",
                )
            )

        return asdict(
            RAGResult(
                success=True,
                status="ok",
                error_code=None,
                error_message=None,
                verdict="UNCERTAIN",
                confidence=0.0,
                reasoning="Insufficient evidence found to verify this claim.",
                citations=[],
                recommendation="Consult trusted news sources.",
            )
        )

    # ------------------------------------------------------------------
    # Delegates kept for callers/tests that use the old method names
    # ------------------------------------------------------------------
    def clean_json_response(self, text: str) -> str:
        return clean_json_response(text)

    def classify_exception(self, exc: Exception) -> str:
        return classify_exception(exc)

    def _extract_partial_result(self, text: str, language: str) -> dict | None:
        return extract_partial_result(text, language)

    # ------------------------------------------------------------------
    # Verification
    # ------------------------------------------------------------------
    def _build_prompt(self, prompt_data: dict, language: str) -> str:
        return f"""You are a bilingual fact-checking assistant.

LANGUAGE RULE: respond in {'Nepali (Devanagari)' if language == 'NEPALI' else 'English'}.

{prompt_data['user']}

IMPORTANT: Respond with ONLY valid JSON.
Start your response with {{ and end with }}.
No text before or after the JSON."""

    def _stream_text(self, model, prompt: str, emitter=None) -> str:
        """Run one generation attempt, streaming tokens to the live UI."""
        response = model.generate_content(
            prompt,
            generation_config={
                "temperature": 0.1,
                "top_p": 0.8,
                # Gemini 2.5 models spend output tokens on internal
                # "thinking" before the visible answer — a small budget
                # truncates the JSON mid-string and loses reasoning /
                # recommendation.
                "max_output_tokens": 4096,
                # Native JSON mode: no markdown fences, far fewer parse failures.
                "response_mime_type": "application/json",
            },
            stream=True,
        )

        try:
            chunks = iter(response)
        except TypeError:
            # Non-streaming response — treat it as one chunk.
            chunks = iter([response])

        text = ""
        for chunk in chunks:
            try:
                chunk_text = chunk.text
            except ValueError:
                # Thought-only / empty-part chunks raise on .text —
                # skip them instead of failing the whole attempt.
                continue
            if chunk_text:
                text += chunk_text
                if emitter:
                    emitter.emit_threadsafe("ai_chunk", text=chunk_text)
        return text

    def verify(self, prompt_data: dict, language: str, emitter=None) -> dict:
        if not self.ready:
            print("RAG ENGINE: not ready")
            return self.unavailable_result(language, "GEMINI_MODEL_NOT_FOUND", "Gemini API key is missing.")

        prompt = self._build_prompt(prompt_data, language)
        print(f"Sending to Gemini, prompt length: {len(prompt)}")

        models_to_try = [self.model] + [
            genai.GenerativeModel(model_name) for model_name in self.fallback_model_names
        ]
        model_errors = []

        for index, model in enumerate(models_to_try, start=1):
            text = ""
            model_name = getattr(model, "model_name", f"model_{index}")
            print(f"RAG ENGINE: trying model {model_name}")
            if emitter:
                emitter.emit_threadsafe("ai_model_trying", model_name=model_name)

            try:
                text = self._stream_text(model, prompt, emitter)
                print(f"Gemini raw: {repr(text[:300])}")
                parsed = parse_response_text(text, language)
                print(f"Parsed: verdict={parsed['verdict']}, confidence={parsed['confidence']}")
                self._emit_result(emitter, model_name, parsed)
                return parsed

            except json.JSONDecodeError as exc:
                # Try to salvage a usable verdict from the broken payload.
                print(f"JSON error: {exc}, text: {repr(text[:500])}")
                partial = extract_partial_result(text, language)
                if partial:
                    print("RAG ENGINE: extracted partial Gemini result")
                    self._emit_result(emitter, model_name, partial)
                    return partial
                model_errors.append(("GEMINI_JSON_PARSE_ERROR", str(exc)))

            except Exception as exc:
                error_code = classify_exception(exc)
                print(f"RAG ENGINE: {model_name} failed: {error_code}: {exc}")
                model_errors.append((error_code, str(exc)))
                continue

        if model_errors:
            # Quota errors dominate the final code so the UI can say "retry later".
            final_code = model_errors[-1][0]
            quota_codes = {"GEMINI_QUOTA_EXCEEDED", "GEMINI_RATE_LIMITED"}
            if any(code in quota_codes for code, _ in model_errors):
                final_code = "GEMINI_QUOTA_EXCEEDED"

            detail = " | ".join(f"{code}: {msg}" for code, msg in model_errors[-3:])
            print(f"RAG ENGINE: all models failed, status=model_unavailable, {detail}")
            return self.unavailable_result(language, final_code, detail)

        return self.unavailable_result(language, "GEMINI_UNKNOWN_ERROR", "No Gemini model attempts completed.")

    @staticmethod
    def _emit_result(emitter, model_name: str, parsed: dict) -> None:
        if not emitter:
            return
        emitter.emit_threadsafe("ai_model_used", model_name=model_name)
        emitter.emit_threadsafe(
            "ai_result",
            verdict=parsed["verdict"],
            confidence=parsed["confidence"],
            reasoning=parsed["reasoning"],
            citations=parsed["citations"],
            recommendation=parsed["recommendation"],
            style=parsed.get("style"),
        )
