import os
import subprocess
import zipfile
import tempfile
import shutil
from pathlib import Path
from typing import List, Tuple, Optional
from datetime import datetime
import json
from urllib.parse import urlparse
from sqlalchemy import text

from app.database import DATABASE_URL
from app.utils.file_storage import UPLOAD_DIR, AVATAR_DIR


def parse_database_url(url: str) -> dict:
    """Парсит DATABASE_URL и возвращает компоненты."""
    parsed = urlparse(url)
    return {
        "host": parsed.hostname or "postgres",
        "port": parsed.port or 5432,
        "user": parsed.username or "admin",
        "password": parsed.password or "admin123",
        "database": parsed.path.lstrip("/") or "telegram_admin"
    }


def create_db_dump(output_path: Path) -> bool:
    """
    Создает SQL дамп БД, исключая таблицу logs.
    
    Args:
        output_path: путь к файлу для сохранения дампа
        
    Returns:
        bool: True если успешно, False в случае ошибки
    """
    try:
        db_config = parse_database_url(DATABASE_URL)
        
        # Команда pg_dump с исключением таблицы logs
        cmd = [
            "pg_dump",
            "-h", db_config["host"],
            "-p", str(db_config["port"]),
            "-U", db_config["user"],
            "-d", db_config["database"],
            "--no-owner",  # Не включать команды OWNER
            "--no-acl",    # Не включать команды ACL
            "--exclude-table=logs",  # Исключить таблицу logs
            "-F", "p",     # Plain text format
        ]
        
        # Устанавливаем пароль через переменную окружения
        env = os.environ.copy()
        env["PGPASSWORD"] = db_config["password"]
        
        with open(output_path, "w", encoding="utf-8") as f:
            result = subprocess.run(
                cmd,
                stdout=f,
                stderr=subprocess.PIPE,
                env=env,
                text=True
            )
        
        if result.returncode != 0:
            print(f"Ошибка при создании дампа: {result.stderr}")
            return False
        
        return True
    except Exception as e:
        print(f"Исключение при создании дампа: {e}")
        return False


def restore_db_dump(dump_path: Path) -> bool:
    """
    Восстанавливает БД из SQL дампа.
    
    Args:
        dump_path: путь к файлу дампа
        
    Returns:
        bool: True если успешно, False в случае ошибки
    """
    try:
        db_config = parse_database_url(DATABASE_URL)
        
        # Команда psql для восстановления
        cmd = [
            "psql",
            "-h", db_config["host"],
            "-p", str(db_config["port"]),
            "-U", db_config["user"],
            "-d", db_config["database"],
            "-f", str(dump_path),
        ]
        
        # Устанавливаем пароль через переменную окружения
        env = os.environ.copy()
        env["PGPASSWORD"] = db_config["password"]
        
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            text=True
        )
        
        if result.returncode != 0:
            print(f"Ошибка при восстановлении дампа: {result.stderr}")
            return False
        
        return True
    except Exception as e:
        print(f"Исключение при восстановлении дампа: {e}")
        return False


def truncate_all_tables_except_logs(db_session) -> bool:
    """
    Очищает все таблицы БД кроме logs.
    
    Args:
        db_session: SQLAlchemy session
        
    Returns:
        bool: True если успешно
    """
    try:
        # Список всех таблиц кроме logs
        tables_to_truncate = [
            "invitation_attempts",
            "inviting_task_accounts",
            "inviting_tasks",
            "potential_subscriber_chats",
            "potential_subscribers",
            "source_chats",
            "channel_admins",  # Добавлена таблица channel_admins
            "channel_users",
            "channels",
            "accounts",
            "proxies"
        ]
        
        # Отключаем проверку внешних ключей временно
        db_session.execute(text("SET session_replication_role = 'replica';"))
        
        for table in tables_to_truncate:
            db_session.execute(text(f"TRUNCATE TABLE {table} CASCADE;"))
        
        # Включаем обратно
        db_session.execute(text("SET session_replication_role = 'origin';"))
        
        db_session.commit()
        return True
    except Exception as e:
        db_session.rollback()
        print(f"Ошибка при очистке таблиц: {e}")
        return False


def get_all_session_files() -> List[Tuple[str, Path]]:
    """
    Собирает все session файлы из uploads/sessions/.
    
    Returns:
        List[Tuple[str, Path]]: список кортежей (имя_файла, путь)
    """
    session_files = []
    if UPLOAD_DIR.exists():
        for file_path in UPLOAD_DIR.glob("*.session"):
            session_files.append((file_path.name, file_path))
    return session_files


def get_all_avatar_files() -> List[Tuple[str, Path]]:
    """
    Собирает все файлы аватарок из uploads/avatars/.
    
    Returns:
        List[Tuple[str, Path]]: список кортежей (имя_файла, путь)
    """
    avatar_files = []
    if AVATAR_DIR.exists():
        # Поддерживаемые форматы аватарок
        for ext in ["*.jpg", "*.jpeg", "*.png", "*.webp"]:
            for file_path in AVATAR_DIR.glob(ext):
                avatar_files.append((file_path.name, file_path))
    return avatar_files


def copy_session_files(source_dir: Path, target_dir: Path) -> bool:
    """
    Копирует session файлы из source_dir в target_dir.
    
    Args:
        source_dir: исходная директория
        target_dir: целевая директория
        
    Returns:
        bool: True если успешно
    """
    try:
        target_dir.mkdir(parents=True, exist_ok=True)
        
        sessions_source = source_dir / "sessions"
        if not sessions_source.exists():
            return True  # Нет файлов для копирования
        
        for file_path in sessions_source.glob("*.session"):
            shutil.copy2(file_path, target_dir / file_path.name)
        
        return True
    except Exception as e:
        print(f"Ошибка при копировании session файлов: {e}")
        return False


def copy_avatar_files(source_dir: Path, target_dir: Path) -> bool:
    """
    Копирует файлы аватарок из source_dir в target_dir.
    
    Args:
        source_dir: исходная директория
        target_dir: целевая директория
        
    Returns:
        bool: True если успешно
    """
    try:
        target_dir.mkdir(parents=True, exist_ok=True)
        
        avatars_source = source_dir / "avatars"
        if not avatars_source.exists():
            return True  # Нет файлов для копирования
        
        # Поддерживаемые форматы аватарок
        for ext in ["*.jpg", "*.jpeg", "*.png", "*.webp"]:
            for file_path in avatars_source.glob(ext):
                shutil.copy2(file_path, target_dir / file_path.name)
        
        return True
    except Exception as e:
        print(f"Ошибка при копировании файлов аватарок: {e}")
        return False


def create_backup_archive(output_path: Path) -> bool:
    """
    Создает ZIP архив с дампом БД и session файлами.
    
    Args:
        output_path: путь к файлу архива
        
    Returns:
        bool: True если успешно
    """
    try:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            
            # Создаем дамп БД
            dump_path = temp_path / "dump.sql"
            if not create_db_dump(dump_path):
                return False
            
            # Собираем session файлы
            sessions_dir = temp_path / "sessions"
            sessions_dir.mkdir()
            session_files = get_all_session_files()
            for filename, file_path in session_files:
                shutil.copy2(file_path, sessions_dir / filename)
            
            # Собираем файлы аватарок
            avatars_dir = temp_path / "avatars"
            avatars_dir.mkdir()
            avatar_files = get_all_avatar_files()
            for filename, file_path in avatar_files:
                shutil.copy2(file_path, avatars_dir / filename)
            
            # Создаем метаданные
            metadata = {
                "version": "1.0",
                "export_date": datetime.now().isoformat(),
                "session_files_count": len(session_files),
                "avatar_files_count": len(avatar_files)
            }
            metadata_path = temp_path / "metadata.json"
            with open(metadata_path, "w", encoding="utf-8") as f:
                json.dump(metadata, f, indent=2, ensure_ascii=False)
            
            # Создаем ZIP архив
            with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zipf:
                zipf.write(dump_path, "dump.sql")
                zipf.write(metadata_path, "metadata.json")
                for filename, file_path in session_files:
                    zipf.write(sessions_dir / filename, f"sessions/{filename}")
                for filename, file_path in avatar_files:
                    zipf.write(avatars_dir / filename, f"avatars/{filename}")
            
            return True
    except Exception as e:
        print(f"Ошибка при создании архива: {e}")
        return False


def extract_backup_archive(archive_path: Path, output_dir: Path) -> bool:
    """
    Распаковывает архив бэкапа.
    
    Args:
        archive_path: путь к архиву
        output_dir: директория для распаковки
        
    Returns:
        bool: True если успешно
    """
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
        
        with zipfile.ZipFile(archive_path, "r") as zipf:
            zipf.extractall(output_dir)
        
        return True
    except Exception as e:
        print(f"Ошибка при распаковке архива: {e}")
        return False
