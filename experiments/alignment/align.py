"""Offline candidate retrieval for manual review only."""

import json, re, sys, unicodedata
from pathlib import Path
from collections import defaultdict
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer
from rank_bm25 import BM25Okapi
from rapidfuzz import fuzz, process


def norm(s):
    s = (
        unicodedata.normalize("NFKC", s)
        .casefold()
        .replace("≤", "<=")
        .replace("≥", ">=")
    )
    return " ".join(re.sub(r"(?<=\w)-\s*\n(?=[a-z])", "", s).split())


def tokens(s):
    return re.findall(r"\w+|[<>]=?", norm(s))


class Scorer:
    def __init__(self, folder):
        self.tok = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.tok.enable_padding()
        self.tok.enable_truncation(max_length=256)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        self.net = ort.InferenceSession(str(folder / "model_quantized.onnx"), opts)

    def __call__(self, inputs):
        batch = self.tok.encode_batch(inputs)
        args = {
            k: np.array([getattr(b, a) for b in batch], dtype=np.int64)
            for k, a in zip(
                ["input_ids", "attention_mask", "token_type_ids"],
                ["ids", "attention_mask", "type_ids"],
            )
        }
        return self.net.run(None, args)[0]


def spans(rows):
    seen = set()
    for row in rows:
        for source in ("native", "ocr"):
            lines = (row.get(source) or "").splitlines()
            for i, line in enumerate(lines):
                if not line.strip():
                    continue
                for size in (1, 3, 6):
                    raw = "\n".join(lines[i : i + size]).strip()
                    key = norm(raw)
                    if 5 <= len(key) <= 800 and key not in seen:
                        seen.add(key)
                        yield dict(page=row["page"], source=source, snippet=raw)


def retrieve(train, pages, models, out):
    lock = json.loads(
        (Path(__file__).parent.parent / "ocr/train-lock.json").read_text()
    )
    groups = defaultdict(list)
    for line in train.read_text(encoding="utf8").splitlines():
        r = json.loads(line)
        if r["study"] not in lock or r["train_overlap"]:
            raise ValueError("Unexpected training row")
        groups[r["study"]].append(r)
    embed = Scorer(models / "bge-small-en-v1.5")
    cross = Scorer(models / "ms-marco-MiniLM-L-6-v2")
    with out.open("x", encoding="utf8") as f:
        for study, items in groups.items():
            doc = json.loads((pages / (study + ".json")).read_text(encoding="utf8"))
            if doc["sha256"] != lock[study]:
                raise ValueError(study)
            pool = list(spans(doc["rows"]))
            texts = [norm(p["snippet"]) for p in pool]
            bm = BM25Okapi(list(map(tokens, texts)))
            for item in items:
                if item["pages"]:
                    continue
                q = norm(item["text"])
                lexical = bm.get_scores(tokens(q))
                fuzzy = process.extract(q, texts, scorer=fuzz.ratio, limit=3)
                ids = list(
                    dict.fromkeys(
                        [i for _, _, i in fuzzy]
                        + list(np.argsort(-lexical, kind="stable")[:3])
                    )
                )
                candidates = [texts[i] for i in ids]
                v = embed([q] + candidates)[:, 0]
                v /= np.linalg.norm(v, axis=1, keepdims=True)
                sims = v[1:] @ v[0]
                logits = cross([(q, t) for t in candidates]).flatten()
                hits = []
                for j, i in enumerate(ids):
                    hits.append(
                        dict(
                            **pool[i],
                            bm25=float(lexical[i]),
                            ratio=fuzz.ratio(q, texts[i]),
                            cosine=float(sims[j]),
                            logit=float(logits[j]),
                        )
                    )
                hits.sort(
                    key=lambda h: (q in norm(h["snippet"]), h["logit"], h["cosine"]),
                    reverse=True,
                )
                print(json.dumps(dict(**item, hits=hits)), file=f, flush=True)


if __name__ == "__main__":
    retrieve(*map(Path, sys.argv[1:]))
