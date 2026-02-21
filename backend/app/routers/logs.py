from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Optional
from app import database, models, schemas

router = APIRouter()

# Хардкод типов логов
LOG_TYPES = ["INFO", "WARNING", "ERROR", "SUCCESS"]

@router.get("/", response_model=list[schemas.Log])
def read_logs(
    skip: int = 0,
    limit: int = 100,
    log_type: Optional[str] = None,
    db: Session = Depends(database.get_db)
):
    """
    Получает список логов с фильтрацией по типу.
    """
    query = db.query(models.Log)
    
    if log_type and log_type in LOG_TYPES:
        query = query.filter(models.Log.log_type == log_type)
    
    logs = query.order_by(models.Log.created_at.desc()).offset(skip).limit(limit).all()
    return logs

@router.get("/count")
def get_logs_count(
    log_type: Optional[str] = None,
    db: Session = Depends(database.get_db)
):
    """
    Возвращает общее количество логов с учетом фильтра.
    """
    query = db.query(func.count(models.Log.id))
    
    if log_type and log_type in LOG_TYPES:
        query = query.filter(models.Log.log_type == log_type)
    
    count = query.scalar()
    return {"count": count or 0}

@router.get("/{log_id}", response_model=schemas.Log)
def read_log(log_id: int, db: Session = Depends(database.get_db)):
    """
    Получает один лог по ID.
    """
    log = db.query(models.Log).filter(models.Log.id == log_id).first()
    if log is None:
        raise HTTPException(status_code=404, detail="Log not found")
    return log

@router.post("/", response_model=schemas.Log)
def create_log(log: schemas.LogCreate, db: Session = Depends(database.get_db)):
    """
    Создает новый лог.
    """
    if log.log_type not in LOG_TYPES:
        raise HTTPException(status_code=400, detail=f"Недопустимый тип лога. Допустимые: {', '.join(LOG_TYPES)}")
    
    db_log = models.Log(**log.dict())
    db.add(db_log)
    db.commit()
    db.refresh(db_log)
    return db_log

@router.delete("/{log_id}")
def delete_log(log_id: int, db: Session = Depends(database.get_db)):
    """
    Удаляет лог.
    """
    log = db.query(models.Log).filter(models.Log.id == log_id).first()
    if log is None:
        raise HTTPException(status_code=404, detail="Log not found")
    
    db.delete(log)
    db.commit()
    return {"message": "Log deleted"}
