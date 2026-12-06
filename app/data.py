import numpy as np
from .schemas import Application
from math import exp

def latent(n, seed):
    r=np.random.default_rng(seed)
    for _ in range(n):
        score=int(r.integers(500,821)); income=float(round(r.uniform(1800,9500)))
        debt=float(round(income*r.uniform(.05,.65))); tenure=int(r.integers(0,145)); overdrafts=int(r.poisson(1.2)); loan=float(round(income*r.uniform(.6,12)))
        truth=dict(credit_score=score,income=income,monthly_debt=debt,tenure_months=tenure,overdrafts=overdrafts,kyc_id_valid=True,employment_status='employed' if tenure else 'unemployed')
        # Synthetic repayment process, not a real underwriting model.
        z=1.1+(score-660)/47+1.1*(income/5000-1)-5.3*(debt/income-.25)+.013*(tenure-45)-.70*overdrafts-.065*(loan/income-4)
        p=1/(1+exp(-z)); y=int(r.random()<p)
        yield truth,loan,y,r

def bundle(truth,loan,case='clean',rng=None):
    t=truth; rng=rng if rng is not None else np.random.default_rng(1)
    docs=[]
    def add(s,p,age=2): docs.append(dict(source_id=s,payload=p,age_days=age))
    add('credit_bureau',{'credit_score':t['credit_score']},150 if case=='stale' else 2)
    add('kyc',{'kyc_id_valid':False if case=='policy' else t['kyc_id_valid']})
    if case not in ('broker','broker_good'):
        add('bank_statements',{'income':t['income'],'monthly_debt':t['monthly_debt'],'overdrafts':t['overdrafts']})
    else:
        add('bank_statements',{'monthly_debt':t['monthly_debt'],'overdrafts':t['overdrafts']})
    add('self_declared',{'income':t['income']*(1.9 if case=='conflict' else 1),'employment_status':t['employment_status']})
    if case not in ('conflict','missing','broker','broker_good'):
        add('employer',{'income':t['income'],'tenure_months':t['tenure_months']})
    if case in ('broker','broker_good'):
        add('broker_docs',{'income':t['income']*(2.8 if case=='broker' else 1),'tenure_months':max(85,t['tenure_months']) if case=='broker' else t['tenure_months']})
    return Application(applicant='Synthetic applicant',loan_amount=loan,evidence=docs).model_dump()

def generate(n,seed):
    for i,(truth,loan,y,rng) in enumerate(latent(n,seed)):
        case=str(rng.choice(['clean','conflict','missing','stale','broker','broker_good','policy'],p=[.32,.15,.10,.08,.195,.105,.05]))
        app=bundle(truth,loan,case,rng)
        verified=dict(truth)
        if case=='policy': verified['kyc_id_valid']=False
        yield {'application':app,'truth':verified,'label':'REPAID' if y else 'DEFAULTED','case':case}

def hero(case):
    t=dict(credit_score=795,income=7200,monthly_debt=850,tenure_months=100,overdrafts=0,kyc_id_valid=True,employment_status='employed')
    if case=='broker': t.update(credit_score=640,income=2400,monthly_debt=900,tenure_months=12,overdrafts=2)
    return {'application':bundle(t,8000,case),'truth':{**t,'kyc_id_valid':case!='policy'},'label':'DEFAULTED' if case=='broker' else 'REPAID','case':case}
