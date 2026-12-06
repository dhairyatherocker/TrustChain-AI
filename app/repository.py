import sqlite3, json, threading
from contextlib import contextmanager
from .settings import DB_PATH,SOURCES
from .audit import seal,verify_chain,GENESIS,canonical
from .engine import uid,now,evaluate,agrees
from .feedback import attribute,metrics
from .data import generate,hero
from .model import Scorer

class Store:
    def __init__(self,path=DB_PATH):
        self.path=path; self.lock=threading.RLock(); self.scorer=Scorer(); self.db=sqlite3.connect(path,check_same_thread=False); self.db.row_factory=sqlite3.Row
        self.db.executescript('''CREATE TABLE IF NOT EXISTS applications(id TEXT PRIMARY KEY, body TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS decisions(seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT UNIQUE, body TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS outcomes(id TEXT PRIMARY KEY, body TEXT NOT NULL, attribution TEXT);
        CREATE TABLE IF NOT EXISTS state(id INTEGER PRIMARY KEY CHECK(id=1),body TEXT NOT NULL);'''); self.db.commit()
        if not self.db.execute('SELECT 1 FROM state').fetchone(): self.write_state(self.initial()); self.db.commit()
    def initial(self): return {'sources':{k:[v['prior']*20,(1-v['prior'])*20] for k,v in SOURCES.items()},'params':[1.,0.],'threshold':.6,'version':0,'head':GENESIS,'count':0,'rounds':[],'history':[],'calibration_pairs':[],'events':[]}
    @contextmanager
    def transaction(self):
        with self.lock:
            try:
                yield
                self.db.commit()
            except Exception:
                self.db.rollback(); raise
    def state(self): return json.loads(self.db.execute('SELECT body FROM state WHERE id=1').fetchone()[0])
    def write_state(self,s): self.db.execute('INSERT OR REPLACE INTO state VALUES(1,?)',(canonical(s),))
    def registry(self,s): return {k:a/(a+b) for k,(a,b) in s['sources'].items()}
    def reset(self):
        with self.transaction():
            for t in ['applications','decisions','outcomes']: self.db.execute('DELETE FROM '+t)
            self.write_state(self.initial())
    def save_app(self,a):
        a={**a,'id':uid(),'submitted_at':now()}; self.db.execute('INSERT INTO applications VALUES(?,?)',(a['id'],canonical(a))); return a
    def get_app(self,id):
        row=self.db.execute('SELECT body FROM applications WHERE id=?',(id,)).fetchone()
        if not row: raise KeyError('Application not found')
        return json.loads(row[0])
    def append_evidence(self,id,e):
        a=self.get_app(id)
        if len(a['evidence'])>=40: raise ValueError('Evidence limit reached')
        a['evidence'].append(e); self.db.execute('UPDATE applications SET body=? WHERE id=?',(canonical(a),id)); return a
    def decide(self,id,s=None):
        s=s if s is not None else self.state(); a=self.get_app(id)
        t=evaluate(a,self.scorer,self.registry(s),s['params'],s['threshold'],{'registry':s['version'],'calibrator':s['version'],'model':self.scorer.version}); t=seal(t,s['head']); self.db.execute('INSERT INTO decisions(id,body) VALUES(?,?)',(t['decision_id'],canonical(t))); s['head']=t['hash']; s['count']+=1; self.write_state(s); return t
    def get_trace(self,id):
        row=self.db.execute('SELECT body FROM decisions WHERE id=?',(id,)).fetchone()
        if not row: raise KeyError('Decision not found')
        return json.loads(row[0])
    def traces(self,limit=None):
        sql='SELECT body FROM decisions ORDER BY seq'; args=()
        if limit is not None: sql='SELECT body FROM decisions ORDER BY seq DESC LIMIT ?'; args=(limit,)
        return [json.loads(r[0]) for r in self.db.execute(sql,args)]
    def verify(self):
        s=self.state(); return verify_chain(self.traces(),s['head'],s['count'])
    def record(self,o):
        t=self.get_trace(o['decision_id']); o={**o,'observed_at':now()}
        if self.db.execute('SELECT 1 FROM outcomes WHERE id=?',(o['decision_id'],)).fetchone(): raise ValueError('Outcome already recorded; duplicate learning is blocked')
        self.db.execute('INSERT INTO outcomes VALUES(?,?,NULL)',(o['decision_id'],canonical(o))); y=int(o['label']=='REPAID'); return {'outcome':o,'prediction':t['p_good'],'brier':None if o['label']=='OVERRIDE' else (t['p_good']-y)**2}
    def process(self,limit=1500,s=None):
        s=s if s is not None else self.state(); rows=self.db.execute('SELECT id,body FROM outcomes WHERE attribution IS NULL ORDER BY rowid LIMIT ?',(limit,)).fetchall(); before=self.registry(s); attributions=[]; counts={k:[0,0] for k in SOURCES}
        for row in rows:
            t=self.get_trace(row['id']); o=json.loads(row['body']); a=attribute(t,o,self.scorer); attributions.append(a); self.db.execute('UPDATE outcomes SET attribution=? WHERE id=?',(canonical(a),row['id']))
            if o['label']=='OVERRIDE': continue
            s['calibration_pairs'].append([t['p_raw'],int(o['label']=='REPAID')]); by={}
            for c in t['evidence_used']:
                if c['field'] in o['verified_fields']: by.setdefault(c['source_id'],[]).append(agrees(c['value'],o['verified_fields'][c['field']]))
            # One observation per source per application; evidence accuracy is not inferred from default.
            for src,checks in by.items(): counts[src][0 if all(checks) else 1]+=1
        if rows:
            for k,(a,b) in counts.items():
                if a+b: s['sources'][k]=[s['sources'][k][0]*.98+a,s['sources'][k][1]*.98+b]
            s['calibration_pairs']=s['calibration_pairs'][-300:]; s['params']=self.scorer.refit(s['calibration_pairs'],s['params']); s['version']+=1
            # Tune referral only on recent actual model errors, not policy overrides.
            pairs=self.observed_pairs(); m=metrics(pairs[-300:]); h=m['high_confidence_error_rate']
            if m['high_confidence_n']>=10 and h is not None and h>.05: s['threshold']=min(.85,s['threshold']+.02)
            elif h is not None and h<.02 and m['coverage'] is not None and m['coverage']<.5: s['threshold']=max(.55,s['threshold']-.01)
            after=self.registry(s); event={'version':s['version'],'processed':len(rows),'before':before,'after':after,'verified_counts':counts,'calibrator':s['params'],'threshold':s['threshold'],'at':now()}; s['events'].append(event); s['history'].append({'version':s['version'],**after}); self.write_state(s)
        return {'attributions':attributions,'updates':s['events'][-1:] if rows else []}
    def observed_pairs(self):
        out=[]
        for row in self.db.execute('SELECT d.body AS trace,o.body AS outcome FROM outcomes o JOIN decisions d ON d.id=o.id ORDER BY o.rowid'):
            t=json.loads(row['trace']); o=json.loads(row['outcome'])
            if o['label']!='OVERRIDE': out.append((t['p_good'],int(o['label']=='REPAID'),t['verdict'],t['confidence']))
        return out
    def outcome(self,id):
        row=self.db.execute('SELECT body,attribution FROM outcomes WHERE id=?',(id,)).fetchone()
        return {'outcome':json.loads(row[0]),'attribution':json.loads(row[1]) if row[1] else None} if row else None
    def holdout(self,s,seed):
        tc=[]; baseline=[]; fault_n=hit=pred=0; missing_n=missing_hit=0
        for item in generate(200,seed):
            a=item['application']; y=int(item['label']=='REPAID'); t=evaluate(a,self.scorer,self.registry(s),s['params'],s['threshold'],include_graph=False); tc.append((t['p_good'],y,t['verdict'],t['confidence']))
            naive={k:v for doc in a['evidence'] for k,v in doc['payload'].items()}; p=self.scorer.score(naive,a['loan_amount'])[0]; baseline.append((p,y,'APPROVE' if p>=.5 else 'DECLINE',max(p,1-p)))
            fault=item['case'] in ('conflict','broker'); detected=any(c['type']=='VALUE_MISMATCH' for c in t['conflicts']); fault_n+=fault; hit+=fault and detected; pred+=detected
            miss=item['case'] in ('missing','conflict','broker','broker_good'); missing_n+=miss; missing_hit+=miss and any(x['slot']=='employment_verification' for x in t['missing'])
        return {'trustchain':metrics(tc),'baseline':metrics(baseline),'injected_income_conflict_recall':hit/fault_n if fault_n else None,'injected_income_conflict_precision':hit/pred if pred else None,'missing_employment_recall':missing_hit/missing_n if missing_n else None}
    def simulate(self,rounds,batch_size,seed):
        s=self.state(); holdout_seed=seed+1000000; initial={'round':0,'source_trust':self.registry(s),**self.holdout(s,holdout_seed)}; result=[initial]; summary=[]
        for r in range(1,rounds+1):
            for item in generate(batch_size,seed+r*7919):
                a=self.save_app(item['application']); t=self.decide(a['id'],s); self.record({'decision_id':t['decision_id'],'label':item['label'],'verified_fields':item['truth']})
            update=self.process(s=s); row={'round':r,'source_trust':self.registry(s),**self.holdout(s,holdout_seed)}; result.append(row); summary.append({'round':r,'processed':len(update['attributions'])})
        s['rounds']=result; self.write_state(s); return {'round_metrics':result,'processed':summary,'holdout_size':200,'holdout_seed':holdout_seed}
    def tamper_demo(self):
        rows=self.traces(); original=self.verify()
        if not rows: raise ValueError('Create a decision first')
        altered=json.loads(canonical(rows)); altered[0]['verdict']='APPROVE' if altered[0]['verdict']!='APPROVE' else 'DECLINE'; s=self.state(); return {'original':original,'tampered_copy':verify_chain(altered,s['head'],s['count']),'live_database_unchanged':self.verify()['valid']}
