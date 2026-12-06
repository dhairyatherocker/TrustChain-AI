from datetime import datetime, timezone, timedelta
from itertools import combinations
from math import exp
import operator, uuid, time
import networkx as nx
from .settings import SOURCES,POLICIES,SLOTS
from .audit import digest
from .model import FEATURES

def now(): return datetime.now(timezone.utc).isoformat()
def uid(): return uuid.uuid4().hex
def agrees(a,b):
    if isinstance(a,bool) or isinstance(b,bool) or isinstance(a,str) or isinstance(b,str): return a==b
    return abs(a-b)/max(abs(a),abs(b),1)<=.15

def normalize(app):
    claims=[]; docs=[]
    for i,e in enumerate(app['evidence']):
        eid=f'e{i+1}'; doc={**e,'id':eid,'doc_hash':digest(e),'received_at':app.get('submitted_at',now())}; docs.append(doc)
        for k,v in e['payload'].items():
            claims.append(dict(id=f'{eid}:{k}',evidence_id=eid,source_id=e['source_id'],field=k,value=v,age_days=e['age_days'],observed_at=(datetime.fromisoformat(doc['received_at'])-timedelta(days=e['age_days'])).isoformat(),extraction_confidence=e['extraction_confidence'],doc_hash=doc['doc_hash']))
    return claims,docs

def resolve(claims,registry):
    groups={}; enriched=[]; conflicts=[]
    for c in claims:
        s=SOURCES[c['source_id']]; rel=registry[c['source_id']]; rec=exp(-c['age_days']/(s['stale_days']*3)); weight=rel*rec*s['verifiability']*c['extraction_confidence']
        q={**c,'reliability':rel,'resolution_score':weight,'stale':c['age_days']>s['stale_days']}; enriched.append(q); groups.setdefault(q['field'],[]).append(q)
    selected={}
    def conflict(kind,cs,severity,keep,reason):
        conflicts.append({'id':f'k{len(conflicts)+1}','type':kind,'claim_ids':[c['id'] for c in cs],'severity':min(1,severity),'resolution':{'kept_claim_id':keep['id'] if keep else None,'reason':reason,'scores':{c['id']:c['resolution_score'] for c in cs}}})
    for field,cs in groups.items():
        best=max(cs,key=lambda c:(c['resolution_score'],c['id'])); selected[field]=best
        for c in cs:
            if c['stale']: conflict('TEMPORAL_STALE',[c],c['age_days']/(2*SOURCES[c['source_id']]['stale_days']),best,'Evidence age exceeds source limit; refresh required for policy inputs.')
        for a,b in combinations(cs,2):
            if not agrees(a['value'],b['value']):
                diff=1 if isinstance(a['value'],(bool,str)) or isinstance(b['value'],(bool,str)) else abs(a['value']-b['value'])/max(abs(a['value']),abs(b['value']),1)
                conflict('VALUE_MISMATCH',[a,b],diff/.5,best,'Highest reliability × recency × verifiability × extraction confidence wins.')
                if abs(a['reliability']-b['reliability'])>=.25: conflict('SOURCE_DISAGREE',[a,b],abs(a['reliability']-b['reliability'])*.5,best,'Sources have materially different reliability.')
    if selected.get('employment_status',{}).get('value')=='employed' and selected.get('tenure_months',{}).get('value')==0:
        conflict('LOGICAL',[selected['employment_status'],selected['tenure_months']],.6,None,'Employment status contradicts zero tenure.')
    for c in enriched: c['status']='SELECTED' if selected[c['field']]['id']==c['id'] else 'CONTESTED' if not agrees(c['value'],selected[c['field']]['value']) else 'CORROBORATING'
    return selected,enriched,conflicts

def missing_info(claims):
    out=[]
    for slot,s in SLOTS.items():
        matches=[c for c in claims if c['field']==s['field'] and ('source' not in s or c['source_id']==s['source']) and not c['stale'] and c['extraction_confidence']>=.7]
        if not matches: out.append({'slot':slot,'weight':s['weight'],'impact_note':'Required fresh, adequately extracted evidence unavailable'})
    return out

def policy_check(selected,loan):
    def val(field):
        required={'debt_to_income':['income','monthly_debt'],'loan_amount_to_income':['income']}.get(field,[field]); cs=[selected.get(k) for k in required]; ids=[c['id'] for c in cs if c]
        if any(not c or c['stale'] or c['extraction_confidence']<.7 for c in cs): return None,ids
        vs=[c['value'] for c in cs]
        return (vs[1]/vs[0] if field=='debt_to_income' else loan/vs[0] if field=='loan_amount_to_income' else vs[0]),ids
    results=[]
    for p in POLICIES:
        v,ids=val(p['field']); status='UNKNOWN' if v is None else 'PASS' if {'>=':operator.ge,'<=':operator.le,'==':operator.eq}[p['op']](v,p['value']) else 'FAIL'
        results.append({**p,'actual':v,'status':status,'claim_ids':ids})
    return {'rules':results,'hard_fail':any(p['severity']=='HARD' and p['status']=='FAIL' for p in results),'hard_unknown':any(p['severity']=='HARD' and p['status']=='UNKNOWN' for p in results),'rules_passed':[p['id'] for p in results if p['status']=='PASS'],'rules_failed':[p for p in results if p['status']=='FAIL']}

def compute_confidence(p,rel,conflicts,missing):
    certainty=max(p,1-p); cp=min(.5,sum(c['severity']*({'VALUE_MISMATCH':.25,'SOURCE_DISAGREE':.12,'TEMPORAL_STALE':.2,'LOGICAL':.25,'POLICY_VS_MODEL':.15}[c['type']]) for c in conflicts)); mp=min(.4,sum(x['weight'] for x in missing)); return dict(model_certainty=certainty,evidence_reliability=rel,conflict_penalty=cp,missing_penalty=mp,final=certainty*rel*(1-cp)*(1-mp))

def graph(app,docs,claims,selected,conflicts,missing,policy,did):
    g=nx.MultiDiGraph()
    def node(i,label,kind,**attrs): g.add_node(i,label=label,kind=kind,**attrs)
    def edge(a,b,kind): g.add_edge(a,b,kind=kind)
    node('application','Application','application'); node(did,'Decision','decision')
    for d in docs:
        sid='source:'+d['source_id']; node(sid,d['source_id'],'source'); node(d['id'],d['id'],'evidence',doc_hash=d['doc_hash']); edge('application',d['id'],'HAS_EVIDENCE'); edge(d['id'],sid,'PROVIDED_BY')
    for c in claims:
        node(c['id'],f"{c['field']}: {c['value']}",'claim',status=c['status']); edge(c['evidence_id'],c['id'],'ASSERTS')
        if c['status']=='SELECTED': edge(c['id'],did,'INFLUENCES')
        elif c['status']=='CORROBORATING': edge(c['id'],selected[c['field']]['id'],'SUPPORTS')
    for c in conflicts:
        ids=c['claim_ids'];
        if len(ids)>=2: edge(ids[0],ids[1],'CONTRADICTS')
    for m in missing: node(m['slot'],m['slot'],'missing'); edge(m['slot'],'application','REQUIRED_BY')
    for p in policy['rules']:
        node(p['id'],p['id']+' '+p['status'],'policy'); edge(p['id'],did,'CONSTRAINS')
        for i in p['claim_ids']: edge(i,p['id'],'EVALUATED_BY')
    return {'nodes':[{'id':i,**a} for i,a in g.nodes(data=True)],'edges':[{'source':a,'target':b,**d} for a,b,d in g.edges(data=True)]}

def evaluate(app,scorer,registry,params,threshold=.60,versions=None,include_graph=True):
    start=time.perf_counter(); claims,docs=normalize(app); selected,claims,conflicts=resolve(claims,registry); missing=missing_info(claims); policy=policy_check(selected,app['loan_amount']); vals={k:c['value'] for k,c in selected.items()}; raw,contrib,intercept=scorer.score(vals,app['loan_amount']); p=scorer.calibrate(raw,params)
    if policy['hard_fail'] and p>=.5: conflicts.append({'id':'k-policy','type':'POLICY_VS_MODEL','claim_ids':list(dict.fromkeys(i for r in policy['rules_failed'] for i in r['claim_ids'])),'severity':.8,'resolution':{'reason':'Hard policy overrides model recommendation.','kept_claim_id':None}})
    fmap={'debt_to_income':['income','monthly_debt'],'loan_amount_to_income':['income']}; weights={}; steps=[]
    for field,w in sorted(contrib.items(),key=lambda x:-abs(x[1])):
        names=fmap.get(field,[field]); ids=[selected[k]['id'] for k in names if k in selected]
        for k in names:
            if k in selected: weights[k]=weights.get(k,0)+abs(w)/len(names)
        steps.append({'kind':'MODEL','text':f'{field}: {w:+.3f} log-odds contribution'+(' (includes imputed input)' if len(ids)<len(names) else ''),'claim_ids':ids,'contribution':w})
    rel=sum(weights[k]*selected[k]['resolution_score'] for k in weights)/max(sum(weights.values()),1e-9); conf=compute_confidence(p,rel,conflicts,missing)
    verdict='DECLINE' if policy['hard_fail'] else 'REFER_TO_HUMAN' if policy['hard_unknown'] or conf['final']<threshold else 'APPROVE' if p>=.5 else 'DECLINE'
    for c in claims: c['contribution_weight']=weights.get(c['field'],0) if c['status']=='SELECTED' else 0
    steps += [{'kind':'CONFLICT','text':c['type']+': '+c['resolution']['reason'],'claim_ids':c['claim_ids']} for c in conflicts]+[{'kind':'POLICY','text':r['id']+' '+r['status']+': '+r['rationale'],'claim_ids':r['claim_ids']} for r in policy['rules']]+[{'kind':'DECISION','text':f'{verdict}: calibrated p={p:.3f}, evidence-adjusted confidence={conf["final"]:.3f}, referral threshold={threshold:.2f}','claim_ids':[]}]
    did=uid(); trace={'decision_id':did,'application_id':app.get('id','simulation'),'created_at':now(),'verdict':verdict,'p_raw':raw,'p_good':p,'confidence':conf['final'],'evidence_used':claims,'provenance':docs,'reasoning_path':[{'order':i+1,**x} for i,x in enumerate(steps)],'conflicts':conflicts,'missing':missing,'policy':policy,'uncertainty':conf,'model_version':scorer.version,'versions':versions or {},'registry_snapshot':registry,'calibrator_snapshot':params,'threshold':threshold,'feature_contributions':contrib,'intercept':intercept,'loan_amount':app['loan_amount']}
    if include_graph: trace['graph']=graph(app,docs,claims,selected,conflicts,missing,policy,did)
    trace['latency_ms']=(time.perf_counter()-start)*1000; return trace

def explain(t):
    return f"{t['verdict']} | Repayment probability {t['p_good']:.1%}; evidence-adjusted confidence {t['confidence']:.1%}. {len(t['conflicts'])} conflict(s), {len(t['missing'])} missing/degraded slot(s). " + t['reasoning_path'][-1]['text']
