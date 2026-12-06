import json, hashlib
GENESIS = '0'*64
def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',',':'), ensure_ascii=False, allow_nan=False)
def digest(obj):
    return hashlib.sha256(canonical(obj).encode()).hexdigest()
def seal(trace, previous=GENESIS):
    body = {k:v for k,v in trace.items() if k!='hash'}
    body['prev_hash'] = previous
    return {**body,'hash':digest(body)}
def verify_chain(rows, expected_head=None, expected_count=None):
    prev=GENESIS
    for i,r in enumerate(rows):
        if r.get('prev_hash') != prev or digest({k:v for k,v in r.items() if k!='hash'}) != r.get('hash'):
            return {'valid':False,'broken_at':i,'decision_id':r.get('decision_id'),'reason':'Hash or predecessor mismatch'}
        prev=r['hash']
    if (expected_head is not None and prev!=expected_head) or (expected_count is not None and len(rows)!=expected_count):
        return {'valid':False,'broken_at':len(rows),'reason':'Stored head/count mismatch'}
    return {'valid':True,'length':len(rows),'head':prev}
