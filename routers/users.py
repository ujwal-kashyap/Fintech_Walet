from fastapi import FastAPI,APIRouter,Depends,HTTPException
from sqlalchemy.orm import Session
from database import get_db
from  models import User ,Wallet
from schemas import UserCreate, UserResponse,UserLogin,Token
from auth import hash_password,verify_password,create_access_token
from pydantic import BaseModel
from dependencies import get_current_user
router=APIRouter()
@router.post("/register",response_model=UserResponse)
def register(user:UserCreate,db:Session=Depends(get_db)):
    existing_user = db.query(User).filter(
        (User.email == user.email) |
        (User.username == user.username)
    ).first()
    if existing_user :
        raise HTTPException(status_code=400,detail="email or username already exists")
    try:
        hashed_password=hash_password(user.password)
        new_user=User(username=user.username,email=user.email,password=hashed_password)
        db.add(new_user)
        db.flush()
        new_wallet=Wallet(user_id=new_user.id,balance=0,currency="INR",status="active")
        db.add(new_wallet)
        db.commit()
        db.refresh(new_user)
        return new_user
    except Exception:
        db.rollback()
        raise
@router.post("/login",response_model=Token)
def login(login_data:UserLogin,db:Session=Depends(get_db)):
    user=db.query(User).filter_by(email=login_data.email).first()
    if not user:
        raise HTTPException(status_code=404,detail="user not found")
    if not verify_password(login_data.password,user.password):
        raise HTTPException(status_code=401, detail="Invalid password")
    access_token = create_access_token(
        data={"sub": str(user.id)})
    return {
        "access_token": access_token,
        "token_type": "bearer"}
    

 