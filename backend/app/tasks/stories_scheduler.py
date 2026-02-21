from sqlalchemy.orm import Session
from app.database import SessionLocal
from app import models
from app.utils.stories import process_story_check_task
from app.utils.logger import log_to_db
import asyncio
import logging

logger = logging.getLogger(__name__)


def process_story_check_tasks_sync():
    """
    Синхронная обертка для обработки задач проверки stories.
    Запускается планировщиком каждую минуту.
    """
    db: Session = SessionLocal()
    try:
        # Получаем все активные задачи
        active_tasks = db.query(models.StoryCheckTask).filter(
            models.StoryCheckTask.status == "active",
            models.StoryCheckTask.deleted == False
        ).all()
        
        if not active_tasks:
            logger.debug("Нет активных задач проверки stories")
            return
        
        logger.info(f"Найдено активных задач проверки stories: {len(active_tasks)}")
        
        # Обрабатываем каждую задачу
        for task in active_tasks:
            try:
                logger.info(f"Начинаем обработку задачи проверки stories ID={task.id}")
                # Запускаем асинхронную обработку
                result = asyncio.run(process_story_check_task(task, db))
                logger.info(f"Задача проверки stories ID={task.id} завершена, результат: {result}")
                
                if result.get("success"):
                    logger.info(
                        f"Задача проверки stories ID={task.id} обработана: {result.get('message', 'OK')}"
                    )
                else:
                    logger.warning(
                        f"Ошибка при обработке задачи проверки stories ID={task.id}: {result.get('message', 'Unknown error')}"
                    )
            except Exception as e:
                error_msg = f"Критическая ошибка при обработке задачи проверки stories ID={task.id}: {str(e)}"
                logger.error(error_msg, exc_info=True)
                log_to_db(error_msg, "ERROR", db)
        
    except Exception as e:
        error_msg = f"Ошибка в планировщике задач проверки stories: {str(e)}"
        logger.error(error_msg, exc_info=True)
        log_to_db(error_msg, "ERROR", db)
    finally:
        db.close()
