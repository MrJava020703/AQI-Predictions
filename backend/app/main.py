from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter
from slowapi.util import get_remote_address
from app.database.session import Base,engine,SessionLocal
from app.models.models import City,Alert
from app.api.routes import router
from app.config.settings import get_settings
def seed():
    db=SessionLocal()
    if not db.query(City).count():
        for name,country,lat,lon in [("Delhi","India",28.6139,77.209),("Noida","India",28.5355,77.391),("Mumbai","India",19.076,72.8777),("Bangalore","India",12.9716,77.5946),("Hyderabad","India",17.385,78.4867),("Kolkata","India",22.5726,88.3639),("Chennai","India",13.0827,80.2707),("Pune","India",18.5204,73.8567)]: db.add(City(city_name=name,country=country,latitude=lat,longitude=lon))
        db.commit()
    db.close()
@asynccontextmanager
async def lifespan(app): Base.metadata.create_all(bind=engine);seed();yield
app=FastAPI(title="AirPulse AI API",version="1.0.0",description="Real-time AQI intelligence, historical analytics, and ML forecasts.",lifespan=lifespan)
app.add_middleware(CORSMiddleware,allow_origins=get_settings().origins,allow_credentials=True,allow_methods=["*"],allow_headers=["*"])
app.include_router(router)
