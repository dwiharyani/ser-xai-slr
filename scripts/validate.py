"""Validate the committed 67-study public release using Python's standard library."""
from pathlib import Path
from collections import Counter
import json,csv,re,zipfile,hashlib
R=Path(__file__).resolve().parents[1];D=R/'public/data';W=R/'public/downloads'
read=lambda n:json.loads((D/f'{n}.json').read_text())
s=read('summary');c=s['counts'];studies=read('studies');screen=read('screening');qa=read('qa')
for rows,n in [(studies,67),(screen,1233),(qa,89)]:assert len(rows)==len({v['id'] for v in rows})==n
known={v['id'] for v in studies}; assessed={v['id'] for v in qa};screened={v['id'] for v in screen}
assert known<assessed<screened
assert c['screened']==c['databaseScreened']+c['citationScreened']==597+636
assert c['sought']==c['assessed']+c['notRetrieved']==89+6==95
assert c['assessed']==c['eligible']+c['eligibilityExcluded']==71+18
assert c['eligible']==c['passed']+c['qaFailed']==68+3
assert c['passed']==c['included']+c['companion']==67+1
for k in ('Sought','NotRetrieved','Assessed','EligibilityExcluded','QaFailed'):
    assert c['database'+k]+c['citation'+k]==c[k[0].lower()+k[1:]],k
assert c['citationLinks']==c['citationBackward']+c['citationForward']==1499
assert c['citationLinks']-569-197-80-17==c['citationScreened']
assert c['citationScreened']-622==c['citationSought']==14
assert all(x['match'] for x in s['comparison'])
assert sum(q['total'] is not None for q in qa)==71
assert {q['id'] for q in qa if q['state']=='Included study'}==known
assert {q['id'] for q in qa if q['state']=='Companion report'}=={'M-0038'}
assert {q['id'] for q in qa if q['gate']=='Fail'}=={'M-0013','M-0033','M-0806'}
for q in qa:
    vals=[q[f'Q{k}'] for k in range(1,8)]
    if q['state']=='Excluded at eligibility':assert q['total'] is None and all(v is None for v in vals)
    else:
        assert all(v in (0,.5,1) for v in vals) and sum(vals)==q['total']
        assert (q['total']>=4 and all(q[k]>0 for k in ('Q1','Q4','Q5')))==(q['gate']=='Pass')
assert Counter(v['speechInformation'] for v in studies)=={'Acoustic':55,'Acoustic and lexical':10,'Lexical':2}
assert Counter(v['d2'] for v in studies)=={'Aggregated':43,'Localised':21,'Unresolved':3}
assert Counter(v['publicationCategory'] for v in studies)=={'Conference paper':34,'Journal article':33}
assert sum('SHAP' in v['methods'] for v in studies)==28
assert all(v['d4'] and 'Not mapped' not in v['languages'] for v in studies)
family=json.loads((R/'config/family.json').read_text())
for st in studies:assert set(st['d4'])=={f for f,methods in family.items() if set(st['methods'])&set(methods)}
for m in read('synthesis_memberships'):
    assert len(m['ids'])==len(set(m['ids']))==m['reportedCount'] and set(m['ids'])<=known
    key={'XAI method':'methods','Explanation target':'d3','Named corpus in evaluated pipeline':'datasets','Validation / sensitivity':'evaluation','Publication year':'year','Explained system / broad group':'modelGroup'}.get(m['dimension'])
    if key:assert set(m['ids'])=={s['id'] for s in studies if m['category'] in (s[key] if isinstance(s[key],list) else [str(s[key])])},(m['dimension'],m['category'])
for ch in s['charts']:
    counts=Counter()
    for st in studies:
        raw=st.get(ch['key']);vals=set(raw if isinstance(raw,list) else [raw]) if ch['multi'] else [raw]
        counts.update(str(v or 'Not supplied') for v in vals)
    assert ch['denominator']==67 and counts=={b['label']:b['count'] for b in ch['bars']}
a=read('agreement');pairs=read('agreement_pairs');diff=read('agreement_disagreements')
assert a['nStudies']==len(pairs)==66 and a['missingPairIds']==['M-0814']
assert {p['id'] for p in pairs}==known-{'M-0814'}==set(read('second_coder_ids'))
assert len(a['results'])==14 and a['bootstrapResamples']==10000
assert sum(r['disagreed'] for r in a['results'])==len(diff)==56
assert len({r['id'] for r in diff})==37
for metric in a['results']:
    assert metric['n']==metric['agreed']+metric['disagreed']==66
    assert abs(metric['agreement']-metric['agreed']/66)<1e-10
    assert metric['ciLow']<=metric['kappa']<=metric['ciHigh']
    assert sum(d['dimension']==metric['dimension'] for d in diff)==metric['disagreed']
assert {r['dimension']:r['agreed'] for r in a['results'] if r['dimension'] in ('D1','D2','D3')}=={'D1':57,'D2':60,'D3':45}
assert all(r['id'] in known and set(r)=={'id','dimension','firstCoder','secondCoder'} for r in diff)
for name,n in [('screening',1233),('openalex_records',636),('qa',89),('eligibility',89),('taxonomy',67),('coding_pairs',66),('coding_disagreements',56),('coding_agreement',14),('figure_references',68)]:
    with (W/f'{name}.csv').open(encoding='utf-8-sig',newline='') as f:assert len(list(csv.DictReader(f)))==n,name
figures=read('figures');assert len(figures)==11
for fig in figures:
    pdf=R/f"public/figures/paper/{fig['id']}.pdf"
    assert pdf.exists() and hashlib.sha256(pdf.read_bytes()).hexdigest()==fig['sha256']
    assert (R/f"public/figures/paper/{fig['id']}.png").exists()
with zipfile.ZipFile(W/'XAI_SER_Figures_67_Studies.zip') as z:
    for fig in figures:
        for ext in ('png','pdf'):assert f"{fig['id']}.{ext}" in z.namelist()
with zipfile.ZipFile(W/'XAI_SER_OpenAlex_citation_search.zip') as z:
    assert len(list(csv.DictReader(z.read('screened_records.csv').decode('utf-8-sig').splitlines())))==636
# All fixed download targets in the UI must exist.
app=(R/'src/App.tsx').read_text()
for file in re.findall(r"\['([^']+\.(?:csv|xlsx|zip|md))'",app):assert (W/file).exists(),file
assert not (W/'manuscript-v6.pdf').exists()
assert not list(W.glob('*.inspect.ndjson'))
assert not any(x in app for x in ('1,211 searchable','61 included studies','86 full-text','61-study synthesis','17 November 2026','earlier 64-study'))
for name in ('protocol.md','data-dictionary.md','limitations.md','update-notes.md'):assert (R/'docs'/name).read_bytes()==(W/name).read_bytes()
print('VALID: 1,233 screened; 95 sought; 89 assessed; 71 QA-appraised; 68 passing reports; 67 studies; 66 coding pairs; 14 agreement measures; 56 differences; 11 figures.')
