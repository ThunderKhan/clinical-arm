"""Retrieve eligibility passages without using review labels. Native PDF text only."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re

import pymupdf

PREFIX = (r"^(?:[▪•\uf0b7–-]\s*)?(?:(?:[A-Z][.)]|[A-Z](?:\.\d+)+(?:\.[a-z])?\.?|"
          r"\d+(?:\.\d+)*[.)]?)\s+)?(?:key |main |patient |participant |subject |study )?")
HEADING = re.compile(
    PREFIX + r"(?:criteria for |the |summary of )?(inclusion|exclusion)(?:ary criteria| criteria| requirements)?"
    r"(?: (?:for|of) (?:subjects|participants|patients|the trial)| (?:screening|treatment) phase)?"
    r"(?: will (?:be|include)| are)?(?:\s*\([^)]{1,100}\))?(?:\s*[:–-]|$)", re.I)
STOP = re.compile(PREFIX + r"(?:withdrawal criteria|study procedures|study design|study treatment|"
                  r"study agent information|study product description|background and rationale|study procedures and assessments|schedule of events|introduction|screening and consent|treatments to be administered|statistical methods|(?-i:Randomi[sz]ation|RANDOMI[SZ]ATION)|study assessments|references|"
                  r"discontinuation criteria|study intervention|safety assessments)\s*[:.]?$", re.I)


NUMBER = re.compile(r"^(\d+(?:\.\d+)+)\.?\s+[A-Z]")


def next_section(current, line):
    """Only advance on a later peer or ancestor, never a nested heading."""
    match = NUMBER.match(line)
    if not current or not match:
        return False
    number = tuple(map(int, match[1].split(".")))
    return len(number) <= len(current) and number > current


def passages(pages):
    """Emit page-local half-open offsets in whitespace-normalized text."""
    active = None
    number = None
    for page, raw in enumerate(pages, 1):
        cursor = 0
        for line in raw.splitlines():
            line = " ".join(line.split())
            if not line:
                continue
            start = cursor
            cursor += len(line) + 1
            match = HEADING.match(line)
            if match or STOP.match(line) or (active and next_section(number, line)):
                if active:
                    yield active
                active = None
                if match:
                    label = NUMBER.match(line)
                    number = tuple(map(int, label[1].split("."))) if label else None
                    active = dict(field=match[1].lower(), first=page, parts=[], size=0)
            if not active:
                continue
            if page - active["first"] >= 3 or active["size"] + len(line) + 1 > 6000:
                active["truncated"] = True
                yield active
                active = None
                continue
            parts = active["parts"]
            if not parts or parts[-1]["page"] != page:
                parts.append(dict(page=page, start=start, lines=[]))
            parts[-1]["end"] = cursor - 1
            parts[-1]["lines"].append(line)
            active["size"] += len(line) + 1
    if active:
        yield active


def score(pages, rows):
    spans = list(passages(pages))
    results = []
    for r in rows:
        page, i = r["page"], r["offset"]
        text = " ".join(r["text"].split())
        if (not 1 <= page <= len(pages) or i < 0 or not text
                or not " ".join(pages[page-1].split()).startswith(text, i)):
            raise ValueError("Review anchor mismatch")
        hits = [j for j, s in enumerate(spans) if s["field"] == r["field"]
                and any(p["page"] == page and p["start"] <= i and i+len(text) <= p["end"]
                        for p in s["parts"])]
        results.append(dict(requested=r["requested"], row=r["row"], choice=r["choice"],
                            field=r["field"], page=page, offset=i, sections=hits,
                            same_page=any(spans[j]["first"] == page for j in hits)))
    return dict(sections=spans, results=results)


def run(rows, reserved, resolve):
    groups = defaultdict(list)
    for r in rows:
        if {r["study"], r["requested"]}.intersection(reserved):
            raise ValueError("Reserved trial")
        groups[r["sha256"]].append(r)
    output = {}
    counts = Counter()
    for digest, batch in groups.items():
        data = resolve(batch[0]).read_bytes()
        if sha256(data).hexdigest() != digest:
            raise ValueError("Changed protocol")
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            result = score([page.get_text() for page in doc], batch)
        output[digest] = result
        for item in result["results"]:
            counts[item["choice"] + ("_covered" if item["sections"] else "_missed")] += 1
            if item["same_page"]:
                counts[item["choice"] + "_same_page"] += 1
        counts["sections"] += len(result["sections"])
        counts["truncated"] += sum(s.get("truncated", False) for s in result["sections"])
    return dict(summary=dict(counts, documents=len(output)), documents=output, review_only=True)


def main(root):
    folder = root / "evidence-review"
    pilot = json.loads((folder / "context-pilot.json").read_text(encoding="utf8"))
    base = (root / "protocols").resolve()

    def resolve(row):
        path = (base / row["study"] / row["filename"]).resolve()
        if not path.is_relative_to(base):
            raise ValueError("Invalid path")
        return path

    report = run(pilot["evidence"], set(pilot["reserved"]), resolve)
    tmp = folder / "section-pilot.tmp"
    tmp.write_text(json.dumps(report, indent=2), encoding="utf8")
    tmp.replace(folder / "section-pilot.json")
    print(json.dumps(report["summary"], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    main(parser.parse_args().root)
