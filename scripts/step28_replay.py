"""Compare Studio's saved outputs with both generations of source checks."""
from step24_benchmark import prepare, ROOT, read, detail, summarize, digest
from clinical_arm.source_checks import enrollment, suggestions
from clinical_arm.explicit import recover
from pathlib import Path
import sys

docs, refs = prepare(Path(sys.argv[1]), Path("models/clinical-arm-v3.zip"))
runs = {}
coverage = 0
for study, raw in docs.items():
    checkpoint = read(ROOT / "benchmark" / f"{study}-studio.json")
    result = checkpoint["result"]
    assert digest(result)==checkpoint["digest"] and checkpoint['identity']['study']==study
    pages = [' '.join(p.split()) for p in raw]
    for f, old in result['fields'].items():
        new = recover(f, raw, old)
        if f == 'estimated_sample_size':
            updated = enrollment(raw,new)
            print(study,new['value'],updated['value'],refs[study+'/'+f]['value'])
            new = updated
        result['fields'][f]=detail(new,pages)
    runs[study]=result
    hints=suggestions(raw)
    coverage+=len(hints)
    assert all(e['snippet'] in pages[e['page']-1] for items in hints.values() for e in items)
metrics=summarize(docs,refs,runs)['overall']
print(coverage,{k:metrics[k] for k in ('tp','fp','fn','f1')})
