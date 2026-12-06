"""Run a fresh, reproducible experiment; writes measured outputs, not targets."""
import json, statistics
from pathlib import Path
from app.repository import Store
from app.data import hero
from app.settings import ROOT

def main():
    s=Store(':memory:')
    with s.transaction():
        r=s.simulate(6,100,42)
    ts=s.traces(); lat=[t['latency_ms'] for t in ts]
    results={'validation_auc':s.scorer.validation_auc,**r,'integrity':s.verify(),'latency_ms':{'median':statistics.median(lat),'p95':sorted(lat)[int(.95*(len(lat)-1))]},'trace_completeness':sum(all(k in t for k in ['evidence_used','provenance','reasoning_path','uncertainty','conflicts','missing','policy','verdict','hash']) for t in ts)/len(ts)}
    (ROOT/'docs'/'evaluation.json').write_text(json.dumps(results,indent=2)); print(json.dumps({k:v for k,v in results.items() if k!='round_metrics'},indent=2)); print('Final holdout:',json.dumps(r['round_metrics'][-1]['trustchain'],indent=2)); s.db.close()
if __name__=='__main__': main()
