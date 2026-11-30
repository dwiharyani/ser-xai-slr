"""Rebuild the public snapshot from the supplied 30 November 2026 workbooks.

Usage: python scripts/rebuild_latest.py FINAL.xlsx QA.xlsx SCREENING.xlsx
Requires openpyxl for read-only extraction. Original workbooks stay outside this repository.
Public exports omit full abstracts and free-text independent-reviewer notes.
"""
from pathlib import Path
import csv, json, re, hashlib, collections, sys, zipfile, io
import openpyxl
R=Path(__file__).resolve().parents[1]
D=R/'public/data'; W=R/'public/downloads'
D.mkdir(parents=True,exist_ok=True); W.mkdir(exist_ok=True)
if len(sys.argv)!=4: raise SystemExit(__doc__)
inputs=[Path(x).resolve() for x in sys.argv[1:]]
final,qa_book,screen_book=[openpyxl.load_workbook(p,data_only=True,read_only=True) for p in inputs]
def save(n,obj): (D/f'{n}.json').write_text(json.dumps(obj,ensure_ascii=False,indent=2,default=str)+'\n',encoding='utf8')
def cfg(n): return json.loads((R/f'config/{n}.json').read_text())
def txt(v): return '' if v is None else str(v).strip()
def ids(v): return re.findall(r'M-\d{4}',txt(v))
def rows(w,s,h=4):
    values=list(w[s].values); heads=[txt(x) for x in values[h-1]]
    return [(n,dict(zip(heads,row))) for n,row in enumerate(values[h:],h+1) if any(x is not None for x in row)]
def records(w,s,h=4,key='Master ID'):
    return [(n,v) for n,v in rows(w,s,h) if re.fullmatch(r'M-\d{4}',txt(v.get(key)))]
def csv_text(items):
    out=io.StringIO(newline=''); keys=list(dict.fromkeys(k for row in items for k in row))
    writer=csv.DictWriter(out,fieldnames=keys,lineterminator='\n'); writer.writeheader()
    for row in items:
        vals={k:json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v for k,v in row.items()}
        writer.writerow({k:"'"+v if isinstance(v,str) and v.startswith(('=','+','-','@')) else v for k,v in vals.items()})
    return out.getvalue()
def export(n,items): (W/f'{n}.csv').write_text(csv_text(items),encoding='utf-8-sig')
prisma=[{'stage':'Distinct studies included' if v['Stage / unit']=='Included reports' else v['Stage / unit'],
         'sourceStage':v['Stage / unit'],'count':v['N'],'basis':v['Source or derivation'],'interpretation':v['Interpretation']}
        for _,v in rows(final,'PRISMA') if v.get('Stage / unit')]
flow={v['sourceStage']:int(v['count']) for v in prisma}
el=[]
for row,v in records(final,'Eligibility'):
    el.append({'id':v['Master ID'],'decision':v['Full-text decision'],'gate':v['QA result'],'total':v['QA total /7'],
        'reasonCode':v['Code'],'rationale':v['Rationale or main result'],'locator':v['Page / figure / table'],
        'title':v['Title'],'year':v['Year'],'doi':v['DOI'],'route':v['Identification route'],
        'citationKey':v['BibTeX key'],'studyFamily':v['Study family'],
        'source':{'file':inputs[0].name,'sheet':'Eligibility','row':row}})
E={v['id']:v for v in el}
qa_vals={v['Master ID']:dict(v,sourceRow=n) for n,v in records(final,'QA')}
qa_fixed={v['Study ID']:v for _,v in records(qa_book,'QA',key='Study ID')}
assert set(E)==set(qa_vals)==set(qa_fixed) and len(E)==89
qnames=['Q1 task','Q2 data','Q3 protocol','Q4 XAI approach','Q5 XAI evidence','Q6 recognition results','Q7 interpretation']
qa=[]; discrepancies=[]
for i,e in E.items():
    q=qa_vals[i]; scored=e['gate'] in ('Pass','Fail'); state='Included study' if e['decision']=='Include' else 'Companion report' if e['decision']=='Companion' else 'Excluded after QA' if scored else 'Excluded at eligibility'
    scores={f'Q{k}':float(q[n]) if scored else None for k,n in enumerate(qnames,1)}
    total=sum(scores.values()) if scored else None
    if scored:
        assert total==float(q['Total /7'])==float(qa_fixed[i]['Total /7']),i
        assert all(float(q[n])==float(qa_fixed[i][n]) for n in qnames),i
        assert all(x in (0,.5,1) for x in scores.values()),i
        passed=total>=4 and all(scores[x]>0 for x in ('Q1','Q4','Q5'))
        assert passed==(e['gate']=='Pass'),i
        if total!=e['total']: discrepancies.append({'kind':'QA summary total','id':i,'detail':f"Eligibility: {e['total']}; criterion-level QA: {total}. Public total uses Q1–Q7."})
        e['total']=total
    qa.append({'id':i,'year':e['year'],'title':e['title'],'doi':e['doi'],'state':state,
        'decision':e['decision'],'finalDecision':e['decision'],'gate':e['gate'],'total':total,
        'scorePublicationStatus':'QA after eligibility' if scored else 'Eligibility exclusion; QA not applicable',
        'reasonCode':e['reasonCode'],'reason':e['rationale'],'locator':e['locator'],
        'justification':q['Criterion-level justification'] if scored else None,
        'source':{'file':inputs[0].name,'sheet':'QA','row':q['sourceRow']},**scores})
# Database screening metadata: retain dispositions, never redistribute abstracts.
original={v['Study ID']:v for _,v in records(screen_book,'Screening',1,'Study ID')}
screens=[]
for row,v in records(final,'Screening 597'):
    i=v['Master ID']; meta=original[i]
    screens.append({'id':i,'year':v['Year'],'title':v['Title'],'databases':v['Sources'],'doi':v['DOI'],
        'publicationType':meta.get('Document type'),'currentDecision':v['Title/abstract decision'],
        'abstractAvailable':bool(meta.get('Full abstract / supplied summary')),
        'fullTextState':v.get('Full-text decision') or 'Not advanced',
        'source':{'file':inputs[0].name,'sheet':'Screening 597','row':row}})
# Both citation rounds are recorded in the final workbook. Report IDs are in its report table.
citation_rows=list(final['Citation search'].values)
reports={str(v[1]):v for v in citation_rows if re.fullmatch(r'M-08\d{2}',txt(v[0])) and re.fullmatch(r'W\d+',txt(v[1]))}
alex=[]; archive_records=[]
for row,v in enumerate(citation_rows,1):
    if not re.fullmatch(r'W\d+',txt(v[0])) or not isinstance(v[1],(int,float)): continue
    archive_records.append(dict(zip(['openalex_id','year','doi','title_if_recorded','queries','decision'],v[:6])))
    if not txt(v[5]).startswith(('Sought:','Excluded at title/abstract:')):continue
    sought=txt(v[5]).startswith('Sought:'); report=reports.get(v[0]); i=report[0] if report else 'OA-'+v[0]
    title=(report[2] if report else v[3]) or 'Title not retained in the archived export'
    alex.append({'id':i,'openalexId':v[0],'year':v[1],'title':title,'databases':'OpenAlex citation searching',
        'doi':v[2],'publicationType':'Not recorded','queryIds':v[4],'ruleCode':v[5],
        'currentDecision':'Full text sought' if sought else 'Excluded at title/abstract',
        'abstractAvailable':False,'fullTextState':E[i]['decision'] if i in E else 'Not retrieved' if sought else 'Not advanced',
        'source':{'file':inputs[0].name,'sheet':'Citation search','row':row}})
assert len(screens)==597 and len(alex)==636 and sum(a['currentDecision']=='Full text sought' for a in alex)==14
sc_all=screens+alex
assert len({v['id'] for v in sc_all})==1233
ex={v['Master ID']:v for _,v in records(final,'Extraction')}
rawtax={v['Master ID']:v for _,v in records(final,'Taxonomy')}
for q in qa:
    x=ex.get(q['id'],{}); a=rawtax.get(q['id'],{})
    q.update({'methods':x.get('XAI methods (multilabel)'),'target':x.get('Explanation target'),
              'observedOutput':x.get('Observed output and interpretation'),'input':a.get('Input to explained system')})
mem=[{'dimension':v['Dimension'],'category':str(v['Category']),'reportedCount':v['Studies'],
      'ids':ids(v['Contributing Master IDs']),'sourceRow':n} for n,v in rows(final,'Synthesis') if v.get('Dimension')]
for m in mem:
    assert m['reportedCount']==len(set(m['ids'])) and set(m['ids'])<={i for i,e in E.items() if e['decision']=='Include'},m
def memberships(dim,i):return [str(m['category']) for m in mem if m['dimension']==dim and i in m['ids']]
d1map=cfg('d1map');fam=cfg('family');corp=cfg('corpus');study=[]
for rec in el:
    if rec['decision']!='Include':continue
    i=rec['id'];a=rawtax.get(i,{});x=ex.get(i,{});s=next((p for p in sc_all if p['id']==i),{})
    methods=memberships('XAI method',i)
    if not methods: methods=[z.strip() for z in txt(a.get('D4 Implemented methods')).split(',') if z.strip()]
    data=memberships('Named corpus in evaluated pipeline',i)
    if not data: data=[z.strip() for z in txt(x.get('Corpora in evaluated pipeline')).split(',') if z.strip()]
    d1raw=txt(a.get('D1 Relation to model'));d2raw=txt(a.get('D2 Temporal evidence'))
    d2='Aggregated' if d2raw.startswith('Reported evidence summarized') else 'Unresolved' if d2raw.startswith('Temporal correspondence unresolved') else 'Localised' if ('localiz' in d2raw.lower() or 'time-preserving' in d2raw.lower()) else 'Unresolved'
    d1=d1map.get(d1raw,d1raw or 'Not coded')
    speech=txt(a.get('Speech information explained'));speech=speech if speech in ('Acoustic','Lexical','Acoustic and lexical') else 'Not coded'
    deliveryraw=txt(a.get('Delivery format'))
    delivery='Includes audible output' if 'audio' in deliveryraw.lower() or 'audible' in deliveryraw.lower() else 'Verbal (text, cue phrases)' if deliveryraw.startswith('Text') else 'Ranked list or prose' if deliveryraw.startswith('Prose') else 'Visual (plot, map, table)'
    languages=sorted(set(q for c in data for q in (corp[c][0].split('; ') if c in corp else ['Not mapped'])))
    elicitation=sorted(set(corp[c][1] if c in corp else 'Not mapped' for c in data))
    mgroup=txt(x.get('Model group')) or 'Not supplied'
    study.append({'id':i,'title':rec['title'],'year':rec['year'],'doi':rec['doi'],'authors':None,'citationKey':rec['citationKey'],
      'publicationType':s.get('publicationType') or memberships('Publication type',i) or 'Not supplied',
      'publicationCategory':('Conference paper' if i in cfg('publication_types')['conferenceStudyIds'] else 'Journal article'),
      'databases':s.get('databases') or rec['route'], 'd1':d1,'d1Raw':d1raw,'d2':d2,'d2Raw':d2raw,
      'd3':a.get('D3 Explained representation') or x.get('Explanation target'),
      'd4':sorted(f for f,aliases in fam.items() if set(methods)&set(aliases)),
      'methods':methods,'datasets':data,'languages':languages,'elicitation':elicitation,
      'model':x.get('Explained SER model / pipeline'),'modelGroup':mgroup, 'delivery':delivery,
      'speechInformation':speech,'input':a.get('Input to explained system'),
      'evaluation':memberships('Validation / sensitivity',i),'locator':x.get('PDF locator'),
      'fidelityEvidence':x.get('Fidelity test'),'stabilityEvidence':x.get('Stability / robustness'),
      'humanEvaluation':x.get('Human evaluation type'),'recognitionReported':any(r['id']==i and r['Q6'] is not None and r['Q6']>0 for r in qa),
      'source':{'file':'Final synthesis workbook','sheet':'Taxonomy'}})
assert len(study)==67,len(study)
# Publication category follows the explicit venue/DOI mapping supplied with Figure 4.
assert len(study)==67
save('studies',study)

c={'screened':len(sc_all),'databaseScreened':len(screens),'citationScreened':len(alex),
   'assessed':len(el),'included':len(study),'companion':sum(e['decision']=='Companion' for e in el),
   'eligible':sum(q['total'] is not None for q in qa),'passed':sum(q['gate']=='Pass' for q in qa),
   'qaFailed':sum(q['gate']=='Fail' for q in qa),'eligibilityExcluded':sum(q['state']=='Excluded at eligibility' for q in qa),
   'shap':sum('SHAP' in s['methods'] for s in study),'posthoc':sum(s['d1']=='Post-hoc analysis of a trained model' for s in study),
   'aggregated':sum(s['d2']=='Aggregated' for s in study),'localised':sum(s['d2']=='Localised' for s in study),
   'lexical':sum('lexical' in s['speechInformation'].lower() for s in study),
   'acousticAndLexical':sum(s['speechInformation']=='Acoustic and lexical' for s in study),
   'lexicalOnly':sum(s['speechInformation']=='Lexical' for s in study),
   'fidelity':sum('Direct prediction faithfulness' in s['evaluation'] for s in study),
   'human':sum('Human evaluation of explanations' in s['evaluation'] for s in study),
   'anyEvaluation':sum(bool(set(s['evaluation']) & {'Direct prediction faithfulness','Human evaluation of explanations','Controlled robustness of explanation or cue outputs','Repeated-run stability of explanations','Human task performance with explanation conditions','Automated scoring of generated rationales'}) for s in study),
   'missingOpenAlexTitles':sum('not retained' in s['title'] for s in alex)}
for prefix,source in [('database',''),('citation','Citation searching: ')]:
    for key,stage in [('Sought','Reports sought'),('NotRetrieved','Reports not retrieved'),('Assessed','Reports assessed for eligibility'),('EligibilityExcluded','Full-text exclusions'),('QaFailed','Excluded after quality appraisal')]:
        c[prefix+key]=flow[source+(stage.lower() if prefix=='citation' else stage)]
c.update(sought=c['databaseSought']+c['citationSought'],notRetrieved=c['databaseNotRetrieved']+c['citationNotRetrieved'],
         reportsIncluded=c['passed'],citationLinks=flow['Citation searching: records identified'],
         citationBackward=flow['Citation searching: backward links (references)'],citationForward=flow['Citation searching: forward links (citing works)'],citationSeeds=flow['Citation searching: seeds'])
expected={'screened':1233,'assessed':89,'included':67,'passed':68,'eligible':71,'qaFailed':3,'eligibilityExcluded':18,'sought':95,'notRetrieved':6,'shap':28,'lexical':12,'fidelity':7,'human':4}
comparison=[{'metric':k,'sourceRegister':v,'computed':c[k],'match':v==c[k]} for k,v in expected.items()]
assert all(x['match'] for x in comparison),comparison
prev= json.loads((D/'summary.json').read_text()); charts=prev['charts']
for ch in charts:
    key=ch['key'];multi=ch['multi'];counts=collections.Counter()
    for st in study:
        raw=st.get(key)
        if multi:
            for x in set(raw if isinstance(raw,list) else [raw]):counts[str(x or 'Not supplied')]+=1
        else:counts[str(raw or 'Not supplied')]+=1
    ch['denominator']=len(study)
    ch['bars']=[{'label':v,'count':n} for v,n in (sorted(counts.items()) if key=='year' else sorted(counts.items(),key=lambda z:(-z[1],z[0])))]

issues=discrepancies+[
 {'kind':'Citation metadata','id':'Citation screening','detail':'453 of 636 screened citation records have no title recorded. Abstracts are absent from the citation archive. Historical decisions are retained without inventing missing metadata.'},
 {'kind':'Source reconciliation','id':'Citation search row 22; Search log row 11','detail':'These source rows retain first-round values (5 included studies; 1,450 links). Current eligibility, PRISMA and record-level citation rows establish 8 included citation studies and 1,499 links across 7 and 29 November 2026. Public totals use those current rows.'},
 {'kind':'Source packages','id':'67-study manuscript and supplementary data','detail':'The corrected XAI_SER_Manuscript_Source_67_Studies.zip and XAI_SER_Supplementary_Data_67_Studies.zip are the authoritative release packages.'},
 {'kind':'Study versus report','id':'M-0038 / M-0444','detail':'68 passing reports represent 67 studies. Companion M-0038 is merged with M-0444 in study-level synthesis.'},
 {'kind':'Agreement denominator','id':'M-0814','detail':'67 studies are synthesized; 66 have paired independent coding in the supplied files. M-0814 is absent from the paired coding set.'}]
save('summary',{'counts':c,'comparison':comparison,'charts':charts,'issues':issues,'snapshot':'2026-11-30'})
search=[]
for n,v in rows(final,'Search log'):
    if not v.get('Source'):continue
    entry={'database':v['Source'],'occurrences':v['Records (all years)'],'dateEvidence':v['Date and limits'],'query':v['Search string']}
    if 'OpenAlex' in entry['database']:
        entry.update(occurrences=c['citationLinks'],dateEvidence='7 and 29 November 2026; 65 seed entries (64 indexed). Years 2021–2026 applied after retrieval; emotion in title or abstract.',sourceNote='Combined rounds from PRISMA and Citation search; Search log row 11 retains first-round values.')
    search.append(entry)
criteria=[v for _,v in rows(qa_book,'Criteria') if txt(v.get('Criterion')).startswith('Q')]
provenance={'snapshot':'2026-11-30','primaryWorkbook':inputs[0].name,'qaWorkbook':inputs[1].name,
 'sourceFiles':[{'file':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in inputs],
 'scope':'Emotion recognition from speech audio, alone or together with a transcript of the same speech. Explanations may refer to acoustic evidence, lexical evidence, or both. Transcript-only models are excluded.',
 'privacy':'No full abstracts, third-party article PDFs or independent-reviewer free-text notes are redistributed.',
 'reconciliations':issues,'sourcePackages':cfg('source_packages')}
audit=[{'id':s['id'],'title':s['title'],'screeningDecision':s['currentDecision'],'finalDecision':E.get(s['id'],{}).get('decision'),'source':s['databases']} for s in sc_all]
for name,data in [('screening',sc_all),('screening_source',screens),('openalex_source',alex),('qa',qa),('qa_source',qa),('eligibility_source',el),('extraction_source',[ex[s['id']] for s in study]),('taxonomy_source',[rawtax[s['id']] for s in study]),('synthesis_memberships',mem),('prisma_source',prisma),('search_log',search),('qa_criteria',criteria),('provenance',provenance),('audit_trail',audit)]:save(name,data)
for name,data in [('screening',sc_all),('openalex_records',alex),('qa',qa),('eligibility',el),('taxonomy',study),('synthesis_memberships',mem),('prisma_source',prisma),('search_log',search),('qa_criteria',criteria),('audit_trail',audit)]:export(name,data)
# Archive both rounds as recorded, without implying that raw API responses are available.
with zipfile.ZipFile(W/'XAI_SER_OpenAlex_citation_search.zip','w',zipfile.ZIP_DEFLATED) as z:
    z.writestr('records_2021_2026.csv',csv_text(archive_records).encode('utf-8-sig'))
    z.writestr('screened_records.csv',csv_text(alex).encode('utf-8-sig'))
    z.writestr('reports_sought.csv',csv_text([dict(zip(['master_id','openalex_id','title','doi','year','route','decision'],v[:7])) for v in reports.values()]).encode('utf-8-sig'))
    z.writestr('citation_search_source_rows.csv',csv_text([{'source_row':n,**{f'column_{j+1}':v for j,v in enumerate(row)}} for n,row in enumerate(citation_rows,1) if any(x is not None for x in row)]).encode('utf-8-sig'))
    z.writestr('README.md','Recorded citation-search workbook rows for 7 and 29 November 2026. Includes seeds, query logs, metadata and decisions; not raw OpenAlex API responses. Public current screened set: 636; sought: 14; included: 8. Source row 22 retains a first-round count; use PRISMA and current eligibility. Missing titles and abstracts are not reconstructed.\n')
print('COUNTS',json.dumps(c),flush=True)
