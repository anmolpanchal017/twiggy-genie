import os,time
from collections import OrderedDict,deque
from threading import Lock
from fastapi import HTTPException,Request
lock=Lock()
buckets=OrderedDict()

def eval_limit(request:Request):
    maximum=int(os.getenv("EVAL_RATE_PER_MINUTE","60"))
    key=request.client.host if request.client else "unknown"
    now=time.monotonic()
    with lock:
        hits=buckets.setdefault(key,deque())
        buckets.move_to_end(key)
        while hits and hits[0]<=now-60:hits.popleft()
        if len(hits)>=maximum:raise HTTPException(429,"Evaluation token quota reached.")
        hits.append(now)
        if len(buckets)>4096:buckets.popitem(last=False)
