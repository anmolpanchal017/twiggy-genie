"""Run critical checks + 40 evals against a fresh local demo, then stop the server."""
import os,subprocess,sys,time
import httpx
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
env=dict(os.environ,TWIGGY_CHECKOUT_TEST="1",EVAL_RATE_PER_MINUTE="200",API_BASE_URL="http://127.0.0.1:8000")
env.pop("GENIE_KEY",None)
with httpx.Client(trust_env=False,timeout=1) as http:
    try:
        http.get(env["API_BASE_URL"]+"/health")
    except httpx.ConnectError:pass
    else:raise SystemExit("Stop the server on port 8000 before verification.")
with open("verify-server.log","w",encoding="utf8") as log:
    server=subprocess.Popen([sys.executable,"-m","scripts.demo"],env=env,stdout=log,stderr=subprocess.STDOUT)
    try:
        for i in range(120):
            if server.poll() is not None:raise RuntimeError("Demo startup failed; see verify-server.log")
            try:
                if httpx.get(env["API_BASE_URL"]+"/health",trust_env=False,timeout=1).status_code==200:break
            except httpx.HTTPError:pass
            time.sleep(.25)
        else:raise RuntimeError("Demo startup timed out")
        for args in (["-m","pytest","-q","--tb=short"],["-m","scripts.ui_check"],["-m","evals.run"]):
            subprocess.run([sys.executable,*args],env=env,check=True)
        subprocess.run([sys.executable,"-m","scripts.sql_checks"],env=env,check=True)
    finally:
        if os.name=="nt":
            server.terminate()
        else:
            server.terminate()
        server.wait(timeout=30)
