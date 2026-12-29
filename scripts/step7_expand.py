"""Build a separate cohort. Never overwrite the pilot manifest."""
from concurrent.futures import ThreadPoolExecutor
from itertools import zip_longest
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from clinical_arm import api
from clinical_arm.config import DATA_DIR, DISCOVERY_FIELDS, PROTOCOLS_DIR, RECORDS_DIR
from clinical_arm.review import save
from step1_fetch_records import DISCOVERY_BUCKETS

ROOT = DATA_DIR / "expanded"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def discover(bucket):
    path = ROOT / (bucket["bucket"] + ".json")
    if not path.exists():
        result = api.search_studies(dict(bucket["params"], fields=DISCOVERY_FIELDS,
                                         pageSize=1000, countTotal="true"))
        ids = [api.study_id(s) for s in result["studies"] if api.protocol_documents(s)]
        save(path, json.dumps(ids))
    return [(study, bucket["bucket"]) for study in read(path)]


def fetch(item, *, records=RECORDS_DIR, protocols=PROTOCOLS_DIR):
    study, bucket = item
    if not re.fullmatch(r"NCT\d{8}", study):
        raise ValueError(study)
    record = records / (study + ".json")
    pdf = protocols / (study + ".pdf")
    if not record.exists():
        save(record, json.dumps(api.get_study(study)))
    data = read(record)
    if api.study_id(data) != study:
        raise ValueError(study)
    doc = next((d for d in api.protocol_documents(data)
                if d["filename"].lower().endswith(".pdf")), None)
    if not doc:
        return None
    if not pdf.exists():
        result = api.download_file(doc["url"], pdf)
        if not result["ok"]:
            raise RuntimeError(result["error"])
    return study, bucket, data, doc["url"], pdf


def candidates(pool):
    pilot = read(DATA_DIR / "manifest.json")["trials"]
    seen = set()
    for row in pilot:
        seen.add(row["nct_id"])
        yield row["nct_id"], row["bucket"]
    for batch in zip_longest(*pool.map(discover, DISCOVERY_BUCKETS)):
        for item in batch:
            if item and item[0] not in seen:
                seen.add(item[0])
                yield item


def inspect_pdf(result, *, root=ROOT):
    from hashlib import sha256
    from clinical_arm.cohort import fingerprint
    from clinical_arm.pdf_extract import extract_pdf

    study, bucket, data, url, pdf = result
    digest = sha256(pdf.read_bytes()).hexdigest()
    record_digest = sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    cache = root / f"{study}.stats.json"
    if cache.exists():
        cached = read(cache)
        if (cached["sha256"], cached["record_sha256"]) == (digest, record_digest):
            return dict(cached, bucket=bucket)
    extracted = extract_pdf(pdf)
    if extracted["error"]:
        raise ValueError("PDF extraction error")
    if extracted["pages"] < 10 or extracted["chars"] < 5000 or extracted["chars_per_page"] < 100:
        raise ValueError("short or sparse PDF")
    row = fingerprint(data, extracted["text"], digest)
    row.update(bucket=bucket, record_sha256=record_digest, url=url,
               pages=extracted["pages"], chars=extracted["chars"])
    save(cache, json.dumps(row))
    return row


def main():
    from collections import Counter
    from itertools import islice
    from clinical_arm.cohort import partition, related

    ROOT.mkdir(exist_ok=True)
    RECORDS_DIR.mkdir(exist_ok=True)
    PROTOCOLS_DIR.mkdir(exist_ok=True)
    lock = ROOT / "cohort.json"
    frozen = read(lock) if lock.exists() else None
    reference = DATA_DIR / "cohort-v1.json"
    pinned = read(reference) if reference.exists() else None
    source = frozen or pinned
    pilots = {r["nct_id"] for r in read(DATA_DIR / "manifest.json")["trials"]}
    accepted, rejected = [], []
    with ThreadPoolExecutor(3) as pool:
        if source:
            stream = iter((row["nct_id"], row["bucket"]) for row in source["studies"])
        else:
            stream = candidates(pool)
        while len(accepted) < 100:
            batch = list(islice(stream, min(3, 100-len(accepted))))
            if not batch:
                break
            jobs = [(item, pool.submit(fetch, item)) for item in batch]
            for (study, bucket), job in jobs:
                try:
                    result = job.result()
                    if not result:
                        raise ValueError("no protocol")
                    row = inspect_pdf(result)
                    for prior in accepted:
                        reason = related(row, prior)
                        if reason:
                            raise ValueError(f"{reason} with {prior['nct_id']}")
                except (ValueError, RuntimeError) as exc:
                    if study in pilots or source:
                        raise
                    rejected.append(dict(nct_id=study, reason=str(exc)))
                    print("Skipped", study, exc)
                    continue
                accepted.append(row)
                print(len(accepted), study, flush=True)
    if not frozen:
        save(ROOT / "rejections.json", json.dumps(rejected, indent=2))
    if len(accepted) != 100:
        raise SystemExit(f"Only {len(accepted)} usable documents. No split created.")
    split = partition(accepted, pilots)
    studies = [{k: v for k, v in row.items() if k not in ("links", "title", "sketch", "protocol")}
               for row in accepted]
    cohort = dict(studies=studies, split=split, buckets=dict(Counter(r["bucket"] for r in studies)))
    if pinned:
        actual = {r["nct_id"]: r["sha256"] for r in studies}
        expected = {r["nct_id"]: r["sha256"] for r in pinned["studies"]}
        if actual != expected or split != pinned["split"]:
            raise SystemExit("Reference PDF or split changed. Investigate before training.")
    if frozen and cohort != frozen:
        raise SystemExit("Frozen cohort changed. Investigate before training.")
    if not frozen:
        save(lock, json.dumps(cohort, indent=2))
    print("Locked", len(studies), "studies,", len(split["test"]), "test,", len(split["folds"]), "folds")


if __name__ == "__main__":
    main()
