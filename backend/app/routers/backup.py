import tempfile
import shutil
from pathlib import Path
from fastapi import APIRouter, HTTPException, UploadFile, File, Depends, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from typing import Optional

from app import database
from app.utils.backup import (
    create_backup_archive,
    extract_backup_archive,
    restore_db_dump,
    copy_session_files,
    copy_avatar_files,
    truncate_all_tables_except_logs
)
from app.utils.file_storage import UPLOAD_DIR, AVATAR_DIR
from app.utils.logger import log_to_db
from datetime import datetime

router = APIRouter()


def cleanup_file(file_path: Path):
    """Удаляет временный файл после отправки."""
    try:
        if file_path.exists():
            file_path.unlink()
    except Exception:
        pass  # Игнорируем ошибки при удалении


@router.get("/export")
def export_backup(background_tasks: BackgroundTasks, db: Session = Depends(database.get_db)):
    """
    Создает и возвращает архив с дампом БД и session файлами.
    """
    try:
        # Создаем временный файл для архива
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        archive_name = f"backup_{timestamp}.zip"
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=".zip") as tmp_file:
            archive_path = Path(tmp_file.name)
        
        # Создаем архив
        if not create_backup_archive(archive_path):
            # Удаляем файл при ошибке
            if archive_path.exists():
                archive_path.unlink()
            raise HTTPException(status_code=500, detail="Ошибка при создании архива")
        
        log_to_db(f"Создан бэкап: {archive_name}", "SUCCESS", db)
        
        # Добавляем задачу на удаление файла после отправки
        background_tasks.add_task(cleanup_file, archive_path)
        
        # Возвращаем файл для скачивания
        return FileResponse(
            path=str(archive_path),
            filename=archive_name,
            media_type="application/zip"
        )
    except HTTPException:
        raise
    except Exception as e:
        log_to_db(f"Ошибка при экспорте бэкапа: {str(e)}", "ERROR", db)
        raise HTTPException(status_code=500, detail=f"Ошибка при экспорте: {str(e)}")


@router.post("/import")
async def import_backup(
    file: UploadFile = File(...),
    db: Session = Depends(database.get_db)
):
    """
    Импортирует данные из архива бэкапа.
    ВНИМАНИЕ: Полностью заменяет все данные в БД (кроме логов).
    """
    try:
        # Валидация файла
        if not file.filename.endswith(".zip"):
            raise HTTPException(status_code=400, detail="Файл должен быть ZIP архивом")
        
        # Ограничение размера (например, 500 MB)
        MAX_FILE_SIZE = 500 * 1024 * 1024
        file_content = await file.read()
        if len(file_content) > MAX_FILE_SIZE:
            raise HTTPException(status_code=400, detail="Размер файла превышает 500 MB")
        
        # Сохраняем загруженный файл во временную директорию
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            archive_path = temp_path / file.filename
            
            with open(archive_path, "wb") as f:
                f.write(file_content)
            
            # Распаковываем архив
            extract_dir = temp_path / "extracted"
            if not extract_backup_archive(archive_path, extract_dir):
                raise HTTPException(status_code=400, detail="Ошибка при распаковке архива")
            
            # Проверяем наличие dump.sql
            dump_path = extract_dir / "dump.sql"
            if not dump_path.exists():
                raise HTTPException(status_code=400, detail="В архиве отсутствует dump.sql")
            
            log_to_db("Начало импорта бэкапа", "INFO", db)
            
            # Очищаем БД (кроме logs)
            if not truncate_all_tables_except_logs(db):
                raise HTTPException(status_code=500, detail="Ошибка при очистке БД")
            
            log_to_db("БД очищена (кроме логов)", "INFO", db)
            
            # Восстанавливаем дамп
            if not restore_db_dump(dump_path):
                raise HTTPException(status_code=500, detail="Ошибка при восстановлении дампа БД")
            
            log_to_db("Данные БД восстановлены из дампа", "INFO", db)
            
            # Копируем session файлы
            if not copy_session_files(extract_dir, UPLOAD_DIR):
                raise HTTPException(status_code=500, detail="Ошибка при копировании session файлов")
            
            log_to_db("Session файлы скопированы", "INFO", db)
            
            # Копируем файлы аватарок
            if not copy_avatar_files(extract_dir, AVATAR_DIR):
                raise HTTPException(status_code=500, detail="Ошибка при копировании файлов аватарок")
            
            log_to_db("Файлы аватарок скопированы", "INFO", db)
            
            # Обновляем пути к session файлам и аватаркам в БД
            from app import models
            accounts = db.query(models.Account).all()
            session_updated = 0
            avatar_updated = 0
            
            for account in accounts:
                # Обновляем путь к session файлу
                if account.session_file_path:
                    old_path = Path(account.session_file_path)
                    filename = old_path.name
                    new_path = UPLOAD_DIR / filename
                    if new_path.exists():
                        account.session_file_path = str(new_path)
                        session_updated += 1
                
                # Обновляем путь к аватарке
                if account.avatar_file_path:
                    old_path = Path(account.avatar_file_path)
                    filename = old_path.name
                    new_path = AVATAR_DIR / filename
                    if new_path.exists():
                        account.avatar_file_path = str(new_path)
                        avatar_updated += 1
            
            db.commit()
            log_to_db(
                f"Импорт бэкапа завершен успешно. Обновлено {session_updated} путей к session файлам, {avatar_updated} путей к аватаркам",
                "SUCCESS",
                db
            )
            
            return {
                "message": "Импорт завершен успешно",
                "session_files_updated": session_updated,
                "avatar_files_updated": avatar_updated
            }
    
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        log_to_db(f"Ошибка при импорте бэкапа: {str(e)}", "ERROR", db)
        raise HTTPException(status_code=500, detail=f"Ошибка при импорте: {str(e)}")
