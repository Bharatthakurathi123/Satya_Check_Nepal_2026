AI_STYLE_SCORES = {"NEUTRAL": 0.0, "EMOTIVE": 0.5, "SENSATIONAL": 0.9}


class Aggregator:
    @staticmethod
    def effective_bias(bias_result, rag_result: dict) -> float:
        """Blend the three style signals into one penalty input.

        AI judgement (best, bilingual) > evidence style (what kind of sources
        carry this claim) > local claim-style scan. Weights renormalise when a
        component is unavailable, so behaviour degrades gracefully.
        """
        components = [(float(bias_result.bias_score), 0.2)]

        evidence_style = getattr(bias_result, "evidence_style_score", None)
        if evidence_style is not None:
            components.append((float(evidence_style), 0.3))

        ai_style = AI_STYLE_SCORES.get(str(rag_result.get("style") or "").upper())
        if ai_style is not None:
            components.append((ai_style, 0.5))

        total_weight = sum(weight for _, weight in components)
        return round(sum(value * weight for value, weight in components) / total_weight, 3)

    def localize_verdict(self, verdict: str, language: str) -> str:
        if language == "NEPALI":
            mapping = {
                "VERIFIED": "प्रमाणित",
                "LIKELY TRUE": "सम्भवतः सत्य",
                "UNCERTAIN": "अनिश्चित",
                "LIKELY MISLEADING": "भ्रामक हुन सक्छ",
                "FALSE": "गलत",
                "NOT VERIFIED": "प्रमाणित छैन",
                "SYSTEM_UNAVAILABLE": "प्रणाली उपलब्ध छैन",
            }
        else:
            mapping = {
                "VERIFIED": "VERIFIED",
                "LIKELY TRUE": "LIKELY TRUE",
                "UNCERTAIN": "UNCERTAIN",
                "LIKELY MISLEADING": "LIKELY MISLEADING",
                "FALSE": "FALSE",
                "NOT VERIFIED": "NOT VERIFIED",
                "SYSTEM_UNAVAILABLE": "SYSTEM_UNAVAILABLE",
            }
        return mapping.get(verdict.upper(), verdict)

    def compute_final(
        self,
        rag_result: dict,
        bias_result,
        source_score: float,
        language: str,
        emitter=None,
    ) -> dict:
        bias_score = self.effective_bias(bias_result, rag_result)
        rag_status = rag_result.get("status", "ok" if rag_result.get("verdict") else "error")
        weights = {"rag": 0.50, "source": 0.30, "bias": 0.20}

        if rag_status != "ok":
            if emitter:
                emitter.emit_sync(
                    "score_breakdown",
                    rag_confidence=None,
                    source_score=source_score,
                    bias_score=bias_score,
                    weights=weights,
                    final_score=None,
                    floor_applied=False,
                )
            return {
                "status": rag_status,
                "error_code": rag_result.get("error_code"),
                "error_message": rag_result.get("error_message"),
                "ai_available": False,
                "verdict": self.localize_verdict("SYSTEM_UNAVAILABLE", language),
                "final_score": None,
                "confidence": None,
                "reasoning": rag_result.get("reasoning") or rag_result.get("error_message", ""),
                "citations": rag_result.get("citations", []),
                "recommendation": rag_result.get("recommendation", ""),
                "breakdown": {
                    "rag_confidence": None,
                    "source_score": source_score,
                    "bias_score": bias_score,
                    "bias_flags": bias_result.flags,
                    "claim_style_score": float(bias_result.bias_score),
                    "evidence_style_score": getattr(bias_result, "evidence_style_score", None),
                    "evidence_style_flags": getattr(bias_result, "evidence_flags", []),
                    "ai_style": rag_result.get("style"),
                    "ai_style_notes": rag_result.get("style_notes", ""),
                },
            }

        rag_conf = float(rag_result.get("confidence", 0.0))

        final_score = round(
            (rag_conf * 0.50)
            + (source_score * 0.30)
            + ((1 - bias_score) * 0.20),
            3,
        )

        raw_verdict = rag_result.get("verdict", "UNCERTAIN")

        floor_applied = False

        if raw_verdict.upper() in ["VERIFIED", "LIKELY TRUE"]:
            floored = max(final_score, 0.60)
            if floored != final_score:
                floor_applied = True
            final_score = floored

        if raw_verdict.upper() == "FALSE":
            floored = max(final_score, 0.65)
            if floored != final_score:
                floor_applied = True
            final_score = floored

        localized = self.localize_verdict(raw_verdict, language)

        if emitter:
            emitter.emit_sync(
                "score_breakdown",
                rag_confidence=rag_conf,
                source_score=source_score,
                bias_score=bias_score,
                weights=weights,
                final_score=final_score,
                floor_applied=floor_applied,
            )

        return {
            "status": "ok",
            "error_code": None,
            "error_message": None,
            "ai_available": True,
            "verdict": localized,
            "final_score": final_score,
            "confidence": rag_conf,
            "reasoning": rag_result.get("reasoning", ""),
            "citations": rag_result.get("citations", []),
            "recommendation": rag_result.get("recommendation", ""),
            "breakdown": {
                "rag_confidence": rag_conf,
                "source_score": source_score,
                "bias_score": bias_score,
                "bias_flags": bias_result.flags,
                "claim_style_score": float(bias_result.bias_score),
                "evidence_style_score": getattr(bias_result, "evidence_style_score", None),
                "evidence_style_flags": getattr(bias_result, "evidence_flags", []),
                "ai_style": rag_result.get("style"),
                "ai_style_notes": rag_result.get("style_notes", ""),
            },
        }
