from sqlalchemy.orm import Session
from app import models
from app.database import SessionLocal
from typing import Optional

# Хардкод типов логов
LOG_TYPES = ["INFO", "WARNING", "ERROR", "SUCCESS"]

def log_to_db(text: str, log_type: str = "INFO", db: Optional[Session] = None):
    """
    Записывает лог в базу данных.
    
    Args:
        text: Текст лога
        log_type: Тип лога (INFO, WARNING, ERROR, SUCCESS)
        db: SQLAlchemy session. Если не указана, создается новая.
    """
    if log_type not in LOG_TYPES:
        log_type = "INFO"
    
    # Если сессия не передана, создаем новую
    should_close = False
    if db is None:
        db = SessionLocal()
        should_close = True
    
    try:
        db_log = models.Log(text=text, log_type=log_type)
        db.add(db_log)
        db.commit()
        db.refresh(db_log)
    except Exception as e:
        db.rollback()
        # В случае ошибки логирования не падаем, просто выводим в консоль
        print(f"Ошибка при записи лога в БД: {e}")
    finally:
        if should_close:
            db.close()

def log_to_db_with_task(text: str, task_id: Optional[int], log_type: str = "INFO", db: Optional[Session] = None, task_type: Optional[str] = None):
    """
    Записывает лог в базу данных с привязкой к задаче.
    
    Args:
        text: Текст лога
        task_id: ID задачи (опционально)
        log_type: Тип лога (INFO, WARNING, ERROR, SUCCESS)
        db: SQLAlchemy session. Если не указана, создается новая.
        task_type: Тип задачи ('inviting' или 'story_check'). Если не указан, определяется автоматически по task_id.
    """
    if log_type not in LOG_TYPES:
        log_type = "INFO"
    
    # Если сессия не передана, создаем новую
    should_close = False
    if db is None:
        db = SessionLocal()
        should_close = True
    
    try:
        # Если task_type не указан, пытаемся определить автоматически
        if task_id is not None and task_type is None:
            # Проверяем, существует ли задача в inviting_tasks
            inviting_task = db.query(models.InvitingTask).filter(models.InvitingTask.id == task_id).first()
            if inviting_task:
                task_type = "inviting"
            else:
                # Проверяем, существует ли задача в story_check_tasks
                story_task = db.query(models.StoryCheckTask).filter(models.StoryCheckTask.id == task_id).first()
                if story_task:
                    task_type = "story_check"
        
        db_log = models.Log(text=text, log_type=log_type, task_id=task_id, task_type=task_type)
        db.add(db_log)
        db.commit()
        db.refresh(db_log)
    except Exception as e:
        db.rollback()
        # В случае ошибки логирования не падаем, просто выводим в консоль
        print(f"Ошибка при записи лога в БД: {e}")
    finally:
        if should_close:
            db.close()
