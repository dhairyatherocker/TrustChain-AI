import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score
from .data import latent
from math import exp, log
FEATURES=['credit_score','income','debt_to_income','tenure_months','overdrafts','loan_amount_to_income']
DEFAULTS={'credit_score':650,'income':4000,'monthly_debt':1400,'tenure_months':40,'overdrafts':1}
def features(values,loan):
    v={**DEFAULTS,**values}; inc=max(1,v['income'])
    return [v['credit_score'],inc,v['monthly_debt']/inc,v['tenure_months'],v['overdrafts'],loan/inc]
def sigmoid(z): return 1/(1+exp(-max(-700,min(700,float(z)))))
def logit(p):
    p=min(1-1e-8,max(1e-8,p)); return log(p/(1-p))
class Scorer:
    def __init__(self):
        rows=list(latent(2000,1234)); X=np.array([features(t,l) for t,l,y,r in rows]); y=np.array([y for t,l,y,r in rows]); self.scaler=StandardScaler().fit(X[:1500]); self.model=LogisticRegression(max_iter=500).fit(self.scaler.transform(X[:1500]),y[:1500]); self.validation_auc=float(roc_auc_score(y[1500:],self.model.predict_proba(self.scaler.transform(X[1500:]))[:,1])); self.version='logreg-synthetic-v1'
    def score(self,values,loan):
        scaled=self.scaler.transform([features(values,loan)])[0]; c=self.model.coef_[0]*scaled; intercept=float(self.model.intercept_[0]); return sigmoid(intercept+sum(c)),dict(zip(FEATURES,map(float,c))),intercept
    @staticmethod
    def calibrate(p,params): return sigmoid(params[0]*logit(p)+params[1])
    @staticmethod
    def refit(pairs,old):
        if len(pairs)<30 or len({y for p,y in pairs})<2: return old
        model=LogisticRegression(C=1,max_iter=300).fit([[logit(p)] for p,y in pairs],[y for p,y in pairs]); return [float(model.coef_[0,0]),float(model.intercept_[0])]
