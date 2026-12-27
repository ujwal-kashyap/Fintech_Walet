from pydantic import BaseModel,EmailStr,Field
from decimal import Decimal

class UserCreate(BaseModel):
    username:str
    email:EmailStr
    password:str
class UserResponse(BaseModel):
    id:int
    username:str
    email:EmailStr
    model_config={"from_attributes":True}
class UserLogin(BaseModel):
    email:EmailStr
    password:str
class Token(BaseModel):
    access_token:str
    token_type:str  
class DepositRequest(BaseModel):
    amount:Decimal=Field(gt=0,decimal_places=2,max_digits=18)
class WithdrawRequest(BaseModel):
    amount:Decimal=Field(gt=0,decimal_places=2,max_digits=18)
class TransferRequest(BaseModel):
     receiver_id:int
     receiver_username:str
     amount:Decimal=Field(gt=0,decimal_places=2,max_digits=18)
     pin:str=Field(min_length=6,max_length=6,pattern=r"^\d{6}$")
class SetWalletPin(BaseModel):
    pin:str=Field(min_length=6,max_length=6,pattern=r"^\d{6}$") 
class ChangeWalletPin(BaseModel):
    current_pin:str=Field(min_length=6,max_length=6,pattern=r"^\d{6}$") 
    new_pin:str=Field(min_length=6,max_length=6,pattern=r"^\d{6}$") 