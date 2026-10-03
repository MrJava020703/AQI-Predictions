from datetime import datetime, timedelta, timezone
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import jwt, JWTError
from passlib.context import CryptContext
from sqlalchemy.orm import Session
from app.config.settings import get_settings
from app.database.session import get_db
from app.models.models import User
pwd_context=CryptContext(schemes=["bcrypt"], deprecated="auto"); oauth2_scheme=OAuth2PasswordBearer(tokenUrl="/api/auth/login")
def hash_password(value): return pwd_context.hash(value)
def verify_password(value, hashed): return pwd_context.verify(value,hashed)
def create_token(user_id): return jwt.encode({"sub":str(user_id),"exp":datetime.now(timezone.utc)+timedelta(hours=24)},get_settings().jwt_secret,algorithm="HS256")
def current_user(token: str=Depends(oauth2_scheme), db: Session=Depends(get_db)):
    try: user_id=int(jwt.decode(token,get_settings().jwt_secret,algorithms=["HS256"])["sub"])
    except (JWTError,KeyError,ValueError): raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,detail="Invalid authentication token")
    user=db.get(User,user_id)
    if not user: raise HTTPException(status_code=401,detail="User not found")
    return user
