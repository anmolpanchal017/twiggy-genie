
from fastapi import FastAPI

from backend.app.api.routes.auth import router as auth_router
from backend.app.api.routes.profile import router as profile_router
from backend.app.api.routes.evaluation import router as evaluation_router


app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered food ordering platform over MCP",
    version="0.1.0",
)


app.include_router(auth_router)
app.include_router(profile_router)
app.include_router(evaluation_router)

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


