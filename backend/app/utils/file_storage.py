import os
import shutil
from pathlib import Path
from typing import Optional

UPLOAD_DIR = Path("uploads/sessions")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

AVATAR_DIR = Path("uploads/avatars")
AVATAR_DIR.mkdir(parents=True, exist_ok=True)

def save_session_file(file_content: bytes, account_id: int, original_filename: str) -> str:
    """
    Сохраняет файл сессии и возвращает путь к файлу.
    
    Args:
        file_content: содержимое файла в байтах
        account_id: ID аккаунта
        original_filename: оригинальное имя файла
        
    Returns:
        str: путь к сохраненному файлу относительно корня проекта
    """
    # Генерируем уникальное имя файла
    import time
    timestamp = int(time.time())
    file_extension = Path(original_filename).suffix or '.session'
    filename = f"{account_id}_{timestamp}{file_extension}"
    
    file_path = UPLOAD_DIR / filename
    
    # Сохраняем файл
    with open(file_path, 'wb') as f:
        f.write(file_content)
    
    # Возвращаем путь как строку
    return str(file_path)

def delete_session_file(file_path: Optional[str]) -> bool:
    """
    Удаляет файл сессии.
    
    Args:
        file_path: путь к файлу
        
    Returns:
        bool: True если файл удален, False если файла не было
    """
    if not file_path:
        return False
    
    try:
        file_path_obj = Path(file_path)
        if file_path_obj.exists():
            file_path_obj.unlink()
            return True
    except Exception as e:
        print(f"Ошибка при удалении файла {file_path}: {e}")
    
    return False

def get_session_file_path(file_path: Optional[str]) -> Optional[Path]:
    """
    Возвращает Path объект для файла сессии, если он существует.
    
    Args:
        file_path: путь к файлу
    
    Returns:
        Path или None
    """
    if not file_path:
        return None
    
    file_path_obj = Path(file_path)
    if file_path_obj.exists():
        return file_path_obj
    
    return None

def save_avatar_file(photo_bytes: bytes, account_id: int) -> str:
    """
    Сохраняет файл аватарки и возвращает путь к файлу.
    
    Args:
        photo_bytes: содержимое файла в байтах
        account_id: ID аккаунта
        
    Returns:
        str: путь к сохраненному файлу относительно корня проекта
    """
    # Генерируем уникальное имя файла
    import time
    timestamp = int(time.time())
    filename = f"{account_id}_{timestamp}.jpg"
    
    file_path = AVATAR_DIR / filename
    
    # Сохраняем файл
    with open(file_path, 'wb') as f:
        f.write(photo_bytes)
    
    # Возвращаем путь как строку
    return str(file_path)

def delete_avatar_file(file_path: Optional[str]) -> bool:
    """
    Удаляет файл аватарки.
    
    Args:
        file_path: путь к файлу
        
    Returns:
        bool: True если файл удален, False если файла не было
    """
    if not file_path:
        return False
    
    try:
        file_path_obj = Path(file_path)
        if file_path_obj.exists():
            file_path_obj.unlink()
            return True
    except Exception as e:
        print(f"Ошибка при удалении файла аватарки {file_path}: {e}")
    
    return False

def get_avatar_file_path(file_path: Optional[str]) -> Optional[Path]:
    """
    Возвращает Path объект для файла аватарки, если он существует.
    
    Args:
        file_path: путь к файлу
        
    Returns:
        Path или None
    """
    if not file_path:
        return None
    
    # Пробуем относительный путь
    file_path_obj = Path(file_path)
    if file_path_obj.exists():
        return file_path_obj
    
    # Пробуем абсолютный путь относительно рабочей директории
    if not file_path_obj.is_absolute():
        # Если путь относительный, пробуем найти его относительно AVATAR_DIR
        avatar_path = AVATAR_DIR / file_path_obj.name
        if avatar_path.exists():
            return avatar_path
        # Или пробуем сам путь относительно корня проекта
        root_path = Path(file_path)
        if root_path.exists():
            return root_path
    
    return None
