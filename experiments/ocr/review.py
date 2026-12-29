"""Show one page and both text layers locally without exporting protocol images."""
import base64,hashlib,json,sys,webbrowser,fitz
from pathlib import Path
from html import escape
from report import risk

if __name__=='__main__':
    folder,study,num=sys.argv[1:]
    sha=json.loads(Path(__file__).with_name('train-lock.json').read_text())[study]
    pdf=Path(folder)/(study+'.pdf')
    data=json.loads(Path('private-pages',study+'.json').read_text(encoding='utf8'))
    if hashlib.sha256(pdf.read_bytes()).hexdigest()!=sha or data['sha256']!=sha:raise ValueError(study)
    row=data['rows'][int(num)-1]
    if row['page']!=int(num):raise ValueError(num)
    with fitz.open(pdf) as doc:
        image=base64.b64encode(doc[int(num)-1].get_pixmap(dpi=140).tobytes()).decode()
    dest=Path('private-pages/review.html').resolve()
    html="""<!doctype html><meta charset=utf-8><style>body{font:16px system-ui;color:#153837}main{display:grid;grid-template-columns:48% 26% 26%}section{height:86vh;overflow:auto;padding:8px}pre{white-space:pre-wrap;overflow-wrap:anywhere}img{width:100%}</style>"""
    html+=f'<h3>{study} · PDF page {num} · Check values, units, negations and symbols</h3><main><section><img src="data:image/png;base64,{image}"></section>'
    for label,key in [('Original text','native'),('OCR suggestion','ocr')]:
        text=row[key] or ''
        html+=f'<section><b>{label}</b><pre>{escape(text)}</pre></section>'
    dest.write_text(html+'</main>',encoding='utf8')
    webbrowser.open(dest.as_uri())
