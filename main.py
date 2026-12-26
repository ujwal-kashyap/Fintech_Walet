from fastapi import FastAPI
from database import Base,engine
from routers import users,wallet
import models
app=FastAPI(title="fintech wallet API")
app.include_router(users.router)

app.include_router(
    wallet.router,
    prefix="/wallet",
    tags=["Wallet"]
)
Base.metadata.create_all(bind=engine)
@app.get("/")
def home_page():
    return{"message":"fintech walllet is running"}