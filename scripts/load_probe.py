"""Bounded, opt-in read-only test for a local or disposable Synaptix stack."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import math
import statistics
import time
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request

ENDPOINTS = (
    ("articles", "/articles?limit=12", None, "articles"),
    ("news_health", "/health/news", None, "worker_status"),
    ("live", "/health/live", None, "status"),
    ("search", "/articles/search", {"query":"synthetic fixture","limit":5}, "articles"),
)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def local_base(base):
    parsed = urlsplit(base)
    if (parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or
            parsed.username is not None or parsed.password is not None or
            parsed.path not in {"", "/", "/api", "/api/"} or parsed.query or parsed.fragment or
            parsed.port not in {3000, 8000}):
        raise ValueError("Only the loopback API or local gateway on port 8000/3000 is allowed.")
    return base.rstrip("/")


def request_one(base, endpoint):
    name, path, body, expected = endpoint
    start = time.perf_counter()
    try:
        data = json.dumps(body).encode() if body is not None else None
        req = Request(base + path, data=data, headers={"Content-Type":"application/json"} if data else {})
        with build_opener(ProxyHandler({}), NoRedirect()).open(req, timeout=5) as response:
            raw = response.read(2*1024*1024+1)
            if response.status != 200 or len(raw)>2*1024*1024:
                raise ValueError("Unexpected response")
            value = json.loads(raw)
            if not isinstance(value,dict) or expected not in value:
                raise ValueError("Unexpected schema")
        successful = True
    except Exception:
        successful = False
    return name, successful, (time.perf_counter()-start)*1000


def summarize(rows, elapsed):
    result = {"requests":len(rows),"errors":sum(not ok for _,ok,_ in rows),
              "elapsed_seconds":round(elapsed,3),"requests_per_second":round(len(rows)/max(elapsed,0.001),2),"endpoints":{}}
    for name in sorted({name for name,_,_ in rows}):
        timings=sorted(ms for route,ok,ms in rows if route==name and ok)
        failures=sum(not ok for route,ok,_ in rows if route==name)
        result["endpoints"][name]={"successful":len(timings),"errors":failures,
            "p50_ms":round(statistics.median(timings),2) if timings else None,
            "p95_ms":round(timings[math.ceil(0.95*len(timings))-1],2) if timings else None}
    return result


def run(base, requests=60, workers=4, *, apply=False, sender=request_one):
    base=local_base(base)
    if type(requests) is not int or not 4<=requests<=400 or type(workers) is not int or not 1<=workers<=8:
        raise ValueError("Use 4–400 requests and 1–8 workers.")
    if not apply:
        return {"mode":"dry-run","requests":requests,"workers":workers,"paid_api_calls":0}
    started=time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows=list(pool.map(lambda i:sender(base,ENDPOINTS[i%len(ENDPOINTS)]),range(requests)))
    return {"mode":"live-local",**summarize(rows,time.perf_counter()-started),"paid_api_calls":0}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base",default="http://127.0.0.1:8000")
    parser.add_argument("--requests",type=int,default=60)
    parser.add_argument("--workers",type=int,default=4)
    parser.add_argument("--apply",action="store_true",help="Run actual local read-only requests")
    args=parser.parse_args()
    try:
        result=run(args.base,args.requests,args.workers,apply=args.apply)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result,indent=2))
    return int(bool(result.get("errors",0)))


if __name__=="__main__":
    raise SystemExit(main())
