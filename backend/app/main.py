from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api import analysis, audit, auth, backtest, data, health, models_api, paper, risk
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.security import SlidingWindowRateLimiter
from app.database.session import Base, engine

settings = get_settings()
rate_limiter = SlidingWindowRateLimiter(
    max_requests=settings.RATE_LIMIT_PER_MINUTE,
    window_seconds=60,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Ensure database schema tables exist on startup (paired with Alembic migrations in prod)
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="AUREQIS API",
    description=(
        "Explainable Machine Learning for Equity and Options Market Research — "
        "Academic EDI Prototype (VIT Pune & Chatake Innoworks Pvt. Ltd., CodeSmith Division)."
    ),
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    rate_limiter.check(request)
    return await call_next(request)


register_exception_handlers(app)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(data.router)
app.include_router(models_api.router)
app.include_router(analysis.router)
app.include_router(risk.router)
app.include_router(backtest.router)
app.include_router(paper.router)
app.include_router(audit.router)
