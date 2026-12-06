from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from .settings import ROOT,DB_PATH
from .schemas import Application,Evidence,Outcome,Simulation
from .repository import Store
from .data import hero
from .engine import explain
from .feedback import metrics

def create_app(path=DB_PATH):
    app=FastAPI(title='TrustChain AI',version='1.0',description='Synthetic decision-audit research prototype; not for real credit decisions.'); store=Store(path); app.state.store=store
    @app.exception_handler(KeyError)
    async def not_found(request,exc):
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=404,content={'detail':str(exc)})
    @app.exception_handler(ValueError)
    async def bad_request(request,exc):
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=400,content={'detail':str(exc)})
    @app.get('/api/health')
    def health():
        with store.lock: return {'status':'ok','model_version':store.scorer.version,'registry_version':store.state()['version'],'validation_auc':store.scorer.validation_auc}
    @app.post('/api/applications')
    def application(a:Application):
        with store.transaction(): return {'application_id':store.save_app(a.model_dump())['id']}
    @app.post('/api/applications/{id}/evidence')
    def evidence(id:str,e:Evidence):
        with store.transaction(): return store.append_evidence(id,e.model_dump())
    @app.post('/api/decisions/{app_id}')
    def decide(app_id:str):
        with store.transaction(): return store.decide(app_id)
    @app.get('/api/decisions/{id}')
    def summary(id:str):
        with store.lock:
            t=store.get_trace(id); return {k:t[k] for k in ['decision_id','verdict','confidence','p_good','created_at','hash']}
    @app.get('/api/decisions/{id}/trace')
    def trace(id:str):
        with store.lock: return store.get_trace(id)
    @app.get('/api/decisions/{id}/graph')
    def graph(id:str):
        with store.lock:
            g=store.get_trace(id)['graph']; o=store.outcome(id)
            if o: g['nodes'].append({'id':'outcome','label':o['outcome']['label'],'kind':'outcome'}); g['edges'].append({'source':id,'target':'outcome','kind':'RESULTED_IN'})
            return g
    @app.get('/api/decisions/{id}/explain')
    def explanation(id:str):
        with store.lock: return {'text':explain(store.get_trace(id))}
    @app.post('/api/outcomes')
    def record(o:Outcome):
        with store.transaction(): return store.record(o.model_dump())
    @app.get('/api/outcomes/{id}')
    def outcome(id:str):
        with store.lock: return store.outcome(id)
    @app.post('/api/feedback/process')
    def process(limit:int=Query(1500,ge=1,le=1500)):
        with store.transaction(): return store.process(limit)
    @app.get('/api/sources')
    def sources():
        with store.lock:
            s=store.state(); return [{'source_id':k,'reliability':v,'history':[{'version':0,'reliability':s['events'][0]['before'][k] if s['events'] else v}]+[{'version':r['version'],'reliability':r[k]} for r in s['history']]} for k,v in store.registry(s).items()]
    @app.get('/api/metrics/calibration')
    def calibration():
        with store.lock: return metrics(store.observed_pairs())
    @app.get('/api/metrics/learning')
    def learning():
        with store.lock: return {'rounds':store.state()['rounds']}
    @app.get('/api/audit/log')
    def audit(limit:int=Query(30,ge=1,le=500)):
        with store.lock: return [{k:t[k] for k in ['decision_id','created_at','hash','prev_hash','verdict','confidence']} for t in store.traces(limit)]
    @app.get('/api/audit/verify')
    def verify():
        with store.lock: return store.verify()
    @app.post('/api/audit/tamper-demo')
    def tamper():
        with store.lock: return store.tamper_demo()
    @app.post('/api/simulate/run')
    def simulate(s:Simulation):
        with store.transaction(): return store.simulate(s.rounds,s.batch_size,s.seed)
    @app.post('/api/demo/{case}')
    def demo(case:str):
        if case not in ('clean','conflict','missing','stale','policy','broker'): raise HTTPException(404,'Unknown demo case')
        with store.transaction():
            item=hero(case); a=store.save_app(item['application']); t=store.decide(a['id']); return {'trace':t,'synthetic_outcome':{'decision_id':t['decision_id'],'label':item['label'],'verified_fields':item['truth']}}
    @app.post('/api/admin/reset')
    def reset(): store.reset(); return {'ok':True}
    @app.get('/')
    def home(): return FileResponse(ROOT/'static/index.html')
    app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static'); return app
app=create_app()
