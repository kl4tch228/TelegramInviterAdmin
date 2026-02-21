from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import Optional
from app import database, models, schemas
from app.utils.proxy_checker import check_proxy

router = APIRouter()

@router.get("/", response_model=list[schemas.Proxy])
def read_proxies(
    skip: int = 0, 
    limit: int = 100, 
    deleted: Optional[bool] = False,
    db: Session = Depends(database.get_db)
):
    query = db.query(models.Proxy)
    if deleted is not None:
        query = query.filter(models.Proxy.deleted == deleted)
    proxies = query.offset(skip).limit(limit).all()
    return proxies

@router.get("/{proxy_id}", response_model=schemas.Proxy)
def read_proxy(proxy_id: int, db: Session = Depends(database.get_db)):
    proxy = db.query(models.Proxy).filter(models.Proxy.id == proxy_id).first()
    if proxy is None:
        raise HTTPException(status_code=404, detail="Proxy not found")
    return proxy

@router.post("/", response_model=schemas.Proxy)
def create_proxy(proxy: schemas.ProxyCreate, db: Session = Depends(database.get_db)):
    db_proxy = models.Proxy(**proxy.dict())
    db.add(db_proxy)
    db.commit()
    db.refresh(db_proxy)
    return db_proxy

@router.put("/{proxy_id}", response_model=schemas.Proxy)
def update_proxy(
    proxy_id: int, 
    proxy_update: schemas.ProxyUpdate, 
    db: Session = Depends(database.get_db)
):
    db_proxy = db.query(models.Proxy).filter(models.Proxy.id == proxy_id).first()
    if db_proxy is None:
        raise HTTPException(status_code=404, detail="Proxy not found")
    
    update_data = proxy_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(db_proxy, field, value)
    
    db.commit()
    db.refresh(db_proxy)
    return db_proxy

@router.delete("/{proxy_id}", response_model=schemas.Proxy)
def delete_proxy(proxy_id: int, db: Session = Depends(database.get_db)):
    db_proxy = db.query(models.Proxy).filter(models.Proxy.id == proxy_id).first()
    if db_proxy is None:
        raise HTTPException(status_code=404, detail="Proxy not found")
    
    db_proxy.deleted = True
    db.commit()
    db.refresh(db_proxy)
    return db_proxy

@router.post("/{proxy_id}/check")
def check_proxy_endpoint(proxy_id: int, db: Session = Depends(database.get_db)):
    db_proxy = db.query(models.Proxy).filter(models.Proxy.id == proxy_id).first()
    if db_proxy is None:
        raise HTTPException(status_code=404, detail="Proxy not found")
    
    result = check_proxy(
        db_proxy.ip,
        db_proxy.port,
        db_proxy.username,
        db_proxy.password
    )
    
    return result
