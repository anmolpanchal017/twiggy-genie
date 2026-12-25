"""Run a loopback-only disposable database with no hosted credentials."""
import os
import uvicorn

if __name__ == "__main__":
    os.environ.update(TWIGGY_LOCAL_DEMO="1",EVAL_ENABLED="true",
        SUPABASE_URL="http://localhost",SUPABASE_ANON_KEY="demo",SUPABASE_SERVICE_ROLE_KEY="demo")
    uvicorn.run("backend.app.main:app",host="127.0.0.1",port=8000)
