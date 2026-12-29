"""Inventory public protocol listings without downloading PDFs."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
import hashlib
import json
import re
import sys
import time

URL = "https://clinicaltrials.gov/api/v2/studies?"


def fetch(ids):
    params = {"filter.ids": ",".join(ids), "fields": "NCTId,DocumentSection", "pageSize": 100}
    rows = {}
    while True:
        for retry in range(4):
            try:
                with urlopen(URL + urlencode(params), timeout=40) as response:
                    data = json.load(response)
                break
            except (OSError, ValueError):
                if retry == 3:
                    raise
                time.sleep(3 * 2**retry)
        for study in data["studies"]:
            nct = study["protocolSection"]["identificationModule"]["nctId"]
            if nct not in ids:
                print("Unrequested ID excluded", nct)
                continue
            if nct in rows:
                raise ValueError("Unexpected trial " + nct)
            docs = study.get("documentSection", {}).get("largeDocumentModule", {}).get("largeDocs", [])
            rows[nct] = docs
        if not data.get("nextPageToken"):
            return rows
        params["pageToken"] = data["nextPageToken"]


def inventory(root):
    ids = (root / "trial_ids.txt").read_text(encoding="utf-8-sig").splitlines()
    if len(ids) != 2006 or len(set(ids)) != 2006 or any(not re.fullmatch("NCT[0-9]{8}", i) for i in ids):
        raise ValueError("Expected 2,006 unique trial IDs")
    cache = root / "availability-cache"
    cache.mkdir(exist_ok=True)

    def batch(part):
        path = cache / (hashlib.sha256(",".join(part).encode()).hexdigest() + ".json")
        if path.exists():
            return json.loads(path.read_text(encoding="utf8"))
        rows = fetch(part)
        if len(rows) == len(part):
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(rows), encoding="utf8")
            tmp.replace(path)
        return rows

    records = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for rows in pool.map(batch, [ids[i:i+100] for i in range(0,len(ids),100)]):
            records.update(rows)
            print(len(records), "records returned", flush=True)
    aliases = {}
    for i in ids:
        if i in records:
            continue
        url = URL[:-1] + "/" + i + "?fields=IdentificationModule,DocumentSection"
        try:
            with urlopen(url, timeout=40) as response:
                study = json.load(response)
        except OSError as exc:
            print(i, exc)
            continue
        module = study["protocolSection"]["identificationModule"]
        canonical = module["nctId"]
        if canonical != i:
            if i not in module.get("nctIdAliases", []):
                continue
            aliases[i] = canonical
        records[i] = study.get("documentSection", {}).get("largeDocumentModule", {}).get("largeDocs", [])
    (root / "aliases.json").write_text(json.dumps(aliases, indent=2), encoding="utf8")
    return {i: records.get(i) for i in ids}, aliases


if __name__ == "__main__":
    root = Path(sys.argv[1])
    records, aliases = inventory(root)
    (root / "documents.json").write_text(json.dumps(records, indent=2), encoding="utf8")
    files = []
    counts = Counter()
    for study, docs in records.items():
        if docs is None:
            counts["not_returned"] += 1
            continue
        protocols = [d for d in docs if d.get("hasProtocol") is True]
        if not protocols:
            counts["no_protocol_listed"] += 1
            continue
        counts["trials_with_protocol"] += 1
        if not any(d["typeAbbrev"] == "Prot" for d in protocols):
            counts["combined_only"] += 1
        for doc in protocols:
            name = doc["filename"]
            if not re.fullmatch(r"[A-Za-z0-9_-]+\.pdf", name, re.I):
                raise ValueError(name)
            files.append(dict(study=aliases.get(study, study), requested=study, filename=name, size=doc.get("size"),
                              kind=doc["typeAbbrev"], date=doc.get("date")))
    counts["protocol_files"] = len(files)
    counts["listed_bytes"] = sum(f["size"] or 0 for f in files)
    (root / "protocols.json").write_text(json.dumps(files, indent=2), encoding="utf8")
    print(json.dumps(dict(counts), indent=2))
