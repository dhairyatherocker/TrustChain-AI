from collections import Counter
from .engine import resolve,agrees,policy_check
from .model import DEFAULTS

def attribute(t,outcome,scorer):
    y=int(outcome['label']=='REPAID'); truth=outcome.get('verified_fields',{}); selected,_,_=resolve(t['evidence_used'],t['registry_snapshot']); vals={k:c['value'] for k,c in selected.items()}; p=t['p_good']; deltas={}; flips={}
    def predict(v): return scorer.calibrate(scorer.score(v,t['loan_amount'])[0],t['calibrator_snapshot'])
    for c in selected.values():
        remaining=[x for x in t['evidence_used'] if x['id']!=c['id']]; alt,_,_=resolve(remaining,t['registry_snapshot']); deltas[c['id']]=p-predict({k:x['value'] for k,x in alt.items()})
        for a in remaining:
            if a['field']==c['field'] and not agrees(a['value'],c['value']): flips[a['id']]=predict({**vals,c['field']:a['value']})
    direction=1 if y==0 else -1; ranked=sorted(deltas,key=lambda k:direction*deltas[k],reverse=True); wrong=int(p>=.5)!=y; error=wrong or (t['verdict']=='DECLINE' and y==1 and t['policy']['hard_fail'])
    bad=[c for c in selected.values() if c['field'] in truth and not agrees(c['value'],truth[c['field']])]; bad_ids=[c['id'] for c in bad]; verified_counterfactual=predict({**vals,**truth}) if truth else None
    missing_corrects=any(k not in vals for k in truth if k in DEFAULTS) and verified_counterfactual is not None and int(verified_counterfactual>=.5)==y
    if outcome['label']=='OVERRIDE': kind='HUMAN_OVERRIDE'; action='Review manually; no repayment label inferred.'
    elif not error: kind='IRREDUCIBLE' if t['verdict']=='REFER_TO_HUMAN' else 'NO_ERROR'; action='No error-specific update.'
    elif t['policy']['hard_fail'] and y==1: kind='POLICY_ERROR'; action='Flag policy for human review; never change a hard rule automatically.'
    elif bad and any(direction*deltas.get(i,0)>.015 for i in bad_ids): kind='SOURCE_ERROR'; action='Update source trust using separately verified claim values.'
    elif any(int(v>=.5)==y for v in flips.values()): kind='CONFLICT_RESOLUTION_ERROR'; action='Review source weighting and alternative resolution.'
    elif t['missing'] and missing_corrects: kind='MISSING_INFO_ERROR'; action='Review missing-slot weight and collect the missing evidence.'
    elif max(p,1-p)>=.8: kind='CALIBRATION_ERROR'; action='Refit probability calibration on observed labels.'
    elif t['verdict']=='REFER_TO_HUMAN' and abs(p-.5)<.15: kind='IRREDUCIBLE'; action='Preserve honest uncertainty.'
    else: kind='MODEL_ERROR'; action='Flag for model retraining and investigation.'
    return {'decision_id':t['decision_id'],'error_type':kind,'culprit_ids':bad_ids if kind=='SOURCE_ERROR' else ranked[:2] if error else [],'evidence_delta':deltas,'alternative_probabilities':flips,'verified_counterfactual':verified_counterfactual,'explanation':f'{kind}: predicted {p:.3f}; observed {outcome["label"]}. Ablation measures association, not proof of causation.','suggested_update':action,'brier':None if outcome['label']=='OVERRIDE' else (p-y)**2}

def metrics(pairs):
    # pairs: (probability, binary outcome, verdict, confidence)
    if not pairs: return {'n':0,'accuracy':None,'coverage':None,'brier':None,'ece':None,'high_confidence_error_rate':None,'high_confidence_n':0,'bins':[]}
    n=len(pairs); auto=[(v,y) for p,y,v,c in pairs if v!='REFER_TO_HUMAN']; high=[(p,y) for p,y,v,c in pairs if c>=.8]; bins=[]
    for i in range(10):
        b=[(p,y) for p,y,v,c in pairs if min(9,int(p*10))==i]
        if b: bins.append({'bin':i,'count':len(b),'mean_probability':sum(p for p,y in b)/len(b),'observed_rate':sum(y for p,y in b)/len(b)})
    return {'n':n,'accuracy':sum((v=='APPROVE')==bool(y) for v,y in auto)/len(auto) if auto else None,'coverage':len(auto)/n,'brier':sum((p-y)**2 for p,y,v,c in pairs)/n,'ece':sum(b['count']/n*abs(b['mean_probability']-b['observed_rate']) for b in bins),'high_confidence_error_rate':sum((p>=.5)!=bool(y) for p,y in high)/len(high) if high else None,'high_confidence_n':len(high),'bins':bins}
