"""Training-only weak supervision for the first two items of a list."""
from hashlib import sha256

from .baseline import validate
from .batch import request
from .cohort import training_ids
from .dataset import encode, fingerprints
from .sections import FIELDS


def example(spec, chunks):
    field = spec["field"]
    matches = [p for group in chunks for p in group
               if p["page"] == spec["page"]
               and sha256(p["text"].encode()).hexdigest() == spec["sha256"]]
    if not matches:
        raise ValueError("Source passage changed")
    part = matches[0]
    text = part["text"]
    spans = spec["spans"]
    if len(spans) != 2:
        raise ValueError("Expected two items")
    values = []
    previous = 0
    for start, end in spans:
        if (type(start) is not int or type(end) is not int
                or not previous <= start < end <= len(text)):
            raise ValueError("Invalid or overlapping item offsets")
        quote = text[start:end]
        if quote != quote.strip() or "[contact]" in quote or quote in values:
            raise ValueError("Invalid list item")
        values.append(quote)
        previous = end
    answer = encode({field: values})
    status, _, evidence = validate(answer, field, [part], [], expanded=True)
    if status != "matched":
        raise ValueError("Unsupported target")
    prompt = ("For the requested field, extract only the first two listed items "
              "in order, omitting their list markers. " + request(field, [part], expanded=True))
    return dict(study_id=spec["study_id"], field=field, status="partial_silver",
                scope="first_two", evidence=evidence, messages=[
                    dict(role="user", content=prompt), dict(role="assistant", content=answer)])


def build(lock, rows, audit, specs):
    ids = training_ids(lock, 0)
    hashes = fingerprints(lock)
    index = {}
    for row in rows:
        study, field = key = row["study_id"], row["field"]
        if (study not in ids or field not in FIELDS or key in index
                or row["sha256"] != hashes[study]):
            raise ValueError("Invalid training chunk record")
        index[key] = row["chunks"]
    if len(index) != len(ids) * len(FIELDS):
        raise ValueError("Incomplete training chunks")
    examples = {}
    for spec in specs:
        key = spec["study_id"], spec["field"]
        if key not in index or key in examples:
            raise ValueError("Unknown or duplicate annotation")
        if audit[key]["status"] in ("human_reviewed", "silver"):
            continue
        if audit[key]["status"] not in ("unreviewed", "missing_passage"):
            raise ValueError("Unresolved review decision")
        examples[key] = example(spec, index[key])
    return [examples[k] for k in sorted(examples)]
