"""Offline field review. Registry values are never used as answers."""
from collections import Counter
import hashlib
import json
import re

from .pdf_extract import extract_pdf
from .verify import planned_count_spans, window_spans

FIELDS = ("objective", "inclusion_criteria", "exclusion_criteria",
          "primary_endpoints", "secondary_endpoints", "estimated_sample_size")


def propose(pages, with_spans=False):
    """Suggest page excerpts, leaving every decision pending.

    with_spans adds start/end offsets in normalized page text for passages().
    """
    proposals = {}
    for field in FIELDS:
        if field == "estimated_sample_size":
            choices = [
                {"page": page, "snippet": snippet, "value": count}
                | ({"start": start, "end": end} if with_spans else {})
                for count, page, start, end, snippet in planned_count_spans(pages)
            ]
        else:
            choices = [
                {"page": page, "snippet": snippet}
                | ({"start": start, "end": end} if with_spans else {})
                for page, start, end, snippet in window_spans(pages, field)
                if len(snippet) >= 60
            ]
        proposals[field] = choices
    return proposals


def export_row(study, field, decision, pages):
    """Validate reviewer-selected spans against freshly read PDF pages."""
    spans = decision["evidence"]
    if not isinstance(spans, list) or not spans:
        raise ValueError("approval requires evidence")
    selected = {}
    quotes = []
    for span in spans:
        page, quote = span["page"], span["snippet"]
        if type(page) is not int or page not in pages or not isinstance(quote, str):
            raise ValueError("invalid evidence")
        quote = " ".join(quote.split())
        if not quote or quote not in pages[page]:
            raise ValueError(f"quote absent from page {page}")
        selected[page] = pages[page]
        quotes.append(quote)
    answer = quotes
    if field == "estimated_sample_size":
        answer = decision["value"]
        if type(answer) is not int or answer <= 0 or len(quotes) != 1:
            raise ValueError("select one planned total and its passage")
        if not re.search(rf"(?<![\d.]){answer}(?!\d|\.\d)", quotes[0].replace(",", "")):
            raise ValueError("count absent from evidence")
    return {"study_id": study, "field": field,
            "input": [{"page": i, "text": selected[i]} for i in sorted(selected)],
            "output": {field: answer}, "evidence": spans}


def save(path, text):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)


def run(data):
    root = data / "review"
    root.mkdir(exist_ok=True)
    manifest = json.loads((data / "manifest.json").read_text(encoding="utf-8"))
    rows, counts, seen = [], Counter(), set()
    output = root / "approved.jsonl"
    output.unlink(missing_ok=True)  # failed validation must not leave stale training data
    for trial in manifest["trials"]:
        study = trial["nct_id"]
        if not re.fullmatch(r"NCT\d{8}", study) or study in seen:
            raise ValueError(f"invalid or duplicate ID {study}")
        seen.add(study)
        pdf = data / "protocols" / f"{study}.pdf"
        digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
        extraction = extract_pdf(pdf)
        if extraction["error"] or not extraction["text_based"]:
            raise ValueError(f"{study}: unreadable protocol")
        pages = {i: " ".join(text.split()) for i, text in enumerate(extraction["page_texts"], 1)}
        proposals = propose(list(pages.items()))
        save(root / f"{study}.candidates.json", json.dumps(proposals, indent=2, ensure_ascii=False))
        path = root / f"{study}.review.json"
        if not path.exists():
            blank = {f: {"status": "pending", "evidence": []} for f in FIELDS}
            save(path, json.dumps({"sha256": digest, "fields": blank}, indent=2))
        review = json.loads(path.read_text(encoding="utf-8-sig"))
        if review["sha256"] != digest or set(review["fields"]) != set(FIELDS):
            raise ValueError(f"{study}: stale or incomplete review")
        for field, decision in review["fields"].items():
            status = decision["status"]
            if status not in ("pending", "approved", "rejected", "absent"):
                raise ValueError(f"{study} {field}: invalid status")
            counts[status] += 1
            if status == "approved":
                try:
                    rows.append(export_row(study, field, decision, pages))
                except (ValueError, KeyError, TypeError) as exc:
                    raise ValueError(f"{study} {field}: {exc}") from exc
    save(output, "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))
    return dict(counts)
