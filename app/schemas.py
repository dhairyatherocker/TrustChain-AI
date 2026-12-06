from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, field_validator
import math
Source = Literal['credit_bureau','bank_statements','self_declared','employer','broker_docs','kyc']
FIELDS = {'credit_score':(300,850), 'income':(1,1000000), 'monthly_debt':(0,1000000), 'tenure_months':(0,600), 'overdrafts':(0,100), 'kyc_id_valid':None, 'employment_status':None}
class Evidence(BaseModel):
    model_config = ConfigDict(extra='forbid')
    source_id: Source
    payload: dict[str, float | bool | str]
    age_days: int = Field(default=0, ge=0, le=3650)
    extraction_confidence: float = Field(default=1, ge=0, le=1)
    @field_validator('payload')
    @classmethod
    def validate_fields(cls, v):
        if not v: raise ValueError('At least one field required')
        for k,x in v.items():
            if k not in FIELDS: raise ValueError(f'Unknown field: {k}')
            if k == 'kyc_id_valid':
                if not isinstance(x,bool): raise ValueError('kyc_id_valid must be boolean')
            elif k == 'employment_status':
                if x not in ('employed','unemployed'): raise ValueError('Invalid employment status')
            elif isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) or not FIELDS[k][0] <= x <= FIELDS[k][1]:
                raise ValueError(f'Invalid numeric field: {k}')
        return v
class Application(BaseModel):
    model_config = ConfigDict(extra='forbid')
    applicant: str = Field(default='Synthetic applicant', min_length=1,max_length=100)
    loan_amount: float = Field(gt=0, le=10000000)
    term_months: int = Field(default=24, ge=1, le=120)
    purpose: str = Field(default='Demo', max_length=100)
    evidence: list[Evidence] = Field(default_factory=list,max_length=40)
class Outcome(BaseModel):
    decision_id: str
    label: Literal['REPAID','DEFAULTED','OVERRIDE']
    verified_fields: dict[str,float | bool | str] = Field(default_factory=dict)
    @field_validator('verified_fields')
    @classmethod
    def validate_truth(cls,v):
        return Evidence.validate_fields(v) if v else v
class Simulation(BaseModel):
    rounds: int = Field(default=6,ge=1,le=10)
    batch_size: int = Field(default=100,ge=10,le=150)
    seed: int = Field(default=42,ge=0,le=1000000)
