
from fastapi import FastAPI

from backend.app.api.routes.auth import router as auth_router


app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered food ordering platform over MCP",
    version="0.1.0",
)


app.include_router(auth_router)


@app.get("/", tags=["System"])
def root():
    return {
        "message": "Welcome to Twiggy Genie API",
        "version": "0.1.0",
    }


@app.get("/health", tags=["System"])
def health():
    return {
        "status": "healthy",
        "service": "twiggy-genie-api",
    }
