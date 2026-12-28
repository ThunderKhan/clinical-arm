"""Registry-only supervision. PDF presence is an audit, never a label."""
from pathlib import Path
import json,sys,re,fitz,hashlib
from sklearn.pipeline import make_pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report

root=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_text(encoding='utf8'))
def normalize(s):return ' '.join(s.split())
def lists(text):
    parts=re.split(r'(?im)^(Inclusion|Exclusion) Criteria:[ \t]*$',text)
    if len(parts)!=5 or parts[0].strip() or [parts[i].lower() for i in (1,3)]!=['inclusion','exclusion']:return
    result={}
    for field,block in zip(['inclusion','exclusion'],parts[2::2]):
        lines=[x for x in block.splitlines() if x.strip()]
        markers=[re.fullmatch(r'(\*|[0-9]+\.) +(.+)',x) for x in lines]
        if not markers or not all(markers):return
        if not all(m[1]=='*' for m in markers) and not all(m[1]==str(i)+'.' for i,m in enumerate(markers,1)):return
        values=[m[2] for m in markers]
        if any(x.lower().strip(' .') in ('none','na','n/a','not applicable') for x in values):return
        result[field]=values
    return result

def main(data):
    ids=read(root/'split.json')['studies']
    blocked={s['nct_id'] for s in read(root/'evaluation-v1.json')}
    assert len(set(ids['train']+ids['validation']))==64 and not blocked.intersection(ids['train']+ids['validation'])
    samples={}
    seen=set()
    for split in ('train','validation'):
        rows=[]
        skipped=[]
        duplicates=0
        for study in ids[split]:
            rec=read(data/'records'/(study+'.json'))['protocolSection']
            assert rec['identificationModule']['nctId']==study
            result=lists(rec['eligibilityModule']['eligibilityCriteria'])
            if not result:
                skipped.append(study)
                continue
            pdf=data/'protocols'/(study+'.pdf')
            with fitz.open(pdf) as doc:
                pages=[normalize(p.get_text()) for p in doc]
            for field,values in result.items():
                for i,v in enumerate(values,1):
                    key=normalize(v).casefold()
                    if split=='train':seen.add(key)
                    elif key in seen:duplicates+=1
                    rows.append(dict(study=study,field=field,ordinal=i,text=v,
                        train_overlap=split!='train' and key in seen,
                        pages=[j for j,p in enumerate(pages,1) if normalize(v) in p]))
        samples[split]=rows
        print(split,'studies',len(ids[split])-len(skipped),'skipped',len(skipped),'items',len(rows),'literal PDF hits',sum(bool(r['pages']) for r in rows),'overlap',duplicates)
        (root/(split+'.jsonl')).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf8')
    train=samples['train']
    val=[r for r in samples['validation'] if not r['train_overlap']]
    model=make_pipeline(TfidfVectorizer(ngram_range=(1,2)),LogisticRegression(class_weight='balanced',random_state=42))
    model.fit([r['text'] for r in train],[r['field'] for r in train])
    pred=model.predict([r['text'] for r in val])
    print(classification_report([r['field'] for r in val],pred,digits=3))
    print('majority baseline',max(sum(r['field']==f for r in val) for f in set(pred))/len(val))
if __name__=='__main__':main(Path(sys.argv[1]))
