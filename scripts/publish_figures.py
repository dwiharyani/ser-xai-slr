"""Render the 11 generated figure PDFs to web PNGs and package both formats.
Usage: python scripts/publish_figures.py GENERATED_DIRECTORY
Requires PyMuPDF. Does not redesign or infer plotted values.
"""
from pathlib import Path
import json,sys,shutil,hashlib,csv,zipfile
import fitz
R=Path(__file__).resolve().parents[1];D=R/'public/data';P=R/'public/figures/paper';W=R/'public/downloads'
source=Path(sys.argv[1]);mapping=[('concept','Conceptual overview'),('prisma','PRISMA selection flow'),('taxonomy','Four-dimensional taxonomy'),('years','Publication profile'),('rq1','Explanation–model relationship'),('rq2','Explained target and temporal resolution'),('methods','Explanation methods'),('rq3_heatmap','Method families by explained target'),('rq4_eval','Explanation evaluation'),('rq4_data','Corpus, language and model contexts'),('agenda','Evidence gaps and research agenda')]
figures=[]
for n,(stem,title) in enumerate(mapping,1):
    name=f'fig{n:02}';pdf=P/f'{name}.pdf';shutil.copy2(source/f'fig_{stem}.pdf',pdf)
    doc=fitz.open(pdf);assert len(doc)==1
    doc[0].get_pixmap(dpi=250).save(P/f'{name}.png')
    figures.append({'id':name,'title':title,'source':f'fig_{stem}.pdf','note':'Author-supplied vector PDF from XAI_SER_Manuscript_Source_67_Studies.zip; 250 dpi PNG rendering.','denominator':67,'sha256':hashlib.sha256(pdf.read_bytes()).hexdigest()})
(D/'figures.json').write_text(json.dumps(figures,indent=2)+'\n')
refs=json.loads((R/'config/refnum.json').read_text());studies=json.loads((D/'eligibility_source.json').read_text())
with (W/'figure_references.csv').open('w',newline='',encoding='utf-8-sig') as f:
    writer=csv.DictWriter(f,fieldnames=['referenceNumber','id','title','doi','citationKey','reportRole'],lineterminator='\n');writer.writeheader()
    for s in sorted((s for s in studies if s['decision'] in ('Include','Companion')),key=lambda s:int(refs[s['id']])):
        writer.writerow({'referenceNumber':refs[s['id']],'id':s['id'],'title':s['title'],'doi':s['doi'],'citationKey':s['citationKey'],'reportRole':s['decision']})
with zipfile.ZipFile(W/'XAI_SER_Figures_67_Studies.zip','w',zipfile.ZIP_DEFLATED) as z:
    for fig in figures:
        for ext in ('png','pdf'):z.write(P/f"{fig['id']}.{ext}",f"{fig['id']}.{ext}")
    z.write(W/'figure_references.csv','figure_references.csv')
    z.writestr('README.md','All 11 author-supplied figures from the corrected XAI_SER_Manuscript_Source_67_Studies.zip. Figure 11 reference numbers use the supplied refnum.json; resolve them in figure_references.csv. The corrected manuscript and supplementary data both use the 67-study synthesis.\n')
print('Published 11 figures, reference index and ZIP')
