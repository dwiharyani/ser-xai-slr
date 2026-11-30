"""Read public categorical columns; author XLSX files with the Artifact Tool JS exporter.
Usage: python scripts/export_public_coder_tables.py FIRST_CODER.xlsx SECOND_CODER.xlsx
Requires openpyxl (reading only), Node.js and @oai/artifact-tool.
"""
from pathlib import Path
import json,sys,re,subprocess,tempfile,openpyxl
R=Path(__file__).resolve().parents[1]
if len(sys.argv)!=3:raise SystemExit(__doc__)
pairs={x['id']:x for x in json.loads((R/'public/data/agreement_pairs.json').read_text())}
sets=[]
with tempfile.TemporaryDirectory() as folder:
    paths=[]
    for kind,path in zip(('First','Second'),sys.argv[1:]):
        w=openpyxl.load_workbook(path,data_only=True,read_only=True);vs=list(w['Coding'].values)
        values=[vs[0]]+[v for v in vs[1:] if re.fullmatch(r'M-\d{4}',str(v[0]))]
        cols=list(range(4))+list(range(5,19))
        public=[[v[i] for i in cols] for v in values]
        for v in values[1:]:
            for j,d in enumerate(('d1','d2','d3'),5): assert v[j]==pairs[v[0]][d+kind],(v[0],d,kind)
        ids={v[0] for v in public[1:]};assert ids==set(pairs);sets.append(ids)
        for row in public[1:]:
            row[1]=int(row[1]) if row[1] else None
            for j,v in enumerate(row):
                if isinstance(v,str) and v.startswith(('=','+','-','@')):row[j]="'"+v
        dest=Path(folder)/f'{kind}.json';dest.write_text(json.dumps({'source':Path(path).name,'kind':kind,'rows':public}));paths.append(str(dest))
        if kind=='First':
            code=list(w['Codebook'].values);headers=code[0]
            records=[dict(zip(headers,v)) for v in code[1:] if v[0]]
            (R/'public/data/codebook.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')
            import csv
            with (R/'public/downloads/codebook.csv').open('w',newline='',encoding='utf-8-sig') as f:
                writer=csv.DictWriter(f,fieldnames=headers,lineterminator='\n');writer.writeheader();writer.writerows(records)
    assert sets[0]==sets[1]
    subprocess.run(['node',str(R/'scripts/export_public_coder_tables.mjs'),*paths],check=True,cwd=R)
