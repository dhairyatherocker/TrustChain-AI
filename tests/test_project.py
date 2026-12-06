import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.repository import Store
from app.data import hero,generate
from app.audit import seal,verify_chain
from app.engine import compute_confidence

@pytest.fixture
def client():
    with TestClient(create_app(':memory:')) as c: yield c

def demo(client,case):
    r=client.post('/api/demo/'+case,json={}); assert r.status_code==200,r.text; return r.json()

def test_clean_full_trace(client):
    d=demo(client,'clean')['trace']; assert d['verdict']=='APPROVE'; assert d['confidence']>.8
    assert {'evidence_used','provenance','reasoning_path','uncertainty','conflicts','missing','policy','verdict','hash'} <= d.keys()
    assert client.get('/api/decisions/'+d['decision_id']+'/trace').json()==d
    assert client.get('/api/audit/verify').json()['valid']
    assert client.get('/api/decisions/'+d['decision_id']+'/graph').json()['edges']

def test_conflict_and_missing(client):
    t=demo(client,'conflict')['trace']; assert t['verdict']=='REFER_TO_HUMAN'; assert any(x['type']=='VALUE_MISMATCH' for x in t['conflicts']); assert any(x['slot']=='employment_verification' for x in t['missing']); assert t['uncertainty']['missing_penalty']>0
    assert next(c for c in t['evidence_used'] if c['field']=='income' and c['status']=='SELECTED')['source_id']=='bank_statements'

def test_policy_override(client):
    t=demo(client,'policy')['trace']; assert t['p_good']>.5 and t['verdict']=='DECLINE'; assert any(c['type']=='POLICY_VS_MODEL' for c in t['conflicts'])

def test_stale_and_empty(client):
    t=demo(client,'stale')['trace']; assert t['policy']['hard_unknown'] and t['verdict']=='REFER_TO_HUMAN'
    r=client.post('/api/applications',json={'loan_amount':100}); t=client.post('/api/decisions/'+r.json()['application_id']).json(); assert t['verdict']=='REFER_TO_HUMAN'

def test_confidence_formula():
    c=compute_confidence(.9,.8,[{'type':'VALUE_MISMATCH','severity':.8}],[{'weight':.1}]); assert c['final']==pytest.approx(.9*.8*.8*.9)

def test_hash_tampering_and_truncation(client):
    d=demo(client,'clean'); demo(client,'conflict'); r=client.post('/api/audit/tamper-demo').json(); assert r['original']['valid'] and not r['tampered_copy']['valid'] and r['live_database_unchanged']; store=client.app.state.store
    with store.transaction(): store.db.execute('DELETE FROM decisions WHERE id=?',(d['trace']['decision_id'],))
    assert not client.get('/api/audit/verify').json()['valid']

def test_actual_db_edit(client):
    d=demo(client,'clean')['trace']; store=client.app.state.store
    import json
    with store.transaction():
        d['verdict']='DECLINE'; store.db.execute('UPDATE decisions SET body=? WHERE id=?',(json.dumps(d),d['decision_id']))
    assert client.get('/api/audit/verify').json()['broken_at']==0

def test_feedback_and_idempotence(client):
    d=demo(client,'broker'); t=d['trace']; before=next(x['reliability'] for x in client.get('/api/sources').json() if x['source_id']=='broker_docs'); assert client.post('/api/outcomes',json=d['synthetic_outcome']).status_code==200
    assert client.post('/api/outcomes',json=d['synthetic_outcome']).status_code==400
    r=client.post('/api/feedback/process').json(); assert r['attributions'][0]['error_type']=='SOURCE_ERROR'; assert r['attributions'][0]['evidence_delta']; assert r['updates'][0]['after']['broker_docs']<before
    assert client.post('/api/feedback/process').json()['attributions']==[]
    assert client.get('/api/decisions/'+t['decision_id']+'/trace').json()==t
    assert any(n['kind']=='outcome' for n in client.get('/api/decisions/'+t['decision_id']+'/graph').json()['nodes'])

def test_outcome_without_verification_does_not_change_trust(client):
    t=demo(client,'broker')['trace']; before=client.get('/api/sources').json(); client.post('/api/outcomes',json={'decision_id':t['decision_id'],'label':'DEFAULTED'}); client.post('/api/feedback/process'); after=client.get('/api/sources').json(); assert [x['reliability'] for x in before]==[x['reliability'] for x in after]

def test_validation(client):
    assert client.post('/api/applications',json={'loan_amount':-1}).status_code==422
    assert client.post('/api/applications',json={'loan_amount':100,'evidence':[{'source_id':'bogus','payload':{'income':1}}]}).status_code==422
    assert client.get('/api/decisions/missing').status_code==404

def test_learning(client):
    r=client.post('/api/simulate/run',json={'rounds':2,'batch_size':30,'seed':42}); assert r.status_code==200,r.text; rows=r.json()['round_metrics']; assert len(rows)==3 and rows[0]['trustchain']['n']==rows[-1]['trustchain']['n']==200; assert rows[-1]['source_trust']['broker_docs']<rows[0]['source_trust']['broker_docs']; assert client.get('/api/audit/verify').json()['length']==60

def test_persistence(tmp_path):
    p=str(tmp_path/'test.db'); s=Store(p)
    with s.transaction(): a=s.save_app(hero('clean')['application']); t=s.decide(a['id'])
    s.db.close(); s2=Store(p); assert s2.get_trace(t['decision_id'])==t and s2.verify()['valid']; s2.db.close()

def test_logical_conflict(client):
    a=hero('clean')['application']; next(e for e in a['evidence'] if e['source_id']=='employer')['payload']['tenure_months']=0
    id=client.post('/api/applications',json=a).json()['application_id']; t=client.post('/api/decisions/'+id).json(); assert any(c['type']=='LOGICAL' for c in t['conflicts'])
