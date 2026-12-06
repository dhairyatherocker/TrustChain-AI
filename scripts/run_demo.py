import json
from app.repository import Store
from app.data import hero
from app.settings import ROOT

def main():
    s=Store(':memory:')
    with s.transaction():
        for case in ['clean','conflict','policy','stale','broker']:
            item=hero(case); a=s.save_app(item['application']); t=s.decide(a['id']); print(case, t['verdict'], f"P(repaid)={t['p_good']:.3f} confidence={t['confidence']:.3f}")
            if case=='conflict': (ROOT/'docs'/'sample_trace.json').write_text(json.dumps(t,indent=2))
            if case=='broker':
                s.record({'decision_id':t['decision_id'],'label':item['label'],'verified_fields':item['truth']}); result=s.process(); print('Attribution:',result['attributions'][0]['error_type'])
        print('Audit:',s.verify()); print('Tamper demo:',s.tamper_demo())
if __name__=='__main__': main()
