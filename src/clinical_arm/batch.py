"""Replay curated silver spans against pinned training PDFs only."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import re

from .annotation import clean, STAFF
from .cohort import training_ids, training_pages
from .dataset import read, save, encode, fingerprints
from .passages import passages, PATTERNS
from .ranking import SIZE


def verify(pages, span):
    page, start, end, digest = span
    if any(type(n) is not int for n in span[:3]) or not 1 <= page <= len(pages):
        raise ValueError("invalid page or offset")
    text = pages[page-1]
    if not 0 <= start < end <= len(text):
        raise ValueError("invalid span")
    quote = text[start:end]
    if sha256(quote.encode()).hexdigest()[:16] != digest:
        raise ValueError("quote changed")
    return dict(page=page, snippet=quote)


SECTION = {
    "objective": r"primary objectives?",
    "inclusion_criteria": r"inclusion criteria",
    "exclusion_criteria": r"exclusion criteria",
    "primary_endpoints": r"primary endpoints?",
    "secondary_endpoints": r"secondary endpoints?",
}


def section_windows(pages, field):
    """Bounded heading search independent of annotations and registry labels."""
    if field not in SECTION:
        return []
    pattern = re.compile(r"\b" + SECTION[field] + r"\b", re.I)
    windows = []
    for page, text in enumerate(pages, 1):
        for match in pattern.finditer(text):
            tail = text[match.end():].lstrip(": ")
            if len(tail) < 50 or tail.startswith(("...", "…", "#")):
                continue
            window = text[match.start():match.start()+1600]
            score = int(match[0][0].isupper()) + int(tail[0].isupper() or tail[0].isdigit() or tail[0] in "•-")
            windows.append((score, page, window))
    windows.sort(key=lambda item: -item[0])
    return [(page, window) for _, page, window in windows[:3]]


FOCUSED = {
    "objective": r"(?:primary (?:aim|objective)|purpose of this study)(?: of (?:this|the) (?:study|trial))?[: ]+(?:is )?(?:• | )?to ",
    "study_duration": r"(?:maximum duration of subject involvement|participation will last|duration of (?:the )?(?:study|trial)|(?:study|trial) duration|duration of study participation).{0,70}?\d+\s*(?:months?|weeks?|years?|days?)",
    "primary_endpoints": r"primary (?:efficacy )?(?:endpoint|outcome(?: measure)?)\b(?: of (?:this|the) (?:study|trial))?[: ]+(?:is |will be |• | |The |Change )",
    "secondary_endpoints": r"secondary (?:endpoints|outcome measures) (?:are|include)",
}


def focused_windows(pages, field):
    """Include direct statements, even when a heading is absent."""
    if field == "exclusion_criteria":
        hits = []
        for page, text in enumerate(pages, 1):
            for match in re.finditer(field.replace("_", " "), text, re.I):
                tail = text[match.end():].lstrip(": ")
                if tail and not re.match(r"(?:[1-9]\.|[-•]|[IE] 01)", tail):
                    continue
                hits.append((page, text[match.start():match.start()+1500]))
                if page < len(pages) and len(tail) < 1500:
                    hits.append((page+1, pages[page][:800]))
                if len(hits) >= 4:
                    return hits[:4]
        return hits
    if field not in FOCUSED:
        return []
    pattern = re.compile(FOCUSED[field], re.I)
    hits = []
    for i, text in enumerate(pages, 1):
        for match in pattern.finditer(text):
            hits.append((i, text[max(0, match.start()-30):match.start()+550]))
    return hits if len(hits) <= 4 else hits[:2] + hits[-2:]


def model_input(pages, choices, field, *, expanded=False):
    # Never use the answer, label offsets or registry to select context.
    texts = [(i, text) for i, text in enumerate(pages[:2], 1)]
    texts.extend((c["page"], c["snippet"]) for c in choices[field])
    texts.extend(section_windows(pages, field))
    if expanded:
        texts.extend(focused_windows(pages, field))
        if field == "therapeutic_area":
            texts.extend((c["page"], c["snippet"]) for c in choices.get("study_title", []))
    return [dict(page=i, text=STAFF.split(clean(t), maxsplit=1)[0][:1800])
            for i, t in texts if t]


AREAS = ("Allergy & Immunology", "Cardiology", "Endocrinology & Metabolism",
         "Infectious Diseases", "Nephrology", "Neurology", "Oncology",
         "Psychiatry", "Respiratory Medicine", "Urology")


def request(field, inputs, *, expanded=False):
    if expanded and field == "therapeutic_area":
        return ("Classify the primary therapeutic area from the study title. "
                "Use one of " + encode(AREAS) + ". Return only JSON with "
                '"therapeutic_area" (one category) and "evidence" (the verbatim title). '
                'If unclear return {"therapeutic_area":"unknown"}. Protocol pages:\n'
                + encode(inputs))
    rule = "planned whole-study enrollment as a positive integer" if field == SIZE else "a list of exact excerpts"
    shape = encode({field: 123 if field == SIZE else ["exact excerpt"]})
    prompt = (f"Extract {field} as {rule} from the protocol. "
              f"Return only one JSON object in this format: {shape}. "
              f'If missing or ambiguous use {{"{field}": "unknown"}}. '
              "No Markdown, no explanations, no outer array. Protocol pages:\n")
    return prompt + encode(inputs)


def annotate(study, pages, spans, approved, *, choices=None, expanded=False):
    if choices is None:
        choices = passages(pages)
    if not spans.keys() <= choices.keys():
        raise ValueError("unexpected field")
    rows = []
    for field, candidates in choices.items():
        row = dict(study_id=study, field=field)
        if field in approved:
            rows.append(dict(row, status="human_reviewed"))
            continue
        if field not in spans:
            conflict = field == SIZE and len({c["value"] for c in candidates}) > 1
            status = "conflict" if conflict else "unreviewed" if candidates else "missing_passage"
            rows.append(dict(row, status=status))
            continue
        evidence = verify(pages, spans[field])
        inputs = model_input(pages, choices, field, expanded=expanded)
        quote = evidence["snippet"]
        visible = any(c["page"] == evidence["page"] and quote in c["text"] for c in inputs)
        if field == SIZE:
            counts = {c["value"] for c in candidates if c["page"] == evidence["page"]
                      and quote in c["snippet"] and re.search(rf"(?<![\d.]){c['value']}(?!\d|\.\d)", quote.replace(",", ""))}
            if len(counts) != 1 or counts != {c["value"] for c in candidates}:
                rows.append(dict(row, status="conflict", evidence=evidence))
                continue
            value = counts.pop()
        else:
            value = [quote]
        row.update(evidence=evidence, status="silver" if visible else "retrieval_miss")
        if visible:
            row["messages"] = [dict(role="user", content=request(field, inputs)),
                               dict(role="assistant", content=encode({field: value}))]
        rows.append(row)
    return rows


def run(data, limit=66):
    lock = read(data / "cohort-v1.json")
    ids = training_ids(lock, 0)
    spans = read(data / "fold0-spans.json")
    if set(ids) != set(spans) or not 1 <= limit <= len(ids):
        raise ValueError("unexpected cohort or limit")
    root = data / "expanded/fold-0"
    out = root / f"batch-{limit}"
    out.mkdir(parents=True, exist_ok=True)
    for name in ("report.json", "silver.jsonl", "review.jsonl"):
        (out / name).unlink(missing_ok=True)
    hashes = fingerprints(lock)
    records = []
    version = sha256(b"".join(p.read_bytes() for p in sorted(Path(__file__).parent.glob("*.py")))).hexdigest()
    for study in ids[:limit]:
        form = read(root / f"{study}.review.json")
        if (form["study_id"], form["fold"], form["sha256"]) != (study, 0, hashes[study]):
            raise ValueError("stale human review")
        if set(form["fields"]) != set(PATTERNS):
            raise ValueError("incomplete review form")
        approved = {f for f,d in form["fields"].items() if d["status"] == "approved"}
        texts = training_pages(lock, 0, study, data / "protocols")
        pages = [" ".join(t.split()) for t in texts]
        path = out / f"{study}.json"
        key = sha256(encode([version, study, pages, spans[study], sorted(approved)]).encode()).hexdigest()
        cached = read(path) if path.exists() else {}
        if isinstance(cached, dict) and cached.get("key") == key and cached.get("digest") == sha256(encode(cached.get("rows")).encode()).hexdigest():
            rows = cached["rows"]
        else:
            rows = annotate(study, pages, spans[study], approved)
            save(path, encode(dict(key=key, rows=rows, digest=sha256(encode(rows).encode()).hexdigest())))
        records.extend(rows)
    silver = [r for r in records if r["status"] == "silver"]
    review = [r for r in records if r["status"] not in ("silver", "human_reviewed")]
    for name, group in (("silver", silver), ("review", review)):
        save(out / f"{name}.jsonl", "".join(encode(r)+"\n" for r in group))
    report = dict(studies=limit, silver_studies=len({r["study_id"] for r in silver}),
                  statuses=dict(Counter(r["status"] for r in records)),
                  fields={f:sum(r["field"] == f for r in silver) for f in PATTERNS})
    save(out / "report.json", json.dumps(report, indent=2))
    return report
