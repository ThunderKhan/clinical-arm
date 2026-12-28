import fitz, json, re, hashlib, subprocess, os, sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from collections import Counter

def flags(t):
    words=re.findall('[a-zA-Z]+',t)
    issues=[]
    if len(t.strip())<50: issues.append('sparse')
    if len(words)>60 and sum(len(w)==1 for w in words)>len(words)*.35: issues.append('fragmented')
    if t.count('\ufffd')>=3 or sum(ord(c)<32 and c not in '\r\n\t' for c in t)>=3: issues.append('encoding')
    return issues

def scan(job):
    path,study,sha,out=job
    if hashlib.sha256(path.read_bytes()).hexdigest()!=sha: raise ValueError(study)
    dest=out/(study+'.json')
    if dest.exists():
        old=json.loads(dest.read_text(encoding='utf8'))
        if old['sha256']==sha and not any(r['error'] for r in old['rows']):return old['rows']
    rows=[]
    with fitz.open(path) as doc:
        for page in doc:
            native=page.get_text()
            issues=flags(native)
            candidate=None
            error=None
            if issues:
                try:
                    dpi=min(160,int(2400*72/max(page.rect.width,page.rect.height)))
                    png=page.get_pixmap(dpi=max(1,dpi),colorspace=fitz.csGRAY).tobytes('png')
                    candidate=subprocess.run(['tesseract','stdin','stdout','-l','eng'],input=png,
                        capture_output=True,check=True,timeout=60,env=dict(os.environ,OMP_THREAD_LIMIT='1')).stdout.decode()
                except (subprocess.SubprocessError,OSError,RuntimeError) as exc:error=str(exc)
            rows.append(dict(study=study,page=page.number+1,native=native,ocr=candidate,error=error,
                             before=issues,after=flags(candidate) if candidate else issues))
    tmp=dest.with_suffix('.tmp')
    tmp.write_text(json.dumps(dict(sha256=sha,rows=rows)),encoding='utf8')
    tmp.replace(dest)
    return rows

if __name__=='__main__':
    lock=json.loads(Path(__file__).with_name('train-lock.json').read_text())
    out=Path('private-pages')
    out.mkdir(exist_ok=True)
    jobs=[(Path(sys.argv[1])/(s+'.pdf'),s,h,out) for s,h in lock.items()]
    with ProcessPoolExecutor(max_workers=int(sys.argv[2]) if len(sys.argv)>2 else 3) as pool:
        rows=[r for group in pool.map(scan,jobs) for r in group]
    print(len(rows),sum(bool(r['before']) for r in rows),sum(bool(r['after']) for r in rows),sum(bool(r['error']) for r in rows))
