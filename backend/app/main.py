from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.api.routes.v1 import router as v1_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import logger
from app.database.session import Base, SessionLocal, engine
from app.models.models import Location
from app.services.data_provider import DEFAULT_INDIAN_CITIES

settings = get_settings()
limiter = Limiter(key_func=get_remote_address, default_limits=[settings.rate_limit_default])


def seed_default_locations() -> None:
    db = SessionLocal()
    try:
        if db.query(Location).count() == 0:
            for city in DEFAULT_INDIAN_CITIES:
                db.add(
                    Location(
                        name=city["name"],
                        state=city.get("state"),
                        country=city["country"],
                        country_code=city.get("country_code"),
                        latitude=city["latitude"],
                        longitude=city["longitude"],
                        timezone=city.get("timezone"),
                        is_default=city.get("is_default", False),
                    )
                )
            db.commit()
            logger.info("Seeded %d default Indian reference locations.", len(DEFAULT_INDIAN_CITIES))
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    seed_default_locations()
    logger.info("%s v%s started.", settings.app_name, settings.app_version)
    yield
    logger.info("%s shutting down.", settings.app_name)


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "AeroSense AI — Production environmental intelligence REST API featuring "
        "official CPCB India National AQI calculations, genuine Open-Meteo air quality "
        "and weather ingestion, and multi-horizon ML forecasting."
    ),
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
register_exception_handlers(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(v1_router)


@app.get("/", tags=["System"])
def root():
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/api/v1/health",
    }
