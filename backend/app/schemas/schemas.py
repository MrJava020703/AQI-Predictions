from datetime import datetime
from pydantic import BaseModel, EmailStr, Field
class RegisterRequest(BaseModel): name: str = Field(min_length=2,max_length=100); email: EmailStr; password: str = Field(min_length=8,max_length=128)
class LoginRequest(BaseModel): email: EmailStr; password: str
class Token(BaseModel): access_token: str; token_type: str = "bearer"
class FavoriteRequest(BaseModel): city_id: int
class AQIResponse(BaseModel): city: str; country: str; aqi: int; category: str; dominant_pollutant: str; pollutants: dict; weather: dict; recorded_at: datetime; source: str; is_stale: bool = False; standard: str = "US EPA AQI"
