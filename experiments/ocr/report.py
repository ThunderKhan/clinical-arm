import csv,json,re,sys
from pathlib import Path
from collections import Counter
from html import escape

def risk(t):
    return re.findall(r'[<>≤≥]=?|\d+(?:[.,]\d+)*|\b(?:not|except|without|unless|no)\b',t.lower())

def build():
    lock=json.loads(Path(__file__).with_name('train-lock.json').read_text())
    stats=Counter()
    queue=[]
    texts={}
    for study,h in lock.items():
        data=json.loads(Path('private-pages',study+'.json').read_text(encoding='utf8'))
        if data['sha256']!=h: raise ValueError(study)
        texts[study]=[[],[]]
        for row in data['rows']:
            stats['pages']+=1
            n,o=row['native'],row['ocr'] or ''
            for i,t in enumerate((n,o)):texts[study][i].append(' '.join(t.split()))
            if not row['before']:continue
            stats['flagged']+=1
            stats['errors']+=bool(row['error'])
            clear=not row['after']
            stats['cleared']+=clear
            changed=risk(n)!=risk(o)
            stats['cleared_with_changed_tokens']+=clear and changed
            queue.append([study,row['page'],' '.join(row['before']),' '.join(row['after']),changed,len(n),len(o)])
    with open('queue.csv','w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['study','page','native_flags','ocr_flags','tokens_differ','native_chars','ocr_chars'])
        w.writerows(queue)
    if len(sys.argv)>1:
        for line in Path(sys.argv[1]).read_text(encoding='utf8').splitlines():
            r=json.loads(line)
            native,ocr=texts[r['study']]
            q=' '.join(r['text'].split())
            hit=any(q in p for p in native)
            stats['criteria']+=1
            stats['native_hits']+=hit
            stats['extra_hits']+=not hit and any(q in p for p in ocr)
    print(json.dumps(stats,indent=2))

if __name__=='__main__':build()
