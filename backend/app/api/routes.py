from datetime import datetime,timedelta
from fastapi import APIRouter,Depends,HTTPException,Query,status
from sqlalchemy.orm import Session
from sqlalchemy import desc
from app.database.session import get_db
from app.models.models import User,City,AirQualityReading,FavoriteCity,Alert
from app.schemas.schemas import RegisterRequest,LoginRequest,Token,FavoriteRequest
from app.services.auth import hash_password,verify_password,create_token,current_user
from app.services.data_provider import AirQualityProvider
from app.services.aqi_calculator import calculate_aqi,category
from app.services.prediction import forecasts
router=APIRouter(prefix="/api"); provider=AirQualityProvider()
def find_city(db,name):
    city=db.query(City).filter(City.city_name.ilike(name)).first()
    if not city: raise HTTPException(404,"City is not supported yet")
    return city
async def current(db,city):
    data=await provider.fetch(city); reading=AirQualityReading(city_id=city.id,**data); db.add(reading); db.commit(); db.refresh(reading); return reading
@router.get("/health")
def health(): return {"status":"healthy","service":"AirPulse AI API","time":datetime.utcnow()}
@router.post("/auth/register",response_model=Token,status_code=201)
def register(payload:RegisterRequest,db:Session=Depends(get_db)):
    if db.query(User).filter_by(email=payload.email).first(): raise HTTPException(409,"An account with this email already exists")
    u=User(name=payload.name,email=payload.email,password_hash=hash_password(payload.password)); db.add(u);db.commit();db.refresh(u);return {"access_token":create_token(u.id)}
@router.post("/auth/login",response_model=Token)
def login(payload:LoginRequest,db:Session=Depends(get_db)):
    u=db.query(User).filter_by(email=payload.email).first()
    if not u or not verify_password(payload.password,u.password_hash): raise HTTPException(401,"Incorrect email or password")
    return {"access_token":create_token(u.id)}
@router.get("/cities/search")
def city_search(q:str=Query(min_length=1,max_length=80),db:Session=Depends(get_db)):
    return [{"id":c.id,"city":c.city_name,"country":c.country,"latitude":c.latitude,"longitude":c.longitude} for c in db.query(City).filter(City.city_name.ilike(f"%{q}%")).limit(12)]
@router.get("/aqi/current/{city_name}")
async def aqi_current(city_name:str,db:Session=Depends(get_db)):
    city=find_city(db,city_name); r=await current(db,city); p={k:getattr(r,k) for k in ["pm25","pm10","co","no2","so2","o3"]}; _,dom,indices=calculate_aqi(p)
    return {"city":city.city_name,"country":city.country,"aqi":r.aqi,"category":category(r.aqi),"dominant_pollutant":dom.upper().replace("PM25","PM2.5"),"pollutants":{**p,"sub_indices":indices},"weather":{k:getattr(r,k) for k in ["temperature","humidity","pressure","wind_speed","wind_direction"]},"recorded_at":r.recorded_at,"source":r.source,"is_stale":False,"standard":"US EPA AQI"}
@router.get("/aqi/history/{city_name}")
def history(city_name:str,hours:int=Query(24,ge=1,le=2160),db:Session=Depends(get_db)):
    city=find_city(db,city_name); rows=db.query(AirQualityReading).filter(AirQualityReading.city_id==city.id,AirQualityReading.recorded_at>=datetime.utcnow()-timedelta(hours=hours)).order_by(AirQualityReading.recorded_at).all(); return [{"recorded_at":r.recorded_at,"aqi":r.aqi,"pm25":r.pm25,"pm10":r.pm10,"category":category(r.aqi),"source":r.source} for r in rows]
@router.get("/aqi/trend/{city_name}")
def trend(city_name:str,db:Session=Depends(get_db)): return history(city_name,168,db)
@router.get("/aqi/pollutants/{city_name}")
async def pollutants(city_name:str,db:Session=Depends(get_db)): return (await aqi_current(city_name,db))["pollutants"]
@router.get("/aqi/prediction/{city_name}")
async def prediction(city_name:str,db:Session=Depends(get_db)):
    city=find_city(db,city_name); r=await current(db,city); return forecasts(db,city.id,r)
@router.get("/weather/{city_name}")
async def weather(city_name:str,db:Session=Depends(get_db)): return (await aqi_current(city_name,db))["weather"]
@router.get("/alerts")
def alerts(db:Session=Depends(get_db)): return [{"id":a.id,"message":a.message,"threshold":a.threshold,"created_at":a.created_at} for a in db.query(Alert).order_by(desc(Alert.created_at)).limit(20)]
@router.post("/favorites",status_code=201)
def add_favorite(payload:FavoriteRequest,user:User=Depends(current_user),db:Session=Depends(get_db)):
    if not db.get(City,payload.city_id): raise HTTPException(404,"City not found")
    if db.query(FavoriteCity).filter_by(user_id=user.id,city_id=payload.city_id).first(): raise HTTPException(409,"City is already saved")
    db.add(FavoriteCity(user_id=user.id,city_id=payload.city_id));db.commit();return {"message":"City saved"}
@router.get("/favorites")
def favorites(user:User=Depends(current_user),db:Session=Depends(get_db)):
    ids=[f.city_id for f in db.query(FavoriteCity).filter_by(user_id=user.id)]; return [{"id":c.id,"city":c.city_name,"country":c.country} for c in db.query(City).filter(City.id.in_(ids)).all()] if ids else []
@router.delete("/favorites/{city_id}",status_code=204)
def delete_favorite(city_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    f=db.query(FavoriteCity).filter_by(user_id=user.id,city_id=city_id).first()
    if not f: raise HTTPException(404,"Saved city not found")
    db.delete(f);db.commit()
@router.get("/model/performance")
def model_performance():
    from app.services.prediction import MODEL_DIR
    path=MODEL_DIR/"model_evaluation.json"; return __import__("json").loads(path.read_text()) if path.exists() else {"model_name":"Not trained","message":"Run ml/train_model.py to train using historical readings."}
