from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app import models
from app.services.channel_sync import sync_channel_users_sync
from app.tasks.inviting_scheduler import process_inviting_tasks_sync
from app.tasks.stories_scheduler import process_story_check_tasks_sync
from app.tasks.logs_cleanup import cleanup_old_logs
from app.config import SYNC_INTERVAL_SECONDS
from app.utils.potential_subscribers import normalize_chat_link
import logging

logger = logging.getLogger(__name__)

scheduler = BackgroundScheduler()

def sync_channel_task():
    """
    Периодическая задача для синхронизации пользователей каналов из БД.
    """
    db: Session = SessionLocal()
    try:
        account = db.query(models.Account).filter(
            models.Account.deleted == False,
            models.Account.session_file_path.isnot(None)
        ).first()
        
        if not account:
            logger.warning("Нет доступных аккаунтов для синхронизации")
            return

        channels = db.query(models.Channel).filter(models.Channel.deleted == False).all()
        if not channels:
            logger.warning("Нет каналов для синхронизации")
            return

        for channel in channels:
            channel_username = normalize_chat_link(channel.link)
            if not channel_username:
                logger.warning(f"Канал ID={channel.id}: не удалось извлечь username из link={channel.link!r}")
                continue
            logger.info(f"Запуск синхронизации канала {channel_username} (ID={channel.id}) с аккаунтом {account.id}")
            result = sync_channel_users_sync(account.id, channel_username, db, channel_id=channel.id)
            if result["success"]:
                logger.info(
                    f"Синхронизация канала {channel_username}: добавлено {result['added']}, "
                    f"отписалось {result['unsubscribed']}"
                )
            else:
                logger.error(f"Ошибка синхронизации канала {channel_username}: {', '.join(result['errors'])}")
    except Exception as e:
        logger.error(f"Ошибка в задаче синхронизации: {e}")
    finally:
        db.close()

def start_scheduler():
    """
    Запускает планировщик задач.
    """
    scheduler.add_job(
        sync_channel_task,
        trigger=IntervalTrigger(seconds=SYNC_INTERVAL_SECONDS),
        id='sync_channel_users',
        name='Синхронизация пользователей канала',
        replace_existing=True
    )
    # Задача инвайтинга - каждую минуту
    scheduler.add_job(
        process_inviting_tasks_sync,
        trigger=IntervalTrigger(minutes=1),
        id='process_inviting_tasks',
        name='Обработка задач инвайтинга',
        replace_existing=True
    )
    # Задача проверки stories - каждую минуту
    scheduler.add_job(
        process_story_check_tasks_sync,
        trigger=IntervalTrigger(minutes=1),
        id='process_story_check_tasks',
        name='Обработка задач проверки stories',
        replace_existing=True
    )
    # Очистка логов старше 3 дней - каждый час
    scheduler.add_job(
        cleanup_old_logs,
        trigger=IntervalTrigger(hours=1),
        id='cleanup_old_logs',
        name='Очистка логов старше 3 дней',
        replace_existing=True
    )
    scheduler.start()
    logger.info(f"Планировщик запущен. Интервал синхронизации: {SYNC_INTERVAL_SECONDS} секунд, интервал инвайтинга: 1 минута, интервал проверки stories: 1 минута, очистка логов: каждый час")

def stop_scheduler():
    """
    Останавливает планировщик задач.
    """
    scheduler.shutdown()
    logger.info("Планировщик остановлен")
