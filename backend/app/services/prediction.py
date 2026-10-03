from datetime import datetime,timedelta
from pathlib import Path
import json,joblib
from sqlalchemy import desc
from app.models.models import AirQualityReading
MODEL_DIR=Path(__file__).parents[1]/"ml"/"models"
def forecasts(db, city_id, current):
    rows=db.query(AirQualityReading).filter_by(city_id=city_id).order_by(desc(AirQualityReading.recorded_at)).limit(24).all()
    model_path=MODEL_DIR/"aqi_model.pkl"; meta_path=MODEL_DIR/"model_evaluation.json"; meta=json.loads(meta_path.read_text()) if meta_path.exists() else {"model_name":"Baseline persistence","mae":None,"rmse":None,"r2":None,"training_records":0,"model_version":"untrained"}
    horizons=[1,3,6,12,24,48]; values=[]
    if model_path.exists() and len(rows)>=2:
        model=joblib.load(model_path); lag=[r.aqi for r in reversed(rows)]
        for h in horizons:
            x=[lag[-1],lag[-2],sum(lag[-min(6,len(lag)):])/min(6,len(lag)),current.pm25 or 0,current.pm10 or 0,current.temperature or 0,current.humidity or 0,h]
            value=max(0,min(500,round(float(model.predict([x])[0])))); values.append(value)
    else:
        # Transparent non-ML behavior until model is trained; UI labels it accordingly.
        values=[current.aqi]*len(horizons)
    now=datetime.utcnow(); return {"current_aqi":current.aqi,"model":meta,"is_ml_prediction":model_path.exists(),"forecasts":[{"horizon":h,"aqi":v,"predicted_for":now+timedelta(hours=h)} for h,v in zip(horizons,values)]}
