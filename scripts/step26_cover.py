"""Narrow paired check on four reserved protocols with legible cover titles and phases."""
from step24_benchmark import (PROJECT, V3, read, pdf_pages, predict, load_model, attach, sha256, json)
from clinical_arm.evaluation import normalize

MARKERS = {
    "NCT02259114": ("Official Protocol Title: ", " NCT number:", "Phase IB"),
    "NCT02545517": ("Official Title of Study: ", " NCT ID:", "Phase 3"),
    "NCT02588092": ("Official Title: ", " NCT Number:", "Phase 1"),
    "NCT02615002": ("NEUP11-AD2 RANDOMIZED", " PHASE:", "PHASE: 2"),
}


def main():
    data = PROJECT / "data"
    cohort = read(data / "cohort-v1.json")
    assert set(MARKERS) <= set(cohort["split"]["test"])
    hashes = {r["nct_id"]: r["sha256"] for r in cohort["studies"]}
    docs, keys = {}, {}
    for study, (left, right, phase) in MARKERS.items():
        pdf = (data / "protocols" / (study + ".pdf")).read_bytes()
        if sha256(pdf).hexdigest() != hashes[study]:
            raise ValueError(study)
        pages = pdf_pages(pdf)
        first = " ".join(pages[0].split())
        start = first.index(left) + len(left)
        if left.endswith("RANDOMIZED"):
            start -= len("RANDOMIZED")
        title = first[start:first.index(right, start)]
        assert phase in first and title
        keys[study] = dict(study_title=[title], phase=[phase])
        docs[study] = pages
    tokenizer, base = load_model(offline=True, threads=4, buffered=True)
    model, checksum = attach(base, PROJECT / "models/clinical-arm-v3.zip")
    if checksum != V3:
        raise ValueError("Wrong adapter")
    results = {}
    for study, pages in docs.items():
        print(study)
        results[study] = {}
        for arm in ("base", "v3", "studio"):
            result = predict(arm, pages, tokenizer, model, fields=["study_title", "phase"])
            result["matches"] = [f for f, item in result["fields"].items()
                                 if normalize(item["value"]) == normalize(keys[study][f])]
            results[study][arm] = result
    path = data / "expanded/cover-check.json"
    path.write_text(json.dumps(dict(keys=keys, results=results), indent=2), encoding="utf8")
    print(path)


if __name__ == "__main__":
    main()
