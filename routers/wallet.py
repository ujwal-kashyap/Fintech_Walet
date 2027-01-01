from fastapi import APIRouter, Depends, HTTPException,Header
from sqlalchemy.orm import Session
from database import get_db
from models import Wallet, User,Transaction
from dependencies import get_current_user
from schemas import DepositRequest,WithdrawRequest,TransferRequest,SetWalletPin,ChangeWalletPin
from datetime import datetime, timedelta, timezone,date
from auth import hash_pin,verify_pin
import uuid
router=APIRouter()
@router.get("/balance")
def check_balance(current_user:User=Depends(get_current_user),db: Session = Depends(get_db)):
    wallet=db.query(Wallet).filter(Wallet.user_id==current_user.id).first()
    if not wallet:
        raise HTTPException(status_code=404,detail='wallet not found ')
    return {
        "balance": wallet.balance,
        "currency": wallet.currency}
    
@router.post("/deposit")
def deposit(deposit_data: DepositRequest,  idempotency_key: str = Header(..., alias="Idempotency-Key",
             min_length=1, max_length=100),
            current_user: User = Depends(get_current_user),db: Session = Depends(get_db)):
    wallet=db.query(Wallet).filter(Wallet.user_id==current_user.id).with_for_update().first()
    if not wallet:
            raise HTTPException(status_code=404,detail='wallet not found')
    if wallet.status!='active':
         raise HTTPException(status_code=400,detail='wallet not active ')
    existing_transaction = db.query(Transaction).filter(Transaction.wallet_id == wallet.id,
    Transaction.idempotency_key==idempotency_key,Transaction.type=="DEPOSIT").first()
    if existing_transaction:
        if deposit_data.amount!=existing_transaction.amount:
            db.rollback()
            raise HTTPException(
                status_code=409,
                detail="Idempotency key already used with a different amount")
        response = {"message": "Deposit already processed",
            "reference_id": existing_transaction.reference_id,
            "balance": wallet.balance,
            "currency": wallet.currency,
            "deposited_amount": existing_transaction.amount}
        db.rollback()
        return response

    try:    
        wallet.balance=wallet.balance+deposit_data.amount
        reference_id=str(uuid.uuid4())
        transaction = Transaction(wallet_id=wallet.id,idempotency_key=idempotency_key,
    reference_id=reference_id,
    amount=deposit_data.amount,
    type="DEPOSIT",
    status="SUCCESS")       
        db.add(transaction) 
        db.commit()
        db.refresh(wallet)
    except Exception:
         db.rollback()
         raise
    return{"message": "Deposit successful",
        "balance": wallet.balance,
        "reference_id": reference_id,
        "currency": wallet.currency,
        "deposited_amount": deposit_data.amount}
        
@router.post("/withdraw")
def withdraw(data: WithdrawRequest,current_user: User = Depends(get_current_user),db: Session = Depends(get_db)):
    wallet=db.query(Wallet).filter(Wallet.user_id==current_user.id).with_for_update().first()
    if not wallet:
          raise HTTPException(status_code=404,detail='wallet not found')
    if wallet.status != "active":
         raise HTTPException(status_code=400,detail='account is inactive ')
    if wallet.balance<data.amount:
         raise HTTPException(status_code=400,detail='insufficent balance')
    try:
        wallet.balance-=data.amount
        reference_id=str(uuid.uuid4())
        transaction=Transaction(wallet_id=wallet.id,reference_id=reference_id,amount=data.amount,type='WITHDRAWAL',status="SUCCESS")
        db.add(transaction)
        db.commit()
        db.refresh(wallet)
    except Exception :
         db.rollback()
         raise  
    return {"message":"Withdrawal successful", "reference_id": reference_id, "balance": wallet.balance,"withdraw amount":data.amount}  


@router.get("/transactions")
def get_transactions(
    start_date: date | None = None,
    end_date: date | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)):
    if (start_date is None) != (end_date is None):
        raise HTTPException(
            status_code=400,
            detail="Both start_date and end_date are required")
    if start_date and end_date:
        if start_date > end_date:
            raise HTTPException(
                status_code=400,
                detail="Start date cannot be after end date")
        if (end_date - start_date).days > 90:
            raise HTTPException(
                status_code=400,
                detail="Maximum date range is 90 days")
        start_datetime = datetime.combine(
            start_date, datetime.min.time(), tzinfo=timezone.utc)
        end_datetime = datetime.combine(
            end_date + timedelta(days=1),
            datetime.min.time(),
            tzinfo=timezone.utc)
    else:
        end_datetime = datetime.now(timezone.utc)
        start_datetime = end_datetime - timedelta(days=90)
    wallet = db.query(Wallet).filter(Wallet.user_id == current_user.id).first()
    if not wallet:
        raise HTTPException(
            status_code=404,
            detail="Wallet not found")
    transactions = (db.query(Transaction).filter(
            Transaction.wallet_id == wallet.id,
            Transaction.created_at >= start_datetime,
            Transaction.created_at < end_datetime).order_by(Transaction.created_at.desc()).all())
    return [
    {
        "id": t.id,
        "amount": t.amount,
        "type": t.type,
        "status": t.status,
        "reference_id": t.reference_id,
        "sender_wallet_id": t.sender_wallet_id,
        "receiver_wallet_id": t.receiver_wallet_id,

        "sender_name": (
            db.query(User.username).join(Wallet, User.id == Wallet.user_id)
            .filter(Wallet.id == t.sender_wallet_id).scalar()
            if t.sender_wallet_id else None),

        "receiver_name": (
            db.query(User.username).join(Wallet, User.id == Wallet.user_id)
            .filter(Wallet.id == t.receiver_wallet_id).scalar()
            if t.receiver_wallet_id else None),"created_at": t.created_at}
    for t in transactions]


@router.post("/pin/set")
def set_wallet_pin(data:SetWalletPin,current_user: User = Depends(get_current_user),db: Session = Depends(get_db)):
    wallet=db.query(Wallet).filter(Wallet.user_id==current_user.id).first()
    if not wallet:
        raise HTTPException(status_code=404,detail="wallet not found")
    if wallet.pin_hash is not None:
        raise HTTPException(status_code=400,detail='pin already set')
    try:
        new_pin=hash_pin(data.pin)
        wallet.pin_hash=new_pin
        
        db.commit()
        db.refresh(wallet)
    except Exception :
             db.rollback()
             raise  
    return{"message":"Wallet PIN set successfully"}
@router.post("/pin/change")
def change_pin(data: ChangeWalletPin,current_user: User = Depends(get_current_user),db: Session = Depends(get_db)):
    wallet=db.query(Wallet).filter(
        Wallet.user_id==current_user.id).with_for_update().first()
    if not wallet:
        raise HTTPException(status_code=404, detail="Wallet not found")
    if wallet.pin_hash is None:
        raise HTTPException(status_code=400,detail="Please set wallet PIN first")
    now = datetime.now(timezone.utc)
    if wallet.pin_locked_until is not None:
        if wallet.pin_locked_until > now:
            raise HTTPException(status_code=403,detail="Wallet PIN is temporarily locked")
        wallet.pin_locked_until = None
        wallet.pin_failed_attempts=0
    if not verify_pin(data.current_pin, wallet.pin_hash):
        wallet.pin_failed_attempts+=1
        if wallet.pin_failed_attempts>=5:
            wallet.pin_locked_until = now + timedelta(minutes=15)
            db.commit()
            raise HTTPException(status_code=403,detail="PIN locked for 15 minutes")
        db.commit()
        raise HTTPException(status_code=400,detail="Invalid current PIN")
    if verify_pin(data.new_pin, wallet.pin_hash):
        raise HTTPException(status_code=400,detail="New PIN must be different")
    try:
        wallet.pin_hash = hash_pin(data.new_pin)
        wallet.pin_failed_attempts = 0
        wallet.pin_locked_until = None
        db.commit()
        db.refresh(wallet)
    except Exception:
        db.rollback()
        raise
    return {"message": "Wallet PIN changed successfully"}

@router.post("/transfer")
def wallet_to_wallet_transfer(data: TransferRequest,current_user: User = Depends(get_current_user),db: Session = Depends(get_db)):
    wallets = db.query(Wallet).join(
    User, Wallet.user_id == User.id).filter((Wallet.user_id == current_user.id) |
    ((User.id == data.receiver_id) & (User.username == data.receiver_username))
    ).order_by(Wallet.id).with_for_update(of=Wallet).all()
    sender_wallet=next((w for w in wallets if w.user_id == current_user.id), None)
    receiver=next((w for w in wallets if w.user_id == data.receiver_id), None)

    if not sender_wallet:
        raise HTTPException(status_code=404, detail="Sender wallet not found")
    if sender_wallet.status != "active":
        raise HTTPException(status_code=400, detail="Sender wallet not active")
    if not receiver:
        raise HTTPException(status_code=404, detail="Receiver wallet not found")
    if receiver.status!="active":
        raise HTTPException(status_code=400, detail="Receiver wallet not active")
    if sender_wallet.id==receiver.id:
        raise HTTPException(status_code=400, detail="Cannot transfer to yourself")
    if sender_wallet.balance<data.amount:
        raise HTTPException(status_code=400, detail="Insufficient balance")
    if  sender_wallet.pin_hash is None:
        raise HTTPException(status_code=400, detail="please set the pin first")
    now = datetime.now(timezone.utc)
    # Check if PIN is locked
    if sender_wallet.pin_locked_until is not None:
        if sender_wallet.pin_locked_until > now:
            raise HTTPException(
                status_code=403,
                detail="Wallet PIN is temporarily locked")
        # Lock expired
        sender_wallet.pin_locked_until = None
        sender_wallet.pin_failed_attempts = 0
    # Verify PIN
    if not verify_pin(data.pin, sender_wallet.pin_hash):
        sender_wallet.pin_failed_attempts += 1
        if sender_wallet.pin_failed_attempts >= 5:
            sender_wallet.pin_locked_until = now + timedelta(minutes=15)
            db.commit()
            raise HTTPException(status_code=403,detail="Too many incorrect attempts. PIN locked for 15 minutes")
        db.commit()
        raise HTTPException(status_code=400, detail="Invalid wallet PIN")
    # Correct PIN
    sender_wallet.pin_failed_attempts=0
    sender_wallet.pin_locked_until=None
    try:
        sender_wallet.balance-=data.amount
        receiver.balance += data.amount
        reference_id=str(uuid.uuid4())
        sender_transaction = Transaction(
        wallet_id=sender_wallet.id,
        sender_wallet_id=sender_wallet.id,       
        receiver_wallet_id=receiver.id,reference_id=reference_id,  
        amount=data.amount,
        type="TRANSFER_SENT",
        status="SUCCESS")
        receiver_transaction = Transaction(wallet_id=receiver.id,sender_wallet_id=sender_wallet.id,       
    receiver_wallet_id=receiver.id,reference_id=reference_id,
    amount=data.amount,
    type="TRANSFER_RECEIVED",
    status="SUCCESS")
        db.add_all([sender_transaction, receiver_transaction])
        db.commit()
        db.refresh(sender_wallet)
        db.refresh(receiver)  
    except Exception:
        db.rollback()
        raise
    return {"message": "Payment successful", "status": "SUCCESS",
            "sender_balance": sender_wallet.balance,
                "reference_id": reference_id}   