from sqlalchemy.orm import Session
from app.database import SessionLocal
from app import models
from app.utils.inviting import process_inviting_task
from app.utils.logger import log_to_db
import asyncio
import logging

logger = logging.getLogger(__name__)


def process_inviting_tasks_sync():
    """
    Синхронная обертка для обработки задач инвайтинга.
    Запускается планировщиком каждую минуту.
    """
    db: Session = SessionLocal()
    try:
        # Получаем все активные задачи
        active_tasks = db.query(models.InvitingTask).filter(
            models.InvitingTask.status == "active",
            models.InvitingTask.deleted == False
        ).all()
        
        if not active_tasks:
            logger.debug("Нет активных задач инвайтинга")
            return
        
        logger.info(f"Найдено активных задач инвайтинга: {len(active_tasks)}")
        
        # Обрабатываем каждую задачу
        for task in active_tasks:
            try:
                logger.info(f"Начинаем обработку задачи ID={task.id}")
                # Запускаем асинхронную обработку
                result = asyncio.run(process_inviting_task(task, db))
                logger.info(f"Задача ID={task.id} завершена, результат: {result}")
                
                if result.get("success"):
                    logger.info(
                        f"Задача ID={task.id} обработана: {result.get('message', 'OK')}"
                    )
                else:
                    logger.warning(
                        f"Ошибка при обработке задачи ID={task.id}: {result.get('message', 'Unknown error')}"
                    )
            except Exception as e:
                error_msg = f"Критическая ошибка при обработке задачи ID={task.id}: {str(e)}"
                logger.error(error_msg, exc_info=True)
                log_to_db(error_msg, "ERROR", db)
        
    except Exception as e:
        error_msg = f"Ошибка в планировщике задач инвайтинга: {str(e)}"
        logger.error(error_msg, exc_info=True)
        log_to_db(error_msg, "ERROR", db)
    finally:
        db.close()
