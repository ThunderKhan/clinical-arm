"""Bidirectional NLI review hints. Scores never authorize training."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

from review_queue import signature


def screen(text, hit, scores):
    if hit["source"] != "native":
        return "ocr_blocked"
    if scores is None:
        return "too_long"
    if signature(text) != signature(hit["snippet"]):
        return "context_difference"
    if max(scores[0][0], scores[1][0]) >= .8:
        return "possible_conflict"
    if min(scores[0][1], scores[1][1]) >= .9:
        return "possible_equivalent"
    return "uncertain"


def run(queue, model, output):
    cfg = json.loads((model / "config.json").read_text())
    if cfg["id2label"] != {"0":"contradiction","1":"entailment","2":"neutral"}:
        raise ValueError("Unexpected label mapping")
    tok = Tokenizer.from_file(str(model / "tokenizer.json"))
    tok.no_truncation()
    tok.enable_padding()
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    net = ort.InferenceSession(str(model / "model_quantized.onnx"), opts)
    raw = queue.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    lock = json.loads((Path(__file__).parent.parent / "ocr/train-lock.json").read_text())
    with output.open("x", encoding="utf8") as f:
        for line in raw.decode().splitlines():
            for item in json.loads(line)["items"]:
                if item["study"] not in lock or item["train_overlap"]:
                    raise ValueError("Unexpected study")
                for rank, hit in enumerate(item.get("hits", []), 1):
                    a, b = hit["snippet"], item["text"]
                    batch = tok.encode_batch([(a,b),(b,a)])
                    scores = None
                    if len(batch[0].ids) <= 512:
                        inputs = {name:np.asarray([getattr(e, attr) for e in batch], dtype=np.int64)
                                  for name, attr in (("input_ids","ids"),("attention_mask","attention_mask"),
                                                     ("token_type_ids","type_ids"))}
                        logits = net.run(None, {i.name:inputs[i.name] for i in net.get_inputs()})[0]
                        exp = np.exp(logits - logits.max(axis=1, keepdims=True))
                        scores = (exp / exp.sum(axis=1, keepdims=True)).tolist()
                    key = [item["study"],item["field"],item["ordinal"],rank]
                    print(json.dumps(dict(id=key,queue=digest,scores=scores,
                                          hint=screen(b,hit,scores),review_only=True),
                                     allow_nan=False), file=f, flush=True)


if __name__ == "__main__":
    run(*map(Path,sys.argv[1:]))
