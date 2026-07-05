# Claim → search-query expansion: extract entities and build the query fan-out.

import re


class QueryBuilderMixin:
    def extract_search_terms(self, claim: str) -> dict:
        """Pull people, organisations, and topic keywords out of the claim."""
        # Capitalised 2-3 word sequences are person-name candidates.
        person_candidates = re.findall(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2}\b", claim)
        org_words = {
            "board",
            "bureau",
            "court",
            "examination",
            "kathmandu",
            "national",
            "nepal",
            "police",
        }
        people = []
        for candidate in person_candidates:
            parts = candidate.lower().split()
            if candidate.lower().startswith("the "):
                continue
            # Sequences containing org words are institutions, not people.
            if any(part in org_words for part in parts):
                continue
            people.append(candidate)

        orgs = re.findall(
            r"\b(?:Nepal Police Cyber Bureau|Cyber Bureau|National Examination Board|NEB|Kathmandu District Court)\b",
            claim,
            flags=re.IGNORECASE,
        )
        keywords = []
        for phrase in [
            "exam leak",
            "question papers",
            "Grade 12",
            "National Examination Board",
            "Cyber Bureau",
            "Electronic Transactions Act",
            "WhatsApp",
            "Facebook Messenger",
            "Chabahil",
        ]:
            if phrase.lower() in claim.lower():
                keywords.append(phrase)

        seen = set()
        return {
            "people": [p for p in people if not (p in seen or seen.add(p))],
            "orgs": [o for o in orgs if not (o.lower() in seen or seen.add(o.lower()))],
            "keywords": keywords,
        }

    def build_news_queries(
        self,
        nepali_query: str,
        english_query: str,
        original_claim: str,
    ) -> list[str]:
        """Fan one claim out into up to 14 deduplicated search queries."""
        terms = self.extract_search_terms(original_claim)
        people = terms["people"]
        keywords = terms["keywords"]

        queries = []

        # Person-centric variants (plain + exact-phrase quoted).
        if people:
            plain_people = " ".join(people[:3])
            quoted_people = " ".join(f'"{person}"' for person in people[:3])
            queries.extend(
                [
                    plain_people,
                    quoted_people,
                    f"{plain_people} question paper",
                    f'{quoted_people} "question paper"',
                    f"{plain_people} Cyber Bureau",
                    f'{quoted_people} "Cyber Bureau"',
                ]
            )

        if keywords:
            queries.append(" ".join(keywords[:5]))

        if people and keywords:
            queries.append(f'"{people[0]}" {" ".join(keywords[:3])}')

        # The processed queries themselves + news-flavoured variants.
        queries.extend(
            [
                english_query,
                nepali_query,
                f"{english_query} latest news",
                f"{english_query} Nepal news",
            ]
        )

        # Note: per-outlet `site:` queries were removed — they multiplied the
        # request count ~8x for little gain (the news RSS already covers these
        # outlets), and dominated latency on non-Nepal claims.
        deduped = []
        seen = set()
        for query in queries:
            normalized = " ".join(query.split())
            if normalized and normalized not in seen:
                seen.add(normalized)
                deduped.append(normalized)
        return deduped[:6]
