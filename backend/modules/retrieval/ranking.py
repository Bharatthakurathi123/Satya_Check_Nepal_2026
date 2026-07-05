# URL normalization + relevance ranking of retrieved evidence.

import re
from urllib.parse import parse_qs, unquote, urlparse

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


class EvidenceRankerMixin:
    # Trusted Nepali news outlets — small relevance boost.
    NEWS_DOMAINS = [
        "english.nepalnews.com",
        "ekantipur.com",
        "risingnepaldaily.com",
        "radionepalonline.com",
        "english.arthasarokar.com",
        "laganinews.com",
        "myrepublica.nagariknetwork.com",
        "thehimalayantimes.com",
        "onlinekhabar.com",
        "kathmandupost.com",
    ]
    # Social platforms — heavy penalty (claims, not evidence).
    SOCIAL_DOMAINS = {
        "facebook.com",
        "instagram.com",
        "x.com",
        "twitter.com",
        "tiktok.com",
        "youtube.com",
    }

    # Major Nepali places (districts, cities, provinces) used to keep evidence
    # on-topic for location claims: a claim about Pokhara should not be "verified"
    # with an article about Delhi. Both romanized and Devanagari forms.
    NEPALI_PLACES = {
        "nepal", "pokhara", "kathmandu", "ktm", "lalitpur", "patan", "bhaktapur",
        "biratnagar", "birgunj", "dharan", "butwal", "nepalgunj", "janakpur",
        "hetauda", "dhangadhi", "itahari", "bharatpur", "ghorahi", "tulsipur",
        "damak", "kirtipur", "gorkha", "chitwan", "lumbini", "mustang", "manang",
        "solukhumbu", "ilam", "jhapa", "morang", "sunsari", "kaski", "rupandehi",
        "banke", "bardiya", "dang", "surkhet", "doti", "jumla", "humla", "mugu",
        "dolpa", "taplejung", "dhankuta", "udayapur", "sindhuli", "dhading",
        "nuwakot", "rasuwa", "sindhupalchok", "dolakha", "ramechhap", "okhaldhunga",
        "khotang", "bhojpur", "sankhuwasabha", "makwanpur", "parsa", "bara",
        "rautahat", "sarlahi", "mahottari", "dhanusha", "siraha", "saptari",
        "kavre", "kavrepalanchok", "palpa", "syangja", "baglung", "myagdi",
        "parbat", "gulmi", "arghakhanchi", "tanahun", "lamjung",
        "koshi", "madhesh", "bagmati", "gandaki", "karnali", "sudurpaschim",
        "पोखरा", "काठमाडौं", "काठमाडौँ", "नेपाल", "ललितपुर", "भक्तपुर",
        "विराटनगर", "धरान", "वीरगंज", "चितवन", "लुम्बिनी",
    }

    # Common/temporal words excluded when picking a claim's distinctive terms.
    STOPWORDS = {
        "the", "a", "an", "and", "or", "but", "in", "on", "at", "of", "to", "for",
        "with", "by", "from", "is", "are", "was", "were", "be", "been", "being",
        "it", "its", "this", "that", "these", "those", "there", "here", "has",
        "have", "had", "will", "would", "can", "could", "did", "does", "do",
        "yesterday", "today", "tomorrow", "day", "days", "week", "weeks", "month",
        "months", "year", "years", "time", "morning", "evening", "night", "ago",
        "said", "says", "news", "latest", "report", "reported",
    }

    def normalize_url(self, url: str) -> str:
        """Strip tracking params/fragments; unwrap Bing redirect URLs."""
        if not url:
            return ""
        parsed = urlparse(url)
        if parsed.netloc.lower() in {"www.bing.com", "bing.com"}:
            target = parse_qs(parsed.query).get("url", [""])[0]
            if target:
                return self.normalize_url(unquote(target))
        return parsed._replace(query="", fragment="").geturl().rstrip("/")

    def _tokens(self, text: str) -> set:
        """Lowercased word tokens (Latin + Devanagari)."""
        return set(re.findall(r"[a-zऀ-ॿ]+", text.lower()))

    def claim_places(self, claim: str) -> set:
        """Nepali places named in the claim (e.g. {'pokhara'})."""
        return self.NEPALI_PLACES & self._tokens(claim)

    def salient_terms(self, claim: str) -> set:
        """Distinctive content words of the claim (≥4 chars, non-stopword)."""
        return {t for t in self._tokens(claim) if len(t) >= 4 and t not in self.STOPWORDS}

    def rank_evidence(self, claim: str, evidence_list: list) -> list:
        """Rank evidence by char-ngram TF-IDF similarity to the claim, then
        anchor on the claim's *meaning*, not just word overlap.

        Char ngrams (3-5) work across Devanagari and English without tokenisation.
        Boosts: trusted outlet, publish date, claim's people/places/key terms.
        Penalties: social platforms; and crucially, evidence about a DIFFERENT
        place than the claim is flagged off-topic (so "rain in Pokhara" is not
        backed by an article about Delhi).
        """
        if not evidence_list:
            return []

        documents = [claim] + [
            f"{item.get('title', '')} {item.get('content', '')}"
            for item in evidence_list
        ]

        try:
            vectorizer = TfidfVectorizer(
                analyzer="char_wb",
                ngram_range=(3, 5),
                max_features=30000,
                sublinear_tf=True,
            )
            matrix = vectorizer.fit_transform(documents)
            scores = cosine_similarity(matrix[0:1], matrix[1:]).flatten()
        except ValueError:
            # Degenerate corpus (e.g. all-empty docs) — neutral scores.
            scores = [0.0 for _ in evidence_list]

        places = self.claim_places(claim)
        salient = self.salient_terms(claim)
        people = self.extract_search_terms(claim)["people"]

        for item, score in zip(evidence_list, scores):
            domain = urlparse(item.get("url", "")).netloc.lower().removeprefix("www.")
            trusted_news_boost = 0.05 if domain in self.NEWS_DOMAINS else 0.0
            freshness_boost = 0.03 if item.get("published") else 0.0
            social_penalty = 0.35 if domain in self.SOCIAL_DOMAINS else 0.0
            searchable = f"{item.get('title', '')} {item.get('content', '')}".lower()
            item_tokens = self._tokens(searchable)

            # Location gate: if the claim names a Nepali place, evidence that
            # never mentions any of those places is about somewhere else.
            off_topic = False
            place_boost = 0.0
            if places:
                place_hits = len(places & item_tokens)
                if place_hits == 0:
                    score *= 0.15
                    off_topic = True
                else:
                    place_boost = min(place_hits * 0.12, 0.3)

            # Distinctive claim terms (e.g. "rained") — reward overlap; when there
            # is no place anchor, evidence matching none is likely off-topic.
            salient_boost = 0.0
            if salient:
                salient_hits = sum(1 for term in salient if term in searchable)
                salient_boost = min(salient_hits * 0.05, 0.2)
                if salient_hits == 0 and not places:
                    score *= 0.4

            # Evidence that never mentions the claim's people is probably
            # about something else entirely.
            people_boost = 0.0
            if people:
                matches = sum(1 for person in people if person.lower() in searchable)
                people_boost = min(matches * 0.12, 0.3)
                if matches == 0:
                    score *= 0.55

            relevance = (
                score + trusted_news_boost + freshness_boost
                + place_boost + salient_boost + people_boost
            )
            item["relevance"] = float(round(max(min(relevance, 1.0) - social_penalty, 0.0), 4))
            item["off_topic"] = off_topic

        return sorted(evidence_list, key=lambda item: item["relevance"], reverse=True)
