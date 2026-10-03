from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship
from app.database.session import Base

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True); name = Column(String(100), nullable=False); email = Column(String(255), unique=True, index=True, nullable=False); password_hash = Column(String(255), nullable=False); created_at = Column(DateTime, default=datetime.utcnow)
class City(Base):
    __tablename__ = "cities"
    id = Column(Integer, primary_key=True); city_name = Column(String(120), index=True, nullable=False); country = Column(String(80), nullable=False); latitude = Column(Float); longitude = Column(Float); readings = relationship("AirQualityReading", back_populates="city")
class AirQualityReading(Base):
    __tablename__ = "air_quality_readings"
    id=Column(Integer, primary_key=True); city_id=Column(Integer, ForeignKey("cities.id"), index=True); aqi=Column(Integer, nullable=False); pm25=Column(Float); pm10=Column(Float); co=Column(Float); no2=Column(Float); so2=Column(Float); o3=Column(Float); temperature=Column(Float); humidity=Column(Float); pressure=Column(Float); wind_speed=Column(Float); wind_direction=Column(Float); source=Column(String(60), default="fallback"); recorded_at=Column(DateTime, default=datetime.utcnow, index=True); city=relationship("City", back_populates="readings")
class Prediction(Base):
    __tablename__ = "aqi_predictions"
    id=Column(Integer, primary_key=True); city_id=Column(Integer, ForeignKey("cities.id"), index=True); model_version=Column(String(50)); predicted_aqi=Column(Integer); prediction_horizon=Column(Integer); predicted_for=Column(DateTime); created_at=Column(DateTime, default=datetime.utcnow)
class FavoriteCity(Base):
    __tablename__="favorite_cities"; id=Column(Integer, primary_key=True); user_id=Column(Integer, ForeignKey("users.id")); city_id=Column(Integer, ForeignKey("cities.id")); __table_args__=(UniqueConstraint("user_id","city_id"),)
class Alert(Base):
    __tablename__="alerts"; id=Column(Integer, primary_key=True); city_id=Column(Integer, ForeignKey("cities.id")); threshold=Column(Integer, default=200); message=Column(String(300)); created_at=Column(DateTime, default=datetime.utcnow)
