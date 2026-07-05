# Model Training Methodology

This document describes how the two ML model families used by the backend were
built: the **bias-detection models** (`training/models/english_bias_model.pkl`,
`training/models/nepali_bias_model.pkl`) used by
`backend/modules/bias_analyzer.py`, and the **phishing-detection model**
(`training/models/phishing/best_model.pkl`) used by
`backend/modules/phishing_detector.py`.

The original training scripts and intermediate datasets were removed from the
repo to keep it lightweight (~98MB of raw/processed data and per-classifier
model variants the backend never loads). Everything below is written so the
pipeline can be **reproduced from scratch** — the full source of each script is
included.

Only the artifacts the backend actually loads at runtime are kept in
`training/models/`:

```
training/models/
├── english_bias_model.pkl     TF-IDF + LogisticRegression (English)
├── nepali_bias_model.pkl       TF-IDF + LogisticRegression (Nepali)
├── training_metadata.json      F1 scores + training notes for the bias models
└── phishing/
    ├── best_model.pkl          RandomForest (best of 6 classifiers)
    └── metadata.json           per-classifier metrics + dataset info
```

---

## 1. Bias detection models (English + Nepali)

**Goal:** given a sentence (the user's claim), estimate `P(biased)` — i.e. how
loaded/opinionated/sensational the writing style is, independent of whether the
claim is factually true. This feeds into `BiasAnalyzer` (see
[ARCHITECTURE.md](ARCHITECTURE.md#3-biasanalyzer--writing-style-bias-score)),
which blends it 60/40 with a rule-based lexicon score.

### 1.1 Dataset: BABE

The **BABE** (Bias Annotations By Experts) dataset
(`mediabiasgroup/BABE` on Hugging Face) — 4,121 English news sentences,
each expert-labeled `binary_label` (0 = non-biased, 1 = biased), plus a
`biased_words` column listing the specific words/phrases annotators flagged
as loaded.

### 1.2 Step 1 — `prepare_english.py`: download & process BABE

Downloads the BABE train/test parquet splits, concatenates and de-duplicates
them (4,121 rows), and writes:

- `training/data/processed/english_training.csv` — columns `text,
  binary_label`
- `training/data/processed/english_biased_words.json` — top 100
  most-frequent words/phrases from the `biased_words` column of biased
  (`label==1`) rows, filtered against a stopword list, length ≥ 3,
  alphabetic only. (Used as a reference list when curating the rule-based
  `ENGLISH_EMOTIONAL`/`ENGLISH_VAGUE` lexicons in `bias_analyzer.py`.)

```python
import json
import re
from collections import Counter
from pathlib import Path

import pandas as pd
import requests


BASE_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = BASE_DIR / "data" / "processed"
RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
RAW_DIR.mkdir(parents=True, exist_ok=True)

BABE_BASE_URL = "https://huggingface.co/datasets/mediabiasgroup/BABE/resolve/main/data"
SPLITS = {
    "train": "train-00000-of-00001.parquet",
    "test": "test-00000-of-00001.parquet",
}

STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "is", "are",
    "was", "were", "be", "been", "by", "with", "as", "at", "it", "this",
    "that", "from", "his", "her", "its", "their", "they", "he", "she", "we",
    "you", "i", "but", "not", "has", "have", "had", "will", "would", "can",
    "could", "should", "do", "does", "did", "so", "if", "than", "then",
}


def download_split(name, filename):
    dest = RAW_DIR / f"babe_{name}.parquet"
    if not dest.exists():
        print(f"Downloading BABE {name} split...")
        resp = requests.get(f"{BABE_BASE_URL}/{filename}", timeout=120)
        resp.raise_for_status()
        dest.write_bytes(resp.content)
    return pd.read_parquet(dest)


print("Loading BABE (Bias Annotations By Experts) dataset...")
train_df = download_split("train", SPLITS["train"])
test_df = download_split("test", SPLITS["test"])

df = pd.concat([train_df, test_df], ignore_index=True)
df = df.dropna(subset=["text", "label"])
df["binary_label"] = df["label"].astype(int)
df["text"] = df["text"].astype(str).str.strip()
df = df[df["text"].str.len() > 0]

result = df[["text", "binary_label"]].drop_duplicates(subset=["text"])
result.to_csv(PROCESSED_DIR / "english_training.csv", index=False)

print(f"Total English training samples: {len(result)}")
print(result["binary_label"].value_counts())

# Mine frequently-flagged biased words/phrases (label==1 rows) for the
# rule-based lexicon in modules/bias_analyzer.py.
counter = Counter()
for raw in df.loc[df["binary_label"] == 1, "biased_words"].dropna():
    try:
        words = json.loads(raw.replace("'", '"'))
    except (json.JSONDecodeError, AttributeError):
        words = re.findall(r"'([^']*)'", str(raw))

    for word in words:
        word = str(word).strip().lower()
        if len(word) < 3 or word in STOPWORDS or not word.isalpha():
            continue
        counter[word] += 1

with open(PROCESSED_DIR / "english_biased_words.json", "w", encoding="utf-8") as f:
    json.dump(counter.most_common(100), f, indent=2)

print(f"Top biased words/phrases saved ({len(counter)} unique)")
print(counter.most_common(20))
```

### 1.3 Step 2 — `prepare_nepali.py`: translate a stratified sample to Nepali via Gemini

There is no large labeled Nepali bias-detection corpus, so the Nepali training
set is built by **translating a stratified sample of BABE into Nepali with
Gemini**, explicitly instructing the translator to preserve the loaded/neutral
**tone** of each sentence (not just the literal meaning) — this keeps the
binary bias label valid for the translated text.

Key design points:

- Samples up to `SAMPLES_PER_CLASS = 1000` per class (2000 total) from
  `english_training.csv`, stratified by `binary_label`, `random_state=42`.
- Translates in batches of `BATCH_SIZE = 20` sentences via a single Gemini
  prompt that returns a JSON array `[{"id": ..., "translation": ...}, ...]`.
- **Resumable**: progress is appended incrementally to
  `training/data/processed/nepali_training.csv` with a `source_id` column;
  re-running the script skips already-translated rows.
- **Model rotation**: free-tier Gemini quotas are small (as low as 20
  requests/day per model), so the script cycles through
  `gemini-2.5-flash` → `gemini-2.0-flash` → `gemini-flash-latest` →
  `gemini-2.5-flash-lite` → `gemini-2.0-flash-lite` as each is exhausted.
- Also computes `nepali_biased_words.json` — for each Devanagari token
  (split on `DEVANAGARI_PUNCT_RE`), compares frequency in biased vs.
  non-biased translated sentences and keeps tokens with a positive
  frequency difference and ≥3 occurrences, as a reference for the
  `NEPALI_EMOTIONAL`/`NEPALI_VAGUE` lexicons in `bias_analyzer.py`.

> **Result actually achieved:** due to Gemini free-tier quota limits during
> development, only **540 of the 2000** sampled sentences were translated
> before the script stopped (consecutive-failure / quota-exhaustion guard).
> `train_classifiers.py` was run on those 540 Nepali rows — see results below.
> Re-running `prepare_nepali.py` with a fresh/larger quota will resume from
> row 540 and can extend the dataset toward the full 2000.

```python
"""Build a Nepali bias-detection training set by translating a stratified
sample of the English BABE dataset (data/processed/english_training.csv)
into Nepali via Gemini, preserving the bias label and the loaded/neutral
tone of each sentence.

Resumable: progress is written incrementally to
data/processed/nepali_training.csv, and rows whose source_id is already
present there are skipped on re-run.
"""

import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[1]

CONFIG_DIR = Path(__file__).resolve().parents[2] / "backend"
sys.path.insert(0, str(CONFIG_DIR))

import google.generativeai as genai  # noqa: E402

from config import GEMINI_API_KEY  # noqa: E402

PROCESSED_DIR = BASE_DIR / "data" / "processed"
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_PATH = PROCESSED_DIR / "nepali_training.csv"
ENGLISH_PATH = PROCESSED_DIR / "english_training.csv"

SAMPLES_PER_CLASS = 1000
BATCH_SIZE = 20
BASE_DELAY_SECONDS = 4
MAX_RETRIES = 4
MAX_CONSECUTIVE_FAILURES = 3

# Free-tier per-model daily quotas are small (as low as 20 requests/day),
# so cycle through every available Gemini model once one is exhausted.
MODEL_NAMES = [
    "gemini-2.5-flash",
    "gemini-2.0-flash",
    "gemini-flash-latest",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash-lite",
]

DEVANAGARI_PUNCT_RE = re.compile(r"[।,.\"'“”‘’()\[\]:;!?—\-–]")


def build_sample():
    df = pd.read_csv(ENGLISH_PATH)
    df = df.dropna(subset=["text", "binary_label"])

    parts = []
    for _, group in df.groupby("binary_label"):
        n = min(SAMPLES_PER_CLASS, len(group))
        parts.append(group.sample(n=n, random_state=42))

    sample = pd.concat(parts).sample(frac=1, random_state=42).reset_index(drop=True)
    sample["source_id"] = sample.index
    return sample[["source_id", "text", "binary_label"]]


def load_done_ids():
    if not OUTPUT_PATH.exists():
        return set()
    existing = pd.read_csv(OUTPUT_PATH)
    if "source_id" not in existing.columns:
        return set()
    return set(existing["source_id"].dropna().astype(int).tolist())


def clean_json_array(text):
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else text[3:]
    if text.endswith("```"):
        text = text.rsplit("```", 1)[0]
    text = text.strip()

    start = text.find("[")
    end = text.rfind("]") + 1
    if start != -1 and end > start:
        text = text[start:end]

    text = re.sub(r",(\s*[}\]])", r"\1", text)
    return text.strip()


def build_prompt(rows):
    items = [{"id": int(r.source_id), "text": r.text} for r in rows]
    payload = json.dumps(items, ensure_ascii=False, indent=2)

    return f"""You are a professional English-to-Nepali translator working on a media
bias research dataset. Translate each English sentence below into natural,
fluent Nepali (Devanagari script).

Critically important: PRESERVE the tone and framing of each sentence.
- If the English sentence uses loaded, emotional, sensational, or
  one-sided/opinionated language, the Nepali translation MUST use
  similarly loaded, emotional, or opinionated language.
- If the English sentence is neutral, factual, and even-handed, the
  Nepali translation MUST also be neutral and factual.

Return ONLY a JSON array (no markdown fences, no commentary) with one
object per input sentence, in this exact format:
[{{"id": <id>, "translation": "<Nepali translation>"}}, ...]

The output array must contain exactly one object for every input id,
in any order.

Input sentences:
{payload}"""


def is_quota_error(exc):
    message = str(exc).lower()
    return "quota" in message or "resourceexhausted" in message.lower()


def translate_batch(model, rows):
    expected_ids = {int(r.source_id) for r in rows}
    prompt = build_prompt(rows)

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = model.generate_content(
                prompt,
                generation_config={
                    "temperature": 0.2,
                    "top_p": 0.9,
                    "max_output_tokens": 8192,
                },
            )
            cleaned = clean_json_array(response.text)
            data = json.loads(cleaned)

            translations = {}
            for item in data:
                sid = int(item["id"])
                translation = str(item["translation"]).strip()
                if translation:
                    translations[sid] = translation

            if expected_ids.issubset(translations.keys()):
                return translations, None

            missing = expected_ids - translations.keys()
            print(f"  batch incomplete, missing ids {missing}, attempt {attempt}")

        except (json.JSONDecodeError, KeyError, ValueError, TypeError) as exc:
            print(f"  parse error on attempt {attempt}: {exc}")
        except Exception as exc:  # noqa: BLE001 - Gemini SDK raises various types
            print(f"  Gemini error on attempt {attempt}: {exc}")
            if is_quota_error(exc):
                return None, "quota"

        time.sleep(BASE_DELAY_SECONDS * attempt)

    return None, "failed"


def append_rows(rows, translations):
    out_rows = []
    for r in rows:
        sid = int(r.source_id)
        if sid in translations:
            out_rows.append(
                {
                    "text": translations[sid],
                    "binary_label": int(r.binary_label),
                    "source_id": sid,
                }
            )

    if not out_rows:
        return

    out_df = pd.DataFrame(out_rows)
    write_header = not OUTPUT_PATH.exists()
    out_df.to_csv(OUTPUT_PATH, mode="a", header=write_header, index=False)


def save_biased_words():
    if not OUTPUT_PATH.exists():
        return

    df = pd.read_csv(OUTPUT_PATH).dropna(subset=["text", "binary_label"])

    counts = {0: Counter(), 1: Counter()}
    totals = {0: 0, 1: 0}

    for _, row in df.iterrows():
        label = int(row["binary_label"])
        text = DEVANAGARI_PUNCT_RE.sub(" ", str(row["text"]))
        for token in text.split():
            token = token.strip()
            if len(token) < 2:
                continue
            counts[label][token] += 1
            totals[label] += 1

    diffs = Counter()
    for token, count in counts[1].items():
        freq_biased = count / max(totals[1], 1)
        freq_neutral = counts[0].get(token, 0) / max(totals[0], 1)
        diff = freq_biased - freq_neutral
        if diff > 0 and count >= 3:
            diffs[token] = diff

    top = [(token, round(diff, 6)) for token, diff in diffs.most_common(60)]
    with open(PROCESSED_DIR / "nepali_biased_words.json", "w", encoding="utf-8") as f:
        json.dump(top, f, ensure_ascii=False, indent=2)

    print(f"Saved nepali_biased_words.json ({len(top)} candidate terms)")


def main():
    if not GEMINI_API_KEY:
        print("GEMINI_API_KEY not set; cannot translate. Aborting.")
        return

    genai.configure(api_key=GEMINI_API_KEY)
    models = [genai.GenerativeModel(name) for name in MODEL_NAMES]
    model_index = 0

    sample = build_sample()
    done_ids = load_done_ids()
    remaining = sample[~sample["source_id"].isin(done_ids)]

    print(f"Total sample size: {len(sample)}")
    print(f"Already translated: {len(done_ids)}")
    print(f"Remaining: {len(remaining)}")

    consecutive_failures = 0
    rows = list(remaining.itertuples(index=False))

    for i in range(0, len(rows), BATCH_SIZE):
        batch = rows[i : i + BATCH_SIZE]
        batch_num = i // BATCH_SIZE + 1
        total_batches = (len(rows) + BATCH_SIZE - 1) // BATCH_SIZE
        print(f"Batch {batch_num}/{total_batches} ({len(batch)} sentences)...")

        translations, error = None, None
        while model_index < len(models):
            translations, error = translate_batch(models[model_index], batch)
            if translations:
                break
            if error == "quota":
                print(f"  {MODEL_NAMES[model_index]} quota exhausted, switching model")
                model_index += 1
                continue
            break

        if translations:
            append_rows(batch, translations)
            consecutive_failures = 0
            done = len(load_done_ids())
            print(f"  ok -> {done}/{len(sample)} total translated")
        else:
            consecutive_failures += 1
            print(f"  batch failed ({error}), consecutive failures={consecutive_failures}")
            if model_index >= len(models):
                print("All models exhausted, stopping.")
                break
            if consecutive_failures >= MAX_CONSECUTIVE_FAILURES:
                print("Stopping early due to repeated failures.")
                break

        time.sleep(BASE_DELAY_SECONDS)

    save_biased_words()

    final_count = len(load_done_ids())
    print(f"\nDone. {final_count}/{len(sample)} Nepali rows in {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
```

### 1.4 Step 3 — `train_classifiers.py`: TF-IDF + LogisticRegression

Both languages use the same approach: a `char_wb` (character n-gram, with
word boundaries) TF-IDF vectorizer feeding a `LogisticRegression` classifier,
wrapped in an sklearn `Pipeline`. `char_wb` was chosen because it handles
Devanagari script (Nepali) and English equally well without needing
language-specific tokenization, and works well on short, noisy social-media
style text. An mBERT-based approach was originally planned but replaced with
TF-IDF due to network constraints during development (see
`training_metadata.json`'s `note` field).

For each language: 80/20 train/test split (`random_state=42`), TF-IDF
`char_wb` n-grams `(2, 4)`, `max_features=50000`, `sublinear_tf=True`,
`LogisticRegression(C=1.0, max_iter=1000, random_state=42)`. Reports
`f1_score(average="weighted")` and a full classification report, then saves
the pipeline with `joblib.dump`.

```python
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data" / "processed"
MODEL_DIR = BASE_DIR / "models"
MODEL_DIR.mkdir(parents=True, exist_ok=True)


def train_classifier(csv_path, model_path, name):
    print(f"\n{'=' * 50}")
    print(f"Training {name} classifier")

    df = pd.read_csv(csv_path)
    df = df.dropna(subset=["text", "binary_label"])
    df["text"] = df["text"].astype(str)

    print(f"Samples: {len(df)}")
    print(df["binary_label"].value_counts())

    X = df["text"].tolist()
    y = df["binary_label"].astype(int).tolist()

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.2,
        random_state=42,
    )

    # TF-IDF works for both Nepali and English.
    # analyzer="char_wb" handles Devanagari script well.
    pipeline = Pipeline(
        [
            (
                "tfidf",
                TfidfVectorizer(
                    analyzer="char_wb",
                    ngram_range=(2, 4),
                    max_features=50000,
                    sublinear_tf=True,
                ),
            ),
            (
                "clf",
                LogisticRegression(
                    C=1.0,
                    max_iter=1000,
                    random_state=42,
                ),
            ),
        ]
    )

    pipeline.fit(X_train, y_train)
    y_pred = pipeline.predict(X_test)

    f1 = f1_score(y_test, y_pred, average="weighted")
    report = classification_report(y_test, y_pred)

    print(f"F1 Score: {f1:.3f}")
    print(report)

    joblib.dump(pipeline, model_path)
    print(f"Saved: {model_path}")
    return f1, report


nepali_f1, nepali_report = train_classifier(
    DATA_DIR / "nepali_training.csv",
    MODEL_DIR / "nepali_bias_model.pkl",
    "Nepali",
)

english_f1, english_report = train_classifier(
    DATA_DIR / "english_training.csv",
    MODEL_DIR / "english_bias_model.pkl",
    "English",
)

metadata = {
    "model_type": "TF-IDF + LogisticRegression",
    "features": "char_wb ngrams (2,4)",
    "nepali_f1": np.float64(nepali_f1).item(),
    "english_f1": np.float64(english_f1).item(),
    "note": "mBERT replaced with TF-IDF due to "
    "network constraints during development",
}
with open(MODEL_DIR / "training_metadata.json", "w", encoding="utf-8") as f:
    json.dump(metadata, f, indent=2)

print("\nBoth classifiers trained successfully")
print(f"Nepali F1:  {nepali_f1:.3f}")
print(f"English F1: {english_f1:.3f}")
```

> **Note:** this script has no `if __name__ == "__main__":` guard — it
> trains and overwrites both `.pkl` files and `training_metadata.json` as
> soon as the module is loaded. Run it directly
> (`python train_classifiers.py`); do not `import` it.

### 1.5 Results achieved

From `training/models/training_metadata.json`:

| Language | Samples | F1 (weighted) |
|---|---|---|
| English | 4,121 (full BABE) | **0.7679** |
| Nepali | 540 (Gemini-translated subset of the 2,000-sample stratified BABE sample) | **0.6944** |

The Nepali score is lower primarily due to the much smaller training set
(540 vs. 4,121 rows) — a direct consequence of Gemini free-tier translation
quota limits encountered during dataset preparation, not a flaw in the
modeling approach. Re-running `prepare_nepali.py` to translate more of the
2,000-sample stratified set (resumable from row 540) and re-running
`train_classifiers.py` should improve the Nepali F1.

---

## 2. Phishing detection model

**Goal:** given the 30 structural/content features extracted from a URL +
fetched page (see
[ARCHITECTURE.md](ARCHITECTURE.md#3-feature-extraction-30-features-for-the-ml-model)),
classify the site as phishing (`class == -1`) or legitimate (`class == 1`).

### 2.1 Dataset

A CSV of **3,317 test rows** (1,469 `class == -1` / phishing, 1,848
`class == 1` / legitimate) was used for the held-out evaluation, drawn from a
70/30 stratified split — implying a source dataset of roughly **11,055
rows** total, each with the same 30 feature columns as
`backend.modules.phishing_detector.FEATURE_COLUMNS` plus a `class` label.
This matches the well-known UCI "Phishing Websites" dataset
(`dataset/phishing.csv` in the
"Phishing_Detection_Using_Machine_Learning" project layout referenced in
`training/models/phishing/metadata.json`'s `dataset` path).

To reproduce, obtain a CSV with columns:

```
UsingIP, LongURL, ShortURL, Symbol@, Redirecting//, PrefixSuffix-,
SubDomains, HTTPS, DomainRegLen, Favicon, NonStdPort, HTTPSDomainURL,
RequestURL, AnchorURL, LinksInScriptTags, ServerFormHandler, InfoEmail,
AbnormalURL, WebsiteForwarding, StatusBarCust, DisableRightClick,
UsingPopupWindow, IframeRedirection, AgeofDomain, DNSRecording,
WebsiteTraffic, PageRank, GoogleIndex, LinksPointingToPage, StatsReport,
class
```

(values `-1`/`0`/`1` for features, `-1`/`1` for `class`) and place it at a
path of your choosing — `train_phishing.py` reads the path from
`PHISHING_DATASET` (see below; defaults to a sibling
`../phish/Phishing_Detection_Using_Machine_Learning/dataset/phishing.csv`
relative to the repo root — adjust as needed).

### 2.2 `train_phishing.py`: compare 6 classifiers, keep the best

Trains **6 classifiers** on a 70/30 stratified split (`random_state=42`),
each wrapped in a `Pipeline` with a `SimpleImputer(strategy="median")` (and
`StandardScaler` for distance/gradient-based models):

| Model | Pipeline steps |
|---|---|
| `logistic_regression` | impute → scale → `LogisticRegression(max_iter=2000, class_weight="balanced")` |
| `svc` | impute → scale → `SVC(probability=True, class_weight="balanced")` |
| `decision_tree` | impute → `DecisionTreeClassifier()` |
| `random_forest` | impute → `RandomForestClassifier(n_estimators=300, n_jobs=-1)` |
| `knn` | impute → scale → `KNeighborsClassifier(n_neighbors=7)` |
| `gradient_boosting` | impute → `GradientBoostingClassifier()` |

Each model is saved as `training/models/phishing/{name}.pkl` with its
metrics; the model with the highest **weighted F1** is copied to
`best_model.pkl`, and `metadata.json` records the dataset path, feature
columns, best model name/F1, and per-model `accuracy`/`f1_score`/
`classification_report`/`training_seconds`.

```python
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.model_selection import train_test_split
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / 'backend'
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from modules.phishing_detector import FEATURE_COLUMNS
from config import MODEL_DIR as BASE_MODEL_DIR


PHISHING_DATASET = PROJECT_ROOT.parent / 'phish' / 'Phishing_Detection_Using_Machine_Learning' / 'dataset' / 'phishing.csv'
MODEL_DIR = BASE_MODEL_DIR / 'phishing'
MODEL_DIR.mkdir(parents=True, exist_ok=True)


def log(message: str) -> None:
    print(message, flush=True)


def build_models() -> dict[str, Pipeline]:
    return {
        'logistic_regression': Pipeline(
            [
                ('imputer', SimpleImputer(strategy='median')),
                ('scaler', StandardScaler()),
                (
                    'clf',
                    LogisticRegression(max_iter=2000, random_state=42, class_weight='balanced'),
                ),
            ]
        ),
        'svc': Pipeline(
            [
                ('imputer', SimpleImputer(strategy='median')),
                ('scaler', StandardScaler()),
                ('clf', SVC(probability=True, random_state=42, class_weight='balanced')),
            ]
        ),
        'decision_tree': Pipeline(
            [
                ('imputer', SimpleImputer(strategy='median')),
                ('clf', DecisionTreeClassifier(random_state=42)),
            ]
        ),
        'random_forest': Pipeline(
            [
                ('imputer', SimpleImputer(strategy='median')),
                ('clf', RandomForestClassifier(n_estimators=300, random_state=42, n_jobs=-1)),
            ]
        ),
        'knn': Pipeline(
            [
                ('imputer', SimpleImputer(strategy='median')),
                ('scaler', StandardScaler()),
                ('clf', KNeighborsClassifier(n_neighbors=7)),
            ]
        ),
        'gradient_boosting': Pipeline(
            [
                ('imputer', SimpleImputer(strategy='median')),
                ('clf', GradientBoostingClassifier(random_state=42)),
            ]
        ),
    }


def load_dataset() -> tuple[pd.DataFrame, pd.Series]:
    if not PHISHING_DATASET.exists():
        raise FileNotFoundError(f'Dataset not found: {PHISHING_DATASET}')

    df = pd.read_csv(PHISHING_DATASET)
    missing_columns = [column for column in FEATURE_COLUMNS + ['class'] if column not in df.columns]
    if missing_columns:
        raise ValueError(f'Dataset is missing expected columns: {missing_columns}')

    X = df[FEATURE_COLUMNS].apply(pd.to_numeric, errors='coerce')
    y = df['class'].astype(int)
    return X, y


def main() -> None:
    log(f'Loading dataset from {PHISHING_DATASET}')
    X, y = load_dataset()

    log(f'Dataset shape: {X.shape[0]} rows x {X.shape[1]} features')
    log(f'Label distribution:\n{y.value_counts().to_string()}')

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.3,
        random_state=42,
        stratify=y,
    )

    log(
        'Split complete: '
        f'train={X_train.shape[0]} rows, test={X_test.shape[0]} rows, '
        f'features={X_train.shape[1]}'
    )

    models = build_models()
    summary: dict[str, dict[str, float | str]] = {}
    best_name = None
    best_f1 = float('-inf')

    for name, pipeline in models.items():
        started = time.time()
        log(f'[{name}] training started')
        pipeline.fit(X_train, y_train)
        log(f'[{name}] fit complete, running evaluation')
        predictions = pipeline.predict(X_test)

        accuracy = float(accuracy_score(y_test, predictions))
        f1 = float(f1_score(y_test, predictions, average='weighted'))
        report = classification_report(y_test, predictions)
        duration = time.time() - started

        summary[name] = {
            'accuracy': accuracy,
            'f1_score': f1,
            'classification_report': report,
            'training_seconds': round(duration, 2),
        }

        artifact = {
            'model_name': name,
            'model': pipeline,
            'feature_columns': FEATURE_COLUMNS,
            'metrics': {
                'accuracy': accuracy,
                'f1_score': f1,
            },
        }
        output_path = MODEL_DIR / f'{name}.pkl'
        joblib.dump(artifact, output_path)
        log(
            f'[{name}] saved {output_path.name} | '
            f'accuracy={accuracy:.4f} | f1={f1:.4f} | '
            f'duration={duration:.2f}s'
        )

        if f1 > best_f1:
            best_f1 = f1
            best_name = name
            log(f'[{name}] is the current best model')

    if best_name is None:
        raise RuntimeError('No phishing model could be trained.')

    best_artifact = joblib.load(MODEL_DIR / f'{best_name}.pkl')
    joblib.dump(best_artifact, MODEL_DIR / 'best_model.pkl')
    log(f'Copied best artifact to best_model.pkl ({best_name})')

    with (MODEL_DIR / 'metadata.json').open('w', encoding='utf-8') as handle:
        json.dump(
            {
                'dataset': str(PHISHING_DATASET),
                'feature_columns': FEATURE_COLUMNS,
                'best_model': best_name,
                'best_f1_score': best_f1,
                'models': summary,
            },
            handle,
            indent=2,
        )
    log('Wrote metadata.json')

    with (MODEL_DIR / 'model_summary.json').open('w', encoding='utf-8') as handle:
        json.dump(summary, handle, indent=2)
    log('Wrote model_summary.json')

    log('Training complete')
    log(f'Best model: {best_name}')
    log(f'Best weighted F1: {best_f1:.3f}')


if __name__ == '__main__':
    main()
```

> Note: `MODEL_DIR / 'best_model.pkl'` is the only artifact
> `phishing_detector.py` loads at runtime (`random_forest.pkl` as fallback if
> `best_model.pkl` is missing). The per-classifier `.pkl` files and
> `model_summary.json` are useful for comparison during training but are not
> needed by the running app — they were removed from `training/models/phishing/`
> after training to save space (random_forest.pkl alone was ~29MB, identical
> to best_model.pkl since random_forest won).

### 2.3 Results achieved

From `training/models/phishing/metadata.json` (test set: 3,317 rows — 1,469
`class=-1`, 1,848 `class=1`):

| Model | Accuracy | F1 (weighted) | Training time |
|---|---|---|---|
| logistic_regression | 0.9358 | 0.9358 | 0.06s |
| svc | 0.9587 | 0.9587 | 5.38s |
| decision_tree | 0.9602 | 0.9602 | 0.04s |
| **random_forest** | **0.9747** | **0.9746** | 0.88s |
| knn | 0.9427 | 0.9427 | 1.91s |
| gradient_boosting | 0.9563 | 0.9562 | 0.77s |

**`random_forest`** (`n_estimators=300`) was selected as `best_model.pkl`
with weighted F1 = **0.9746**.

---

## Reproducing everything from scratch

```bash
mkdir -p training/scripts training/data/raw training/data/processed training/models/phishing

# 1. Recreate the 4 scripts above under training/scripts/:
#    prepare_english.py, prepare_nepali.py, train_classifiers.py, train_phishing.py

cd training/scripts
../../venv-linux/bin/python prepare_english.py     # -> data/processed/english_training.csv
../../venv-linux/bin/python prepare_nepali.py      # -> data/processed/nepali_training.csv (uses backend/.env GEMINI_API_KEY)
../../venv-linux/bin/python train_classifiers.py   # -> models/{english,nepali}_bias_model.pkl + training_metadata.json

# 2. Place a phishing.csv (30 features + 'class') somewhere, point
#    PHISHING_DATASET at it, then:
../../venv-linux/bin/python train_phishing.py      # -> models/phishing/best_model.pkl + metadata.json
```

After retraining, **restart the backend** — `bias_analyzer.py` and
`phishing_detector.py` load models once at process start; they are not
picked up by `uvicorn --reload`.
