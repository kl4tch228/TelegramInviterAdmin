from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, joinedload
from typing import Optional, List
from pydantic import BaseModel, validator
import asyncio
from app import database, models, schemas
from app.utils.file_storage import (
    save_session_file, delete_session_file, get_session_file_path,
    save_avatar_file, delete_avatar_file, get_avatar_file_path
)
from app.utils.session_creator import start_authorization, sign_in, save_session_file_from_client
from app.utils.telegram_client import (
    close_client, 
    make_account_admin_in_channel, 
    create_client_from_session, 
    get_account_info_from_session,
    update_account_profile_in_telegram
)
from app.utils.logger import log_to_db
from pathlib import Path

router = APIRouter()


def get_all_admin_channels(account: models.Account) -> List[models.Channel]:
    """
    Объединяет каналы, где аккаунт является владельцем и назначенным администратором.
    """
    channels = []
    # Каналы, где аккаунт является владельцем
    if account.owned_channels:
        channels.extend([ch for ch in account.owned_channels if not ch.deleted])
    # Каналы, где аккаунт является назначенным администратором
    if account.assigned_admin_channels:
        for channel_admin in account.assigned_admin_channels:
            if not channel_admin.deleted and channel_admin.channel and not channel_admin.channel.deleted:
                channels.append(channel_admin.channel)
    return channels

class SendCodeRequest(BaseModel):
    api_id: int
    api_hash: str
    phone_number: str
    proxy_id: Optional[int] = None
    
    @validator('api_id')
    def validate_api_id(cls, v):
        if v <= 0:
            raise ValueError('API ID должен быть положительным числом')
        return v
    
    @validator('api_hash')
    def validate_api_hash(cls, v):
        if not v or not v.strip():
            raise ValueError('API Hash не может быть пустым')
        if len(v.strip()) < 10:
            raise ValueError('API Hash слишком короткий')
        return v.strip()
    
    @validator('phone_number')
    def validate_phone_number(cls, v):
        if not v or not v.strip():
            raise ValueError('Номер телефона не может быть пустым')
        return v.strip()

class VerifyCodeRequest(BaseModel):
    api_id: int
    api_hash: str
    phone_number: str
    phone_code: str
    phone_code_hash: str
    proxy_id: Optional[int] = None
    password: Optional[str] = None
    
    @validator('api_id')
    def validate_api_id(cls, v):
        if v <= 0:
            raise ValueError('API ID должен быть положительным числом')
        return v
    
    @validator('api_hash')
    def validate_api_hash(cls, v):
        if not v or not v.strip():
            raise ValueError('API Hash не может быть пустым')
        if len(v.strip()) < 10:
            raise ValueError('API Hash слишком короткий')
        return v.strip()
    
    @validator('phone_code')
    def validate_phone_code(cls, v):
        if not v or not v.strip():
            raise ValueError('Код подтверждения не может быть пустым')
        return v.strip()
    
    @validator('phone_code_hash')
    def validate_phone_code_hash(cls, v):
        if not v or not v.strip():
            raise ValueError('Phone code hash не может быть пустым')
        return v.strip()

@router.get("/", response_model=list[schemas.Account])
def read_accounts(
    skip: int = 0,
    limit: int = 100,
    deleted: Optional[bool] = False,
    db: Session = Depends(database.get_db)
):
    query = db.query(models.Account).options(
        joinedload(models.Account.proxy),
        joinedload(models.Account.owned_channels),  # Каналы, где аккаунт является владельцем
        joinedload(models.Account.assigned_admin_channels).joinedload(models.ChannelAdmin.channel)  # Каналы, где аккаунт является назначенным администратором
    )
    if deleted is not None:
        query = query.filter(models.Account.deleted == deleted)
    accounts = query.offset(skip).limit(limit).all()
    
    # Объединяем каналы для каждого аккаунта
    for account in accounts:
        # Временно устанавливаем admin_channels для сериализации
        account.admin_channels = get_all_admin_channels(account)
    
    return accounts

@router.get("/{account_id}", response_model=schemas.Account)
def read_account(account_id: int, db: Session = Depends(database.get_db)):
    account = db.query(models.Account).options(
        joinedload(models.Account.proxy),
        joinedload(models.Account.owned_channels),  # Каналы, где аккаунт является владельцем
        joinedload(models.Account.assigned_admin_channels).joinedload(models.ChannelAdmin.channel)  # Каналы, где аккаунт является назначенным администратором
    ).filter(models.Account.id == account_id).first()
    if account is None:
        raise HTTPException(status_code=404, detail="Account not found")
    
    # Объединяем каналы для сериализации
    account.admin_channels = get_all_admin_channels(account)
    
    return account

@router.post("/", response_model=schemas.Account)
async def create_account(
    phone_number: Optional[str] = Form(None),
    proxy_id: Optional[int] = Form(None),
    session_file: Optional[UploadFile] = File(None),
    db: Session = Depends(database.get_db)
):
    # Валидация: phone_number обязателен, если нет session_file
    if not phone_number and not session_file:
        raise HTTPException(
            status_code=400, 
            detail="Необходимо указать номер телефона или загрузить файл сессии"
        )
    
    # Валидация proxy_id, если указан
    if proxy_id is not None:
        proxy = db.query(models.Proxy).filter(
            models.Proxy.id == proxy_id,
            models.Proxy.deleted == False
        ).first()
        if not proxy:
            raise HTTPException(status_code=400, detail="Прокси не найден или удален")
    
    # Создаем аккаунт с временным phone_number (будет обновлен из сессии, если есть)
    initial_phone = phone_number or "temp"  # Временное значение, будет заменено из сессии
    db_account = models.Account(phone_number=initial_phone, proxy_id=proxy_id)
    db.add(db_account)
    db.flush()  # Получаем ID без коммита
    
    # Сохраняем файл сессии, если он есть
    session_file_path = None
    if session_file:
        # Проверяем расширение
        if not session_file.filename.endswith('.session'):
            db.rollback()
            raise HTTPException(status_code=400, detail="Файл должен иметь расширение .session")
        
        file_content = await session_file.read()
        if len(file_content) > 2 * 1024 * 1024:  # 2 MB
            db.rollback()
            raise HTTPException(status_code=400, detail="Размер файла не должен превышать 2 MB")
        
        session_file_path = save_session_file(file_content, db_account.id, session_file.filename)
        db_account.session_file_path = session_file_path
        
        # Автоматически обновляем информацию из сессии
        client = None
        try:
            client = await create_client_from_session(
                session_file_path,
                proxy_id=proxy_id,
                db=db
            )
            if client:
                account_info = await get_account_info_from_session(client, db)
                # Телефон всегда берется из сессии, если она есть
                if account_info.get("phone"):
                    db_account.phone_number = account_info["phone"]
                elif not phone_number:
                    # Если телефон не был передан и не получен из сессии - ошибка
                    db.rollback()
                    raise HTTPException(
                        status_code=400, 
                        detail="Не удалось получить номер телефона из сессии"
                    )
                db_account.username = account_info.get("username")
                db_account.first_name = account_info.get("first_name")
                db_account.last_name = account_info.get("last_name")
                db_account.about = account_info.get("about")
                
                # Сохраняем аватарку, если она есть
                if account_info.get("avatar_bytes"):
                    try:
                        avatar_path = save_avatar_file(account_info["avatar_bytes"], db_account.id)
                        db_account.avatar_file_path = avatar_path
                    except Exception as e:
                        log_to_db(f"Ошибка при сохранении аватарки: {str(e)}", "WARNING", db)
        except HTTPException:
            raise
        except Exception as e:
            # Если не удалось получить информацию из сессии, но phone_number был передан - продолжаем
            if phone_number:
                log_to_db(f"Не удалось получить информацию из сессии: {str(e)}", "WARNING", db)
            else:
                # Если phone_number не был передан, то сессия обязательна
                db.rollback()
                raise HTTPException(
                    status_code=400,
                    detail=f"Не удалось получить информацию из сессии: {str(e)}"
                )
        finally:
            if client:
                await close_client(client)
    
    db.commit()
    db.refresh(db_account)
    # Загружаем прокси и каналы для ответа
    if db_account.proxy_id:
        db.refresh(db_account, ['proxy'])
    # Загружаем каналы (владелец и назначенные администраторы)
    db.refresh(db_account, ['owned_channels', 'assigned_admin_channels'])
    # Объединяем каналы для сериализации
    db_account.admin_channels = get_all_admin_channels(db_account)
    return db_account

@router.put("/{account_id}", response_model=schemas.Account)
async def update_account(
    account_id: int,
    phone_number: Optional[str] = Form(None),
    username: Optional[str] = Form(None),
    first_name: Optional[str] = Form(None),
    last_name: Optional[str] = Form(None),
    about: Optional[str] = Form(None),
    proxy_id: Optional[int] = Form(None),
    session_file: Optional[UploadFile] = File(None),
    avatar_file: Optional[UploadFile] = File(None),
    deleted: Optional[bool] = Form(None),
    db: Session = Depends(database.get_db)
):
    db_account = db.query(models.Account).filter(models.Account.id == account_id).first()
    if db_account is None:
        raise HTTPException(status_code=404, detail="Account not found")
    
    # phone_number не обновляется - это readOnly поле
    # if phone_number is not None:
    #     db_account.phone_number = phone_number
    
    if username is not None:
        # Пустая строка означает удаление username
        db_account.username = username if username else None
    
    if first_name is not None:
        # Пустая строка означает удаление first_name
        db_account.first_name = first_name if first_name else None
    
    if last_name is not None:
        # Пустая строка означает удаление last_name
        db_account.last_name = last_name if last_name else None
    
    # about не обновляется через API - это readOnly поле
    # if about is not None:
    #     db_account.about = about if about else None
    
    # Обновляем proxy_id, если передан
    if proxy_id is not None:
        if proxy_id == 0:  # 0 означает "убрать прокси"
            db_account.proxy_id = None
        else:
            # Валидация proxy_id
            proxy = db.query(models.Proxy).filter(
                models.Proxy.id == proxy_id,
                models.Proxy.deleted == False
            ).first()
            if not proxy:
                raise HTTPException(status_code=400, detail="Прокси не найден или удален")
            db_account.proxy_id = proxy_id
    
    # Обновляем deleted, если передан
    if deleted is not None:
        db_account.deleted = deleted
    
    # Обновляем файл сессии, если он передан
    if session_file:
        # Удаляем старый файл
        if db_account.session_file_path:
            delete_session_file(db_account.session_file_path)
        
        # Проверяем расширение
        if not session_file.filename.endswith('.session'):
            raise HTTPException(status_code=400, detail="Файл должен иметь расширение .session")
        
        file_content = await session_file.read()
        if len(file_content) > 2 * 1024 * 1024:  # 2 MB
            raise HTTPException(status_code=400, detail="Размер файла не должен превышать 2 MB")
        
        session_file_path = save_session_file(file_content, db_account.id, session_file.filename)
        db_account.session_file_path = session_file_path
    
    # Обновляем аватарку, если она передана
    if avatar_file:
        # Удаляем старую аватарку
        if db_account.avatar_file_path:
            delete_avatar_file(db_account.avatar_file_path)
            db_account.avatar_file_path = None
        
        # Проверяем расширение
        allowed_extensions = ['.jpg', '.jpeg', '.png', '.webp']
        file_extension = None
        if avatar_file.filename:
            file_extension = Path(avatar_file.filename).suffix.lower()
        
        if not file_extension or file_extension not in allowed_extensions:
            raise HTTPException(
                status_code=400, 
                detail=f"Файл должен иметь одно из расширений: {', '.join(allowed_extensions)}"
            )
        
        # Проверяем размер (5 MB)
        file_content = await avatar_file.read()
        if len(file_content) > 5 * 1024 * 1024:  # 5 MB
            raise HTTPException(status_code=400, detail="Размер файла аватарки не должен превышать 5 MB")
        
        # Сохраняем байты для обновления в Telegram
        avatar_bytes_for_telegram = file_content
        
        # Сохраняем новую аватарку
        try:
            avatar_path = save_avatar_file(file_content, db_account.id)
            db_account.avatar_file_path = avatar_path
            log_to_db(f"Аватарка обновлена для аккаунта ID={account_id}", "SUCCESS", db)
        except Exception as e:
            log_to_db(f"Ошибка при сохранении аватарки: {str(e)}", "ERROR", db)
            raise HTTPException(status_code=500, detail=f"Ошибка при сохранении аватарки: {str(e)}")
    else:
        avatar_bytes_for_telegram = None
    
    # Обновляем профиль в Telegram, если были изменены соответствующие поля и есть сессия
    # about не обновляется - это readOnly поле
    profile_changed = (
        first_name is not None or 
        last_name is not None or 
        username is not None or
        avatar_bytes_for_telegram is not None
    )
    
    if profile_changed and db_account.session_file_path:
        client = None
        try:
            client = await create_client_from_session(
                db_account.session_file_path,
                proxy_id=db_account.proxy_id,
                db=db
            )
            
            if client:
                # Обновляем профиль в Telegram (about не передаем, так как это readOnly)
                result = await update_account_profile_in_telegram(
                    client,
                    first_name=first_name if first_name is not None else None,
                    last_name=last_name if last_name is not None else None,
                    about=None,  # about не обновляется
                    username=username if username is not None else None,
                    avatar_bytes=avatar_bytes_for_telegram,
                    db=db
                )
                
                if not result.get("success"):
                    error_msg = result.get("error", "Неизвестная ошибка")
                    log_to_db(f"Не удалось обновить профиль в Telegram: {error_msg}", "WARNING", db)
                    # Не прерываем процесс, так как данные уже сохранены в БД
            else:
                log_to_db("Не удалось создать клиент для обновления профиля в Telegram", "WARNING", db)
        except Exception as e:
            log_to_db(f"Ошибка при обновлении профиля в Telegram: {str(e)}", "WARNING", db)
            # Не прерываем процесс, так как данные уже сохранены в БД
        finally:
            if client:
                await close_client(client)
    
    db.commit()
    db.refresh(db_account)
    # Загружаем прокси и каналы для ответа
    if db_account.proxy_id:
        db.refresh(db_account, ['proxy'])
    # Загружаем каналы (владелец и назначенные администраторы)
    db.refresh(db_account, ['owned_channels', 'assigned_admin_channels'])
    # Объединяем каналы для сериализации
    db_account.admin_channels = get_all_admin_channels(db_account)
    return db_account

@router.delete("/{account_id}", response_model=schemas.Account)
def delete_account(account_id: int, db: Session = Depends(database.get_db)):
    db_account = db.query(models.Account).filter(models.Account.id == account_id).first()
    if db_account is None:
        raise HTTPException(status_code=404, detail="Account not found")
    
    # Удаляем файл аватарки, если он есть
    if db_account.avatar_file_path:
        delete_avatar_file(db_account.avatar_file_path)
    
    db_account.deleted = True
    db.commit()
    db.refresh(db_account)
    # Загружаем каналы для ответа
    # Загружаем каналы (владелец и назначенные администраторы)
    db.refresh(db_account, ['owned_channels', 'assigned_admin_channels'])
    # Объединяем каналы для сериализации
    db_account.admin_channels = get_all_admin_channels(db_account)
    return db_account

@router.post("/auth/send-code")
async def send_auth_code(request: SendCodeRequest, db: Session = Depends(database.get_db)):
    """
    Отправляет код подтверждения для авторизации через api_id/api_hash.
    """
    # Получаем прокси, если указан
    proxy_config = None
    if request.proxy_id:
        proxy = db.query(models.Proxy).filter(
            models.Proxy.id == request.proxy_id,
            models.Proxy.deleted == False
        ).first()
        if not proxy:
            raise HTTPException(status_code=400, detail="Прокси не найден или удален")
        proxy_config = {
            "proxy_type": "socks5",
            "addr": proxy.ip,
            "port": proxy.port,
            "username": proxy.username,
            "password": proxy.password
        }
    
    # Отправляем код
    result = await start_authorization(
        request.api_id,
        request.api_hash,
        request.phone_number,
        proxy_config,
        db
    )
    
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["error"])
    
    return {
        "phone_code_hash": result["phone_code_hash"],
        "message": "Код подтверждения отправлен"
    }

@router.post("/auth/verify-code")
async def verify_auth_code(request: VerifyCodeRequest, db: Session = Depends(database.get_db)):
    """
    Проверяет код подтверждения и создает аккаунт с сессией.
    """
    # Получаем прокси, если указан
    proxy_config = None
    if request.proxy_id:
        proxy = db.query(models.Proxy).filter(
            models.Proxy.id == request.proxy_id,
            models.Proxy.deleted == False
        ).first()
        if not proxy:
            raise HTTPException(status_code=400, detail="Прокси не найден или удален")
        proxy_config = {
            "proxy_type": "socks5",
            "addr": proxy.ip,
            "port": proxy.port,
            "username": proxy.username,
            "password": proxy.password
        }
    
    # Проверяем код и создаем сессию
    client = None
    try:
        client, session_file_path, error = await sign_in(
            request.api_id,
            request.api_hash,
            request.phone_number,
            request.phone_code,
            request.phone_code_hash,
            proxy_config,
            request.password,
            db
        )
        
        if error == "PASSWORD_REQUIRED":
            return {
                "requires_password": True,
                "message": "Требуется пароль 2FA"
            }
        
        if error or not client:
            error_detail = error or "Ошибка при авторизации"
            raise HTTPException(status_code=400, detail=error_detail)
        
        # Создаем аккаунт в БД
        db_account = models.Account(
            phone_number=request.phone_number,
            proxy_id=request.proxy_id
        )
        db.add(db_account)
        db.flush()  # Получаем ID без коммита
        
        # Сохраняем сессию в файл (передаем путь к временной сессии)
        final_session_path = await save_session_file_from_client(
            client, 
            session_file_path,
            db_account.id, 
            db
        )
        db_account.session_file_path = final_session_path
        
        # Автоматически обновляем информацию из сессии
        try:
            account_info = await get_account_info_from_session(client, db)
            if account_info.get("phone"):
                db_account.phone_number = account_info["phone"]
            db_account.username = account_info.get("username")
            db_account.first_name = account_info.get("first_name")
            db_account.last_name = account_info.get("last_name")
            db_account.about = account_info.get("about")
            
            # Сохраняем аватарку, если она есть
            if account_info.get("avatar_bytes"):
                try:
                    avatar_path = save_avatar_file(account_info["avatar_bytes"], db_account.id)
                    db_account.avatar_file_path = avatar_path
                except Exception as e:
                    log_to_db(f"Ошибка при сохранении аватарки: {str(e)}", "WARNING", db)
        except Exception as e:
            # Если не удалось получить информацию, не прерываем создание аккаунта
            # Просто логируем ошибку
            pass
        
        db.commit()
        db.refresh(db_account)
        
        # Загружаем прокси и каналы для ответа
        if db_account.proxy_id:
            db.refresh(db_account, ['proxy'])
        # Загружаем каналы (владелец и назначенные администраторы)
        db.refresh(db_account, ['owned_channels', 'assigned_admin_channels'])
        # Объединяем каналы для сериализации
        db_account.admin_channels = get_all_admin_channels(db_account)
        
        return db_account
        
    except HTTPException:
        # Пробрасываем HTTPException как есть
        raise
    except Exception as e:
        db.rollback()
        error_msg = f"Ошибка при создании аккаунта: {str(e)}"
        raise HTTPException(status_code=500, detail=error_msg)
    finally:
        if client:
            await close_client(client)

@router.get("/{account_id}/avatar")
def get_account_avatar(account_id: int, db: Session = Depends(database.get_db)):
    """
    Возвращает файл аватарки аккаунта.
    """
    db_account = db.query(models.Account).filter(models.Account.id == account_id).first()
    if db_account is None:
        raise HTTPException(status_code=404, detail="Account not found")
    
    if not db_account.avatar_file_path:
        raise HTTPException(status_code=404, detail="Avatar file not found")
    
    file_path = get_avatar_file_path(db_account.avatar_file_path)
    if not file_path:
        raise HTTPException(status_code=404, detail="Avatar file not found on disk")
    
    return FileResponse(
        path=str(file_path),
        media_type="image/jpeg",
        filename=f"avatar_{account_id}.jpg"
    )

@router.get("/{account_id}/session")
def download_session(account_id: int, db: Session = Depends(database.get_db)):
    db_account = db.query(models.Account).filter(models.Account.id == account_id).first()
    if db_account is None:
        raise HTTPException(status_code=404, detail="Account not found")
    
    if not db_account.session_file_path:
        raise HTTPException(status_code=404, detail="Session file not found")
    
    file_path = get_session_file_path(db_account.session_file_path)
    if not file_path:
        raise HTTPException(status_code=404, detail="Session file not found on disk")
    
    return FileResponse(
        path=str(file_path),
        filename=f"account_{account_id}.session",
        media_type="application/octet-stream"
    )

@router.post("/{account_id}/session")
async def upload_session(
    account_id: int,
    session_file: UploadFile = File(...),
    db: Session = Depends(database.get_db)
):
    db_account = db.query(models.Account).filter(models.Account.id == account_id).first()
    if db_account is None:
        raise HTTPException(status_code=404, detail="Account not found")
    
    # Удаляем старый файл
    if db_account.session_file_path:
        delete_session_file(db_account.session_file_path)
    
    # Проверяем расширение
    if not session_file.filename.endswith('.session'):
        raise HTTPException(status_code=400, detail="Файл должен иметь расширение .session")
    
    file_content = await session_file.read()
    if len(file_content) > 2 * 1024 * 1024:  # 2 MB
        raise HTTPException(status_code=400, detail="Размер файла не должен превышать 2 MB")
    
    session_file_path = save_session_file(file_content, db_account.id, session_file.filename)
    db_account.session_file_path = session_file_path
    
    db.commit()
    db.refresh(db_account)
    return {"message": "Session file uploaded successfully", "session_file_path": db_account.session_file_path}

class MakeAdminRequest(BaseModel):
    channel_id: int

@router.post("/{account_id}/make-admin")
async def make_account_admin(
    account_id: int,
    request: MakeAdminRequest,
    db: Session = Depends(database.get_db)
):
    """
    Назначает аккаунт администратором канала с правами только на добавление участников.
    Главный администратор канала (из channels.admin_account_id) использует свой аккаунт для назначения.
    """
    # Получаем целевой аккаунт
    target_account = db.query(models.Account).filter(
        models.Account.id == account_id,
        models.Account.deleted == False
    ).first()
    
    if not target_account:
        raise HTTPException(status_code=404, detail="Аккаунт не найден или удален")
    
    if not target_account.session_file_path:
        raise HTTPException(status_code=400, detail="У целевого аккаунта нет файла сессии")
    
    # Получаем канал
    channel = db.query(models.Channel).filter(
        models.Channel.id == request.channel_id,
        models.Channel.deleted == False
    ).first()
    
    if not channel:
        raise HTTPException(status_code=404, detail="Канал не найден или удален")
    
    if not channel.admin_account_id:
        raise HTTPException(status_code=400, detail="У канала нет главного администратора")
    
    # Получаем главного администратора
    owner_account = db.query(models.Account).filter(
        models.Account.id == channel.admin_account_id,
        models.Account.deleted == False
    ).first()
    
    if not owner_account:
        raise HTTPException(status_code=404, detail="Главный администратор канала не найден")
    
    if not owner_account.session_file_path:
        raise HTTPException(status_code=400, detail="У главного администратора нет файла сессии")
    
    # Создаем клиент для главного администратора
    owner_client = None
    try:
        owner_client = await create_client_from_session(
            owner_account.session_file_path,
            proxy_id=owner_account.proxy_id,
            db=db
        )
        
        if not owner_client:
            raise HTTPException(status_code=500, detail="Не удалось создать клиент для главного администратора")
        
        # Назначаем администратора
        # Используем username, если он есть, для более надежного поиска
        result = await make_account_admin_in_channel(
            owner_client,
            channel.link,
            target_account.phone_number,
            target_account.username,
            db
        )
        
        if not result["success"]:
            raise HTTPException(status_code=400, detail=result["error"])
        
        # Сохраняем запись в channel_admins
        try:
            # Проверяем, не существует ли уже такая запись (включая удаленные)
            existing_admin = db.query(models.ChannelAdmin).filter(
                models.ChannelAdmin.account_id == account_id,
                models.ChannelAdmin.channel_id == request.channel_id
            ).first()
            
            if not existing_admin:
                # Создаем новую запись
                channel_admin = models.ChannelAdmin(
                    account_id=account_id,
                    channel_id=request.channel_id,
                    deleted=False
                )
                db.add(channel_admin)
                db.commit()
                db.refresh(channel_admin)
                log_to_db(
                    f"Создана запись в channel_admins: account_id={account_id}, channel_id={request.channel_id}, id={channel_admin.id}",
                    "SUCCESS",
                    db
                )
            else:
                # Если запись существует, но помечена как удаленная, восстанавливаем её
                if existing_admin.deleted:
                    existing_admin.deleted = False
                    db.commit()
                    log_to_db(
                        f"Восстановлена запись в channel_admins: account_id={account_id}, channel_id={request.channel_id}",
                        "SUCCESS",
                        db
                    )
                else:
                    log_to_db(
                        f"Запись в channel_admins уже существует: account_id={account_id}, channel_id={request.channel_id}",
                        "INFO",
                        db
                    )
        except Exception as e:
            # Логируем ошибку, но не прерываем процесс назначения администратора
            log_to_db(
                f"Ошибка при создании записи в channel_admins: {str(e)}",
                "ERROR",
                db
            )
            db.rollback()
            # Не прерываем процесс, так как администратор уже назначен в Telegram
        
        return {
            "message": result["message"],
            "success": True
        }
        
    except HTTPException:
        raise
    except Exception as e:
        error_msg = f"Ошибка при назначении администратора: {str(e)}"
        log_to_db(f"Ошибка при назначении администратора: {error_msg}", "ERROR", db)
        raise HTTPException(status_code=500, detail=error_msg)
    finally:
        if owner_client:
            await close_client(owner_client)

@router.post("/{account_id}/update-info", response_model=schemas.Account)
async def update_account_info(
    account_id: int,
    db: Session = Depends(database.get_db)
):
    """
    Обновляет информацию об аккаунте (номер телефона и username) из сессии.
    """
    db_account = db.query(models.Account).options(
        joinedload(models.Account.proxy),
        joinedload(models.Account.owned_channels),
        joinedload(models.Account.assigned_admin_channels).joinedload(models.ChannelAdmin.channel)
    ).filter(
        models.Account.id == account_id,
        models.Account.deleted == False
    ).first()
    
    if not db_account:
        raise HTTPException(status_code=404, detail="Аккаунт не найден или удален")
    
    if not db_account.session_file_path:
        raise HTTPException(status_code=400, detail="У аккаунта нет файла сессии")
    
    # Создаем клиент из сессии
    client = None
    try:
        client = await create_client_from_session(
            db_account.session_file_path,
            proxy_id=db_account.proxy_id,
            db=db
        )
        
        if not client:
            raise HTTPException(status_code=500, detail="Не удалось создать клиент из сессии")
        
        # Получаем информацию об аккаунте
        account_info = await get_account_info_from_session(client, db)
        
        # Обновляем данные в БД
        if account_info.get("phone"):
            db_account.phone_number = account_info["phone"]
        db_account.username = account_info.get("username")
        db_account.first_name = account_info.get("first_name")
        db_account.last_name = account_info.get("last_name")
        db_account.about = account_info.get("about")
        
        # Удаляем старую аватарку, если она есть
        if db_account.avatar_file_path:
            delete_avatar_file(db_account.avatar_file_path)
            db_account.avatar_file_path = None
        
        # Сохраняем новую аватарку, если она есть
        if account_info.get("avatar_bytes"):
            try:
                avatar_path = save_avatar_file(account_info["avatar_bytes"], db_account.id)
                db_account.avatar_file_path = avatar_path
            except Exception as e:
                log_to_db(f"Ошибка при сохранении аватарки: {str(e)}", "WARNING", db)
        
        db.commit()
        db.refresh(db_account, ['proxy', 'owned_channels', 'assigned_admin_channels'])
        
        # Объединяем каналы для сериализации
        db_account.admin_channels = get_all_admin_channels(db_account)
        
        return db_account
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        error_msg = f"Ошибка при обновлении информации об аккаунте: {str(e)}"
        raise HTTPException(status_code=500, detail=error_msg)
    finally:
        if client:
            await close_client(client)
