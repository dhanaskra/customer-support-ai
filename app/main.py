
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api.router import api_router
from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.web.routes import web_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    logger = get_logger(__name__)

    logger.info("application_starting", app_name=settings.APP_NAME)

    yield

    logger.info("application_shutdown")


app = FastAPI(
    title=settings.APP_NAME,
    description="AI-powered Customer Support Ticket Triage Agent",
    version="0.1.0",
    debug=settings.DEBUG,
    lifespan=lifespan,
)

app.mount(
    "/static",
    StaticFiles(directory="app/static"),
    name="static",
)

app.include_router(
    api_router,
    prefix=settings.API_V1_PREFIX,
)

app.include_router(web_router)


@app.get("/", tags=["Web"])
async def root():
    return RedirectResponse(url="/login")


@app.get("/health", tags=["Health"])
async def health_check():
    return {"status": "healthy"}
