from datetime import datetime
import httpx
from app.config.settings import get_settings
from app.services.aqi_calculator import calculate_aqi

class AirQualityProvider:
    """Provider adapter. OpenWeather is live only when AQI_API_KEY is configured."""
    async def fetch(self, city):
        settings=get_settings()
        if settings.aqi_api_key and settings.data_mode != "fallback":
            try:
                async with httpx.AsyncClient(timeout=8) as client:
                    geo=(await client.get("https://api.openweathermap.org/geo/1.0/direct",params={"q":f"{city.city_name},{city.country}","limit":1,"appid":settings.aqi_api_key})).json()[0]
                    aq=(await client.get("https://api.openweathermap.org/data/2.5/air_pollution",params={"lat":geo["lat"],"lon":geo["lon"],"appid":settings.aqi_api_key})).json()["list"][0]["components"]
                    weather=(await client.get("https://api.openweathermap.org/data/2.5/weather",params={"lat":geo["lat"],"lon":geo["lon"],"units":"metric","appid":settings.aqi_api_key})).json()
                p={"pm25":aq.get("pm2_5"),"pm10":aq.get("pm10"),"co":aq.get("co",0)/1000,"no2":aq.get("no2"),"so2":aq.get("so2"),"o3":aq.get("o3")}; aqi,_,_=calculate_aqi(p)
                return {**p,"aqi":aqi,"temperature":weather["main"]["temp"],"humidity":weather["main"]["humidity"],"pressure":weather["main"]["pressure"],"wind_speed":weather["wind"]["speed"],"wind_direction":weather["wind"].get("deg",0),"source":"OpenWeather live"}
            except Exception: pass
        # Explicit deterministic development fallback, never presented as live.
        seed=sum(ord(c) for c in city.city_name); p={"pm25":round(35+(seed%110)*.72,1),"pm10":round(75+(seed%180)*.8,1),"co":round(1.3+(seed%25)/10,1),"no2":round(22+(seed%90),1),"so2":round(5+(seed%30),1),"o3":round(25+(seed%100),1)}; aqi,_,_=calculate_aqi(p)
        return {**p,"aqi":aqi,"temperature":round(19+(seed%16),1),"humidity":45+seed%35,"pressure":1005+seed%20,"wind_speed":round(1.5+(seed%50)/10,1),"wind_direction":seed%360,"source":"Development fallback (not live)"}
