from sqlalchemy import Column,String,Integer,ForeignKey,Numeric,DateTime,UniqueConstraint
from database import Base
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from sqlalchemy import CheckConstraint
class User(Base):
    __tablename__="users"
    id=Column(Integer,primary_key=True,index=True,autoincrement=True)
    username=Column(String(30),nullable=False,unique=True)
    email=Column(String(100),nullable=False,unique=True)
    password=Column(String(255),nullable=False) 
    wallet=relationship("Wallet",back_populates='user',uselist=False)
class Wallet(Base):
    __tablename__="wallets"
    __table_args__=(CheckConstraint("balance >= 0", name="ck_wallet_balance_non_negative"),)
    id=Column(Integer,primary_key=True,index=True,autoincrement=True)
    user_id=Column(Integer,ForeignKey("users.id"),unique=True,nullable=False)
    balance=Column(Numeric(18, 2),nullable=False,default=(0))
    currency=Column(String(3), nullable=False,default="INR")    
    status=Column(String(20), nullable=False, default="active")
    user = relationship("User", back_populates="wallet")
    transactions = relationship("Transaction",back_populates="wallet",foreign_keys="Transaction.wallet_id")
    pin_hash=Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    pin_failed_attempts = Column(Integer, nullable=False, default=0)
    pin_locked_until = Column(DateTime(timezone=True), nullable=True)   
class Transaction(Base):
    __tablename__="transactions"
    __table_args__ = (UniqueConstraint("wallet_id","idempotency_key",name="uq_wallet_idempotency_key"),
    CheckConstraint(
        "amount > 0",
        name="ck_transaction_amount_positive"),)
    idempotency_key = Column(String(100), nullable=True)
    id=Column(Integer,primary_key=True,index=True,autoincrement=True)
    wallet_id=Column(Integer, ForeignKey("wallets.id"), nullable=False)
    reference_id=Column(String(36), nullable=True, index=True)
    amount=Column(Numeric   (18,2),nullable=False)
    type = Column(String(20), nullable=False)
    status = Column(String(20), nullable=False, default="SUCCESS")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    wallet = relationship(
    "Wallet",
    back_populates="transactions",
    foreign_keys=[wallet_id])
    sender_wallet_id = Column(Integer, ForeignKey("wallets.id"), nullable=True)
    receiver_wallet_id = Column(Integer, ForeignKey("wallets.id"), nullable=True)
