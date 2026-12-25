from dotenv import load_dotenv
load_dotenv()
from backend.app.tools import Protected, lifespan
from starlette.routing import Route

from fastapi import FastAPI
from backend.app.api.routes.tracking import router as tracking_router

from backend.app.api.routes.auth import router as auth_router
from backend.app.api.routes.profile import router as profile_router
from backend.app.api.routes.evaluation import router as evaluation_router
from backend.app.api.routes.restaurants import router as restaurant_router
from backend.app.api.routes.cart import router as cart_router
from backend.app.api.routes.orders import router as order_router
from backend.app.api.routes.checkout import router as checkout_router


app = FastAPI(
    lifespan=lifespan,
    title="Twiggy Genie API",
    description="AI-powered food ordering platform over MCP",
    version="0.1.0",
    swagger_ui_parameters={
        "persistAuthorization": False
    },
)


from backend.app.api.routes.web import router as web_router
from backend.app.api.routes.groups import router as groups_router
app.include_router(groups_router)
app.include_router(web_router)
app.include_router(auth_router)
app.include_router(profile_router)
app.include_router(evaluation_router)
app.include_router(restaurant_router)
app.include_router(cart_router)
app.include_router(order_router)
app.include_router(checkout_router)
app.include_router(tracking_router)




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


app.router.routes.append(Route("/mcp",Protected()))
