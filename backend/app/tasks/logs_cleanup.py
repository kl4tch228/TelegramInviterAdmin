from sqlalchemy.orm import Session
from app.database import SessionLocal
from app import models
from datetime import datetime, timedelta, timezone
import logging

logger = logging.getLogger(__name__)

def cleanup_old_logs():
    """
    Очищает логи старше 3 дней.
    Удаляет обычные логи, логи инвайтинга и логи сторизов.
    Запускается планировщиком каждый час.
    """
    db: Session = SessionLocal()
    try:
        # Вычисляем дату 3 дня назад
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=3)
        
        # Удаляем все логи старше 3 дней
        deleted_count = db.query(models.Log).filter(
            models.Log.created_at < cutoff_date
        ).delete()
        
        db.commit()
        
        if deleted_count > 0:
            logger.info(f"Очищено логов старше 3 дней: {deleted_count}")
        else:
            logger.debug("Нет логов для очистки")
            
    except Exception as e:
        logger.error(f"Ошибка при очистке логов: {e}")
        db.rollback()
    finally:
        db.close()
