from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError, FloodWaitError, PhoneCodeInvalidError, PhoneCodeExpiredError, ApiIdInvalidError
from pathlib import Path
from typing import Optional, Dict, Tuple
import asyncio
import traceback
import time
from app.utils.logger import log_to_db
from app.utils.file_storage import UPLOAD_DIR

# Временное хранилище для phone_code_hash (в памяти)
# В продакшене лучше использовать Redis или БД
_auth_storage = {}
_storage_ttl = 300  # 5 минут

def _get_storage_key(api_id: int, phone_number: str) -> str:
    """Генерирует ключ для хранения данных авторизации."""
    return f"{api_id}_{phone_number}"

def _cleanup_expired():
    """Удаляет истекшие записи из хранилища."""
    current_time = time.time()
    expired_keys = [
        key for key, data in _auth_storage.items()
        if current_time - data['timestamp'] > _storage_ttl
    ]
    for key in expired_keys:
        del _auth_storage[key]

async def start_authorization(
    api_id: int,
    api_hash: str,
    phone_number: str,
    proxy_config: Optional[Dict] = None,
    db: Optional[object] = None
) -> Dict:
    """
    Начинает процесс авторизации, отправляет код подтверждения.
    
    Args:
        api_id: API ID от Telegram
        api_hash: API Hash от Telegram
        phone_number: номер телефона
        proxy_config: опциональная конфигурация прокси
        db: опциональная SQLAlchemy сессия для логирования
        
    Returns:
        dict: {
            "success": bool,
            "phone_code_hash": str | None,
            "error": str | None
        }
    """
    try:
        _cleanup_expired()
        
        log_to_db(
            f"Начало авторизации для {phone_number} с api_id={api_id}",
            "INFO",
            db
        )
        
        # Создаем временный клиент для авторизации
        # Используем уникальное имя сессии на основе timestamp
        temp_session_name = f"temp_auth_{int(time.time())}_{api_id}"
        temp_session_path = Path(temp_session_name)
        
        client = TelegramClient(
            str(temp_session_path),
            api_id,
            api_hash,
            proxy=proxy_config
        )
        
        await client.connect()
        
        # Отправляем код
        sent_code = await client.send_code_request(phone_number)
        
        # Сохраняем phone_code_hash во временное хранилище
        storage_key = _get_storage_key(api_id, phone_number)
        _auth_storage[storage_key] = {
            'phone_code_hash': sent_code.phone_code_hash,
            'client_session': str(temp_session_path),
            'timestamp': time.time()
        }
        
        log_to_db(
            f"Код подтверждения отправлен для {phone_number}",
            "SUCCESS",
            db
        )
        
        await client.disconnect()
        
        return {
            "success": True,
            "phone_code_hash": sent_code.phone_code_hash,
            "error": None
        }
        
    except ApiIdInvalidError as e:
        error_msg = "Неверная комбинация API ID и API Hash. Проверьте правильность введенных данных на https://my.telegram.org/apps"
        log_to_db(f"ApiIdInvalidError для {phone_number}: {str(e)}", "ERROR", db)
        return {
            "success": False,
            "phone_code_hash": None,
            "error": error_msg
        }
    except FloodWaitError as e:
        error_msg = f"Слишком много запросов. Нужно подождать {e.seconds} секунд"
        log_to_db(error_msg, "WARNING", db)
        return {
            "success": False,
            "phone_code_hash": None,
            "error": error_msg
        }
    except Exception as e:
        error_type = type(e).__name__
        error_msg = f"Ошибка при отправке кода: {str(e)}"
        if "api_id" in str(e).lower() or "api_hash" in str(e).lower() or "invalid" in str(e).lower():
            error_msg = "Неверная комбинация API ID и API Hash. Проверьте правильность введенных данных на https://my.telegram.org/apps"
        log_to_db(f"{error_type} для {phone_number}: {error_msg}\n{traceback.format_exc()}", "ERROR", db)
        return {
            "success": False,
            "phone_code_hash": None,
            "error": error_msg
        }

async def sign_in(
    api_id: int,
    api_hash: str,
    phone_number: str,
    phone_code: str,
    phone_code_hash: str,
    proxy_config: Optional[Dict] = None,
    password: Optional[str] = None,
    db: Optional[object] = None
) -> Tuple[Optional[TelegramClient], Optional[str], Optional[str]]:
    """
    Завершает авторизацию с кодом подтверждения.
    
    Args:
        api_id: API ID от Telegram
        api_hash: API Hash от Telegram
        phone_number: номер телефона
        phone_code: код подтверждения
        phone_code_hash: hash кода из start_authorization
        proxy_config: опциональная конфигурация прокси
        password: опциональный пароль 2FA
        db: опциональная SQLAlchemy сессия для логирования
        
    Returns:
        Tuple[TelegramClient | None, str | None, str | None]:
            (client, session_file_path, error)
    """
    try:
        storage_key = _get_storage_key(api_id, phone_number)
        
        # Проверяем, есть ли сохраненные данные
        if storage_key not in _auth_storage:
            error_msg = "Данные авторизации истекли или не найдены. Начните процесс заново."
            log_to_db(error_msg, "ERROR", db)
            return None, None, error_msg
        
        auth_data = _auth_storage[storage_key]
        
        # Проверяем TTL
        if time.time() - auth_data['timestamp'] > _storage_ttl:
            del _auth_storage[storage_key]
            error_msg = "Время ожидания истекло. Начните процесс заново."
            log_to_db(error_msg, "ERROR", db)
            return None, None, error_msg
        
        # Используем сохраненный phone_code_hash
        stored_hash = auth_data['phone_code_hash']
        if phone_code_hash != stored_hash:
            log_to_db(
                f"Используется сохраненный phone_code_hash вместо переданного",
                "WARNING",
                db
            )
        
        # Создаем клиент с тем же именем сессии
        temp_session_path = Path(auth_data['client_session'])
        client = TelegramClient(
            str(temp_session_path),
            api_id,
            api_hash,
            proxy=proxy_config
        )
        
        await client.connect()
        
        try:
            # Пытаемся войти с кодом
            if password:
                # Если есть пароль, значит это повторная попытка после SessionPasswordNeededError
                await client.sign_in(password=password)
            else:
                await client.sign_in(phone_number, phone_code, phone_code_hash=stored_hash)
            
            log_to_db(
                f"Успешная авторизация для {phone_number}",
                "SUCCESS",
                db
            )
            
            # Проверяем, что авторизация прошла
            if not await client.is_user_authorized():
                error_msg = "Авторизация не завершена"
                log_to_db(error_msg, "ERROR", db)
                await client.disconnect()
                return None, None, error_msg
            
            # Возвращаем клиент и путь к сессии
            session_file_path = str(temp_session_path.with_suffix('.session'))
            return client, session_file_path, None
            
        except SessionPasswordNeededError:
            # Требуется пароль 2FA
            error_msg = "Требуется пароль 2FA"
            log_to_db(error_msg, "WARNING", db)
            await client.disconnect()
            return None, None, "PASSWORD_REQUIRED"
            
        except PhoneCodeInvalidError:
            error_msg = "Неверный код подтверждения"
            log_to_db(error_msg, "ERROR", db)
            await client.disconnect()
            return None, None, error_msg
            
        except PhoneCodeExpiredError:
            error_msg = "Код подтверждения истек. Запросите новый код."
            log_to_db(error_msg, "ERROR", db)
            await client.disconnect()
            # Удаляем данные авторизации
            if storage_key in _auth_storage:
                del _auth_storage[storage_key]
            return None, None, error_msg
            
    except Exception as e:
        error_type = type(e).__name__
        error_msg = f"Ошибка при авторизации: {str(e)}"
        
        # Улучшаем сообщения об ошибках
        if "phone_code" in str(e).lower() or "code" in str(e).lower():
            if "invalid" in str(e).lower():
                error_msg = "Неверный код подтверждения. Проверьте правильность введенного кода."
            elif "expired" in str(e).lower():
                error_msg = "Код подтверждения истек. Запросите новый код."
        
        log_to_db(f"{error_type} при авторизации {phone_number}: {error_msg}\n{traceback.format_exc()}", "ERROR", db)
        return None, None, error_msg

async def save_session_file_from_client(
    client: TelegramClient,
    session_file_path: str,
    account_id: int,
    db: Optional[object] = None
) -> str:
    """
    Сохраняет сессию из клиента в файл.
    
    Args:
        client: авторизованный TelegramClient
        session_file_path: путь к временному файлу сессии
        account_id: ID аккаунта
        db: опциональная SQLAlchemy сессия для логирования
        
    Returns:
        str: путь к сохраненному файлу сессии
    """
    try:
        # Сохраняем сессию (если метод доступен и синхронный)
        try:
            if hasattr(client.session, 'save'):
                save_result = client.session.save()
                # Если save() возвращает awaitable, ждем его
                if hasattr(save_result, '__await__'):
                    await save_result
        except Exception as e:
            log_to_db(f"Не удалось вызвать session.save(): {e}", "WARNING", db)
        
        # Используем переданный путь к сессии
        session_path = Path(session_file_path)
        
        # Если путь не абсолютный, делаем его абсолютным
        if not session_path.is_absolute():
            session_path = Path.cwd() / session_path
        
        # Проверяем наличие файла .session
        if not session_path.exists():
            # Пробуем с расширением .session
            session_path = session_path.with_suffix('.session')
        
        if not session_path.exists():
            raise FileNotFoundError(f"Файл сессии не найден: {session_path}")
        
        # Читаем содержимое файла
        with open(session_path, 'rb') as f:
            session_content = f.read()
        
        # Генерируем имя файла
        import time
        timestamp = int(time.time())
        filename = f"{account_id}_{timestamp}.session"
        
        # Сохраняем в uploads/sessions
        file_path = UPLOAD_DIR / filename
        with open(file_path, 'wb') as f:
            f.write(session_content)
        
        # Удаляем временный файл
        try:
            if session_path.exists():
                session_path.unlink()
            # Также удаляем .session-journal если есть
            journal_path = session_path.with_suffix('.session-journal')
            if journal_path.exists():
                journal_path.unlink()
        except Exception as e:
            log_to_db(f"Не удалось удалить временный файл: {e}", "WARNING", db)
        
        log_to_db(
            f"Сессия сохранена для аккаунта {account_id}: {file_path}",
            "SUCCESS",
            db
        )
        
        return str(file_path)
        
    except Exception as e:
        error_msg = f"Ошибка при сохранении сессии: {str(e)}\n{traceback.format_exc()}"
        log_to_db(error_msg, "ERROR", db)
        raise

def cleanup_auth_storage():
    """Очищает истекшие записи из хранилища авторизации."""
    _cleanup_expired()
