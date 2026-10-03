"""Train AirPulse's time-aware AQI forecasting model from database observations."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parents[1]/"backend"))
import joblib,numpy as np,pandas as pd
from sklearn.ensemble import RandomForestRegressor,GradientBoostingRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error,mean_squared_error,r2_score
from app.database.session import SessionLocal
from app.models.models import AirQualityReading
OUT=Path(__file__).parents[1]/"backend/app/ml/models";OUT.mkdir(parents=True,exist_ok=True)
def make_features(frame):
    frame=frame.sort_values("recorded_at").copy(); frame["lag1"]=frame.aqi.shift(1);frame["lag2"]=frame.aqi.shift(2);frame["roll6"]=frame.aqi.rolling(6).mean();frame["hour"]=pd.to_datetime(frame.recorded_at).dt.hour
    return frame.dropna()
def main():
    db=SessionLocal();rows=db.query(AirQualityReading).all();db.close();df=pd.DataFrame([{c.name:getattr(r,c.name) for c in r.__table__.columns} for r in rows])
    if len(df)<40: raise SystemExit("Need at least 40 historical readings. Start the API and collect live/fallback development readings first.")
    df=make_features(df); features=["lag1","lag2","roll6","pm25","pm10","temperature","humidity","hour"]; X=df[features].fillna(0);y=df.aqi;split=max(1,int(len(df)*.8)); Xtr,Xte,ytr,yte=X.iloc[:split],X.iloc[split:],y.iloc[:split],y.iloc[split:]
    candidates={"Linear Regression":LinearRegression(),"Random Forest":RandomForestRegressor(n_estimators=250,min_samples_leaf=2,random_state=42,n_jobs=-1),"Gradient Boosting":GradientBoostingRegressor(random_state=42)}; scored=[]
    for name,model in candidates.items():
        model.fit(Xtr,ytr);p=model.predict(Xte);scored.append((mean_squared_error(yte,p)**.5,name,model,p))
    rmse,name,model,pred=min(scored,key=lambda x:x[0]);model.fit(X,y);joblib.dump(model,OUT/"aqi_model.pkl")
    meta={"model_name":name,"model_version":"v1.0","mae":round(float(mean_absolute_error(yte,pred)),2),"rmse":round(float(rmse),2),"r2":round(float(r2_score(yte,pred)),3),"training_date":pd.Timestamp.utcnow().isoformat(),"training_records":len(df),"features":features,"evaluation":"Time-ordered 80/20 holdout; no shuffle."};(OUT/"model_evaluation.json").write_text(json.dumps(meta,indent=2));print(json.dumps(meta,indent=2))
if __name__=="__main__":main()
