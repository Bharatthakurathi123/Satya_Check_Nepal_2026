import re
from dataclasses import dataclass

from langdetect import LangDetectException, detect


@dataclass
class ProcessedInput:
    original_text: str
    detected_language: str
    nepali_query: str
    english_query: str
    entities: list[str]
    cleaned_text: str


class InputProcessor:
    ROMAN_NEPALI_WORDS = [
        "garna",
        "gareko",
        "bhayo",
        "thiyo",
        "huncha",
        "haina",
        "hajur",
        "tapai",
        "malai",
        "timro",
        "mero",
        "kasto",
        "ramro",
        "naramro",
        "desh",
        "sarkar",
        "manchhe",
        "kura",
        "gayo",
        "aaunu",
        "jaanu",
        "bhanne",
        "garnu",
        "rajdhani",
        "ho",
        "nepal",
        "kathmandu",
        "ko",
        "ma",
        "cha",
        "chha",
        "kina",
        "kasari",
        "kahile",
        "kaha",
        "badi",
        "ghati",
        "aaja",
        "voli",
        "bholi",
        "asti",
        "pani",
        "lai",
        "le",
        "yo",
        "tyo",
        "ke",
        "kina",
        "jati",
        "sabai",
        "janata",
        "neta",
        "samachar",
        "satya",
        "jhut",
        "sacho",
    ]

    def _detect_language_detailed(self, text: str) -> tuple:
        reasoning = {
            "total_chars": len(text),
            "devanagari_chars": 0,
            "devanagari_ratio": 0.0,
            "ascii_ratio": 0.0,
            "roman_nepali_hits": [],
            "langdetect_result": None,
            "matched_rule": None,
        }

        total_chars = len(text)
        if total_chars == 0:
            reasoning["matched_rule"] = "empty text -> ENGLISH"
            return "ENGLISH", reasoning

        devanagari_chars = len(re.findall(r"[\u0900-\u097F]", text))
        devanagari_ratio = devanagari_chars / total_chars
        reasoning["devanagari_chars"] = devanagari_chars
        reasoning["devanagari_ratio"] = round(devanagari_ratio, 3)

        if devanagari_ratio > 0.5:
            reasoning["matched_rule"] = "devanagari ratio > 0.5 -> NEPALI"
            return "NEPALI", reasoning

        if 0.2 <= devanagari_ratio <= 0.5:
            reasoning["matched_rule"] = "devanagari ratio between 0.2 and 0.5 -> MIXED"
            return "MIXED", reasoning

        ascii_chars = sum(1 for char in text if ord(char) < 128)
        ascii_ratio = ascii_chars / total_chars
        reasoning["ascii_ratio"] = round(ascii_ratio, 3)

        if ascii_ratio > 0.9:
            words = set(re.findall(r"\b[a-zA-Z]+\b", text.lower()))
            generic_terms = {"nepal", "kathmandu"}
            roman_nepali_hits = [
                word
                for word in self.ROMAN_NEPALI_WORDS
                if word in words and word not in generic_terms
            ]
            reasoning["roman_nepali_hits"] = roman_nepali_hits
            if len(roman_nepali_hits) >= 2:
                reasoning["matched_rule"] = (
                    "ascii ratio > 0.9 and >= 2 roman-Nepali words matched -> ROMAN_NEPALI"
                )
                return "ROMAN_NEPALI", reasoning

        try:
            detected = detect(text)
            reasoning["langdetect_result"] = detected
            if detected == "ne":
                reasoning["matched_rule"] = "langdetect detected 'ne' -> NEPALI"
                return "NEPALI", reasoning
        except LangDetectException:
            pass

        reasoning["matched_rule"] = "no other rule matched -> ENGLISH"
        return "ENGLISH", reasoning

    def detect_language(self, text: str) -> str:
        return self._detect_language_detailed(text)[0]

    def extract_entities(self, text: str, language: str) -> list[str]:
        matches = re.findall(r"\b[A-Z][a-zA-Z]+\b|\d+|[\u0900-\u097F]{2,}", text)
        entities = []
        seen = set()

        for match in matches:
            if match not in seen:
                entities.append(match)
                seen.add(match)
            if len(entities) == 10:
                break

        return entities

    def clean_for_analysis(self, text: str, language: str) -> str:
        return re.sub(r"\s+", " ", text).strip()

    def generate_search_queries(self, text: str, language: str) -> dict:
        def extract_keywords(t: str) -> str:
            nepali_particles = [
                "को",
                "का",
                "की",
                "ले",
                "लाई",
                "मा",
                "बाट",
                "सँग",
                "भन्दा",
                "देखि",
                "सम्म",
                "हो",
                "छ",
                "थियो",
                "भयो",
                "गर्यो",
                "छैन",
                "हुन्छ",
                "गर्नुहोस्",
                "भनेको",
                "गरेको",
            ]

            roman_particles = [
                "le",
                "ko",
                "ka",
                "ki",
                "lai",
                "ma",
                "bata",
                "sang",
                "bhanda",
                "dekhi",
                "samma",
                "ho",
                "cha",
                "thiyo",
                "bhayo",
                "garyo",
                "chaina",
                "huncha",
                "bhanneko",
                "gareko",
                "sakyo",
                "le",
                "pani",
                "maanchhe",
                "manchhe",
                "maarisakyo",
                "marisakyo",
            ]

            result = t
            mortality_pattern = re.search(
                r"\b(maarisakyo|marisakyo|maryo|mareko|marne|maryo)\b",
                t.lower(),
            )
            for particle in nepali_particles:
                result = result.replace(particle + " ", " ")

            words = result.split()
            filtered = []
            for word in words:
                word_lower = word.lower()
                if word_lower not in roman_particles and len(word) > 1:
                    filtered.append(word)

            if mortality_pattern and "deaths" not in [word.lower() for word in filtered]:
                filtered.append("deaths")

            return " ".join(filtered[:6])

        keywords = extract_keywords(text)

        if language == "ENGLISH":
            return {
                "nepali_query": keywords,
                "english_query": keywords,
            }

        if language == "NEPALI":
            return {
                "nepali_query": keywords,
                "english_query": keywords,
            }

        if language == "ROMAN_NEPALI":
            return {
                "nepali_query": keywords,
                "english_query": keywords,
            }

        return {
            "nepali_query": keywords,
            "english_query": keywords,
        }

    def build_fact_check_query(self, text: str, language: str) -> str:
        """
        Builds an optimized fact-checking search query.
        Appends 'fact check' or 'तथ्य जाँच' to help find
        fact-checking articles.
        """
        base = self.generate_search_queries(text, language)
        english = base["english_query"]

        numbers = re.findall(r"\d+(?:,\d+)*(?:\.\d+)?", text)
        number_str = " ".join(numbers[:2]) if numbers else ""

        if language == "NEPALI":
            return f"{english} {number_str}".strip()

        return f"{english} {number_str} fact check".strip()

    def process(self, text: str, emitter=None) -> ProcessedInput:
        detected_language, reasoning = self._detect_language_detailed(text)
        cleaned_text = self.clean_for_analysis(text, detected_language)
        queries = self.generate_search_queries(text, detected_language)
        entities = self.extract_entities(text, detected_language)

        if emitter:
            emitter.emit_sync(
                "language_detected",
                detected_language=detected_language,
                reasoning=reasoning,
                nepali_query=queries["nepali_query"],
                english_query=queries["english_query"],
                entities=entities,
            )

        return ProcessedInput(
            original_text=text,
            detected_language=detected_language,
            nepali_query=queries["nepali_query"],
            english_query=queries["english_query"],
            entities=entities,
            cleaned_text=cleaned_text,
        )
