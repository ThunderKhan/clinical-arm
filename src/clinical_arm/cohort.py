"""Deterministic study-level partitioning and conservative family screening."""
from collections import Counter
from hashlib import sha256
import re
from zlib import crc32


def fingerprint(record, text, digest):
    ident = record["protocolSection"]["identificationModule"]
    title = ident.get("officialTitle") or ident.get("briefTitle", "")
    words = re.findall(r"[a-z0-9]+", text.lower())
    # Bottom-k sample of five-word shingles limits memory for long documents.
    tokens = {crc32(" ".join(words[i:i+5]).encode()) for i in range(len(words)-4)}
    return dict(nct_id=ident["nctId"], sha256=digest,
                protocol=re.sub("[^a-z0-9]", "", ident.get("orgStudyIdInfo", {}).get("id", "").lower()),
                title=sorted(set(re.findall("[a-z0-9]+", title.lower()))),
                links=sorted(set(re.findall(r"\bNCT\d{8}\b", text.upper()))),
                sketch=sorted(tokens)[:512])


def related(a, b):
    if a["sha256"] == b["sha256"]:
        return "same PDF"
    if a["nct_id"] == b["nct_id"]:
        return "same ID"
    if a["nct_id"] in b["links"] or b["nct_id"] in a["links"]:
        return "cross-reference"
    if a["protocol"] and a["protocol"] == b["protocol"]:
        return "same protocol number"
    for key, threshold in (("title", .8), ("sketch", .75)):
        left, right = set(a[key]), set(b[key])
        if key == "sketch" and left and right:
            cutoff = min(max(left), max(right))
            left = {x for x in left if x <= cutoff}
            right = {x for x in right if x <= cutoff}
        if left and right and len(left & right) / len(left | right) >= threshold:
            return "similar " + key
    return None


def partition(rows, pilots, folds=5, holdout=20):
    """Allocate test and validation across discovery buckets, with stable ties."""
    ids = {row["nct_id"] for row in rows}
    if len(ids) != len(rows) or not pilots <= ids or len(ids - pilots) < folds + holdout:
        raise ValueError("duplicate IDs, missing pilots or insufficient independent studies")
    def tie(row):
        return sha256(("arm-v1-" + row["nct_id"]).encode()).hexdigest()
    remaining = sorted((row for row in rows if row["nct_id"] not in pilots), key=tie)
    counts = Counter()
    test = []
    for _ in range(holdout):
        choice = min(remaining, key=lambda r: counts[r["bucket"]])
        counts[choice["bucket"]] += 1
        test.append(choice["nct_id"])
        remaining.remove(choice)
    bins = [[] for _ in range(folds)]
    for i, row in enumerate(sorted(remaining, key=lambda r: r["bucket"])):
        bins[i % folds].append(row["nct_id"])
    dev = ids - set(test)
    return dict(test=sorted(test), development=sorted(dev), pilot_train_only=sorted(pilots),
                folds=[dict(train=sorted(dev-set(val)), validation=sorted(val)) for val in bins])


def training_ids(cohort, fold):
    """Fail closed before opening any study files."""
    split = cohort["split"]
    if type(fold) is not int or not 0 <= fold < len(split["folds"]):
        raise ValueError("invalid fold")
    selection = split["folds"][fold]
    train = set(selection["train"])
    blocked = set(selection["validation"]) | set(split["test"])
    if (train & blocked or not train <= set(split["development"])
            or len(train) != len(selection["train"])
            or any(not re.fullmatch(r"NCT\d{8}", study) for study in train)):
        raise ValueError("unsafe training selection")
    return sorted(train)


def training_pages(cohort, fold, study, directory):
    """Shared PDF reader for training and development probes."""
    from .pdf_extract import extract_pdf

    if study not in training_ids(cohort, fold):
        raise ValueError("study outside training fold")
    expected = [r["sha256"] for r in cohort["studies"] if r["nct_id"] == study]
    path = directory / f"{study}.pdf"
    if len(expected) != 1 or sha256(path.read_bytes()).hexdigest() != expected[0]:
        raise ValueError(f"missing or changed study fingerprint for {study}")
    result = extract_pdf(path)
    if result["error"]:
        raise ValueError(f"unreadable PDF for {study}")
    return result["page_texts"]
