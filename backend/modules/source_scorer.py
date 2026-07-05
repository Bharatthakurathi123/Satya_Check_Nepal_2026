import pandas as pd
import tldextract
from urllib.parse import urlparse

from config import DATA_DIR


class SourceScorer:
    def __init__(self):
        scores_path = DATA_DIR / "source_scores.csv"
        scores_df = pd.read_csv(scores_path)
        self.score_map = dict(zip(scores_df["domain"], scores_df["score"]))

    def score_url(self, url: str) -> float:
        parsed = urlparse(url)
        host = parsed.netloc.lower().removeprefix("www.")
        path_domain = f"{host}{parsed.path}".rstrip("/")

        if path_domain in self.score_map:
            return float(self.score_map[path_domain])

        if host in self.score_map:
            return float(self.score_map[host])

        extracted = tldextract.extract(url)
        domain = f"{extracted.domain}.{extracted.suffix}"

        if domain in self.score_map:
            return float(self.score_map[domain])

        fallbacks = {
            "gov.np": 0.92,
            "gov": 0.90,
            "edu.np": 0.88,
            "edu": 0.87,
            "org.np": 0.72,
            "org": 0.68,
            "com.np": 0.55,
            "com": 0.58,
            "net": 0.55,
            "io": 0.50,
        }

        return float(fallbacks.get(extracted.suffix, 0.45))

    def score_evidence_list(self, evidence_list: list[dict], emitter=None) -> float:
        if not evidence_list:
            return 0.0

        scores = []
        for item in evidence_list:
            score = self.score_url(item["url"])
            scores.append(score)
            if emitter:
                emitter.emit_sync("source_scored", url=item["url"], score=score)

        average = float(round(sum(scores) / len(scores), 3))
        if emitter:
            emitter.emit_sync("source_score_avg", average=average)

        return average
