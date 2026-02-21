from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, and_
from typing import List, Optional
from datetime import datetime, timedelta, timezone
from app import database, models, schemas
from app.utils.logger import log_to_db_with_task

router = APIRouter()


@router.get("/tasks", response_model=List[schemas.InvitingTask])
def read_inviting_tasks(
    deleted: bool = False,
    db: Session = Depends(database.get_db)
):
    """Получает список задач инвайтинга."""
    tasks = db.query(models.InvitingTask).filter(
        models.InvitingTask.deleted == deleted
    ).options(
        # Загружаем связанные данные
        joinedload(models.InvitingTask.channel),
        joinedload(models.InvitingTask.accounts)
    ).all()
    return tasks


@router.get("/tasks/{task_id}", response_model=schemas.InvitingTask)
def read_inviting_task(
    task_id: int,
    db: Session = Depends(database.get_db)
):
    """Получает задачу инвайтинга по ID."""
    task = db.query(models.InvitingTask).filter(
        models.InvitingTask.id == task_id
    ).options(
        joinedload(models.InvitingTask.channel),
        joinedload(models.InvitingTask.accounts)
    ).first()
    
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    return task


@router.post("/tasks", response_model=schemas.InvitingTask)
def create_inviting_task(
    task: schemas.InvitingTaskCreate,
    db: Session = Depends(database.get_db)
):
    """Создает новую задачу инвайтинга."""
    # Проверяем, что канал существует
    channel = db.query(models.Channel).filter(
        models.Channel.id == task.channel_id,
        models.Channel.deleted == False
    ).first()
    
    if not channel:
        raise HTTPException(status_code=404, detail="Канал не найден")
    
    # Проверяем, что все аккаунты существуют
    accounts = db.query(models.Account).filter(
        models.Account.id.in_(task.account_ids),
        models.Account.deleted == False
    ).all()
    
    if len(accounts) != len(task.account_ids):
        raise HTTPException(status_code=400, detail="Один или несколько аккаунтов не найдены")
    
    # Создаем задачу
    db_task = models.InvitingTask(
        channel_id=task.channel_id,
        pause_minutes=task.pause_minutes,
        max_invites_per_day=task.max_invites_per_day,
        status="paused"  # По умолчанию задача на паузе
    )
    db.add(db_task)
    db.flush()  # Получаем ID задачи
    
    # Создаем связи с аккаунтами
    for account_id in task.account_ids:
        task_account = models.InvitingTaskAccount(
            task_id=db_task.id,
            account_id=account_id
        )
        db.add(task_account)
    
    db.commit()
    db.refresh(db_task)
    
    # Загружаем связанные данные
    db_task = db.query(models.InvitingTask).filter(
        models.InvitingTask.id == db_task.id
    ).options(
        joinedload(models.InvitingTask.channel),
        joinedload(models.InvitingTask.accounts)
    ).first()
    
    return db_task


@router.put("/tasks/{task_id}", response_model=schemas.InvitingTask)
def update_inviting_task(
    task_id: int,
    task_update: schemas.InvitingTaskUpdate,
    db: Session = Depends(database.get_db)
):
    """Обновляет задачу инвайтинга."""
    db_task = db.query(models.InvitingTask).filter(
        models.InvitingTask.id == task_id
    ).first()
    
    if not db_task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    # Обновляем поля
    if task_update.channel_id is not None:
        # Проверяем, что канал существует
        channel = db.query(models.Channel).filter(
            models.Channel.id == task_update.channel_id,
            models.Channel.deleted == False
        ).first()
        if not channel:
            raise HTTPException(status_code=404, detail="Канал не найден")
        db_task.channel_id = task_update.channel_id
    
    if task_update.pause_minutes is not None:
        db_task.pause_minutes = task_update.pause_minutes
    
    if task_update.max_invites_per_day is not None:
        db_task.max_invites_per_day = task_update.max_invites_per_day
    
    if task_update.status is not None:
        db_task.status = task_update.status
    
    if task_update.deleted is not None:
        db_task.deleted = task_update.deleted
    
    # Обновляем аккаунты, если указаны
    if task_update.account_ids is not None:
        # Удаляем старые связи
        db.query(models.InvitingTaskAccount).filter(
            models.InvitingTaskAccount.task_id == task_id
        ).delete()
        
        # Проверяем, что все аккаунты существуют
        accounts = db.query(models.Account).filter(
            models.Account.id.in_(task_update.account_ids),
            models.Account.deleted == False
        ).all()
        
        if len(accounts) != len(task_update.account_ids):
            raise HTTPException(status_code=400, detail="Один или несколько аккаунтов не найдены")
        
        # Создаем новые связи
        for account_id in task_update.account_ids:
            task_account = models.InvitingTaskAccount(
                task_id=task_id,
                account_id=account_id
            )
            db.add(task_account)
    
    db_task.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(db_task)
    
    # Загружаем связанные данные
    db_task = db.query(models.InvitingTask).filter(
        models.InvitingTask.id == task_id
    ).options(
        joinedload(models.InvitingTask.channel),
        joinedload(models.InvitingTask.accounts)
    ).first()
    
    return db_task


@router.delete("/tasks/{task_id}", response_model=schemas.InvitingTask)
def delete_inviting_task(
    task_id: int,
    db: Session = Depends(database.get_db)
):
    """Удаляет задачу инвайтинга (мягкое удаление)."""
    db_task = db.query(models.InvitingTask).filter(
        models.InvitingTask.id == task_id
    ).first()
    
    if not db_task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    # Удаляем все логи, связанные с этой задачей
    db.query(models.Log).filter(
        models.Log.task_id == task_id,
        models.Log.task_type == "inviting"
    ).delete()
    
    db_task.deleted = True
    db_task.status = "stopped"
    db_task.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(db_task)
    
    # Загружаем связанные данные
    db_task = db.query(models.InvitingTask).filter(
        models.InvitingTask.id == task_id
    ).options(
        joinedload(models.InvitingTask.channel),
        joinedload(models.InvitingTask.accounts)
    ).first()
    
    return db_task


@router.post("/tasks/{task_id}/reset-counters")
def reset_inviting_task_counters(
    task_id: int,
    db: Session = Depends(database.get_db)
):
    """Сбрасывает счетчики приглашений для всех аккаунтов задачи."""
    db_task = db.query(models.InvitingTask).filter(
        models.InvitingTask.id == task_id
    ).first()
    
    if not db_task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    # Получаем все аккаунты задачи
    task_accounts = db.query(models.InvitingTaskAccount).filter(
        models.InvitingTaskAccount.task_id == task_id
    ).all()
    
    # Сбрасываем счетчики для всех аккаунтов
    for task_account in task_accounts:
        task_account.invites_count = 0
        task_account.first_invite_time = None
    
    # Логируем действие
    log_to_db_with_task(
        f"Сброшены счетчики приглашений для всех аккаунтов задачи (всего аккаунтов: {len(task_accounts)})",
        task_id,
        "INFO",
        db,
        task_type="inviting"
    )
    
    db.commit()
    
    return {"message": f"Счетчики сброшены для {len(task_accounts)} аккаунтов", "task_id": task_id}


@router.post("/tasks/{task_id}/start")
def start_inviting_task(
    task_id: int,
    db: Session = Depends(database.get_db)
):
    """Запускает задачу инвайтинга. Можно запускать задачи со статусом 'paused' или 'stopped'."""
    db_task = db.query(models.InvitingTask).filter(
        models.InvitingTask.id == task_id,
        models.InvitingTask.deleted == False
    ).first()
    
    if not db_task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    if db_task.status == "active":
        return {"message": "Задача уже активна"}
    
    old_status = db_task.status
    db_task.status = "active"
    db_task.updated_at = datetime.now(timezone.utc)
    db.commit()
    
    # Логируем запуск задачи
    status_text = "запущена" if old_status == "stopped" else "возобновлена"
    log_to_db_with_task(
        f"Задача ID={task_id} {status_text}. Статус изменен: {old_status} -> active",
        task_id,
        "INFO",
        db
    )
    
    return {"message": "Задача запущена", "task_id": task_id}


@router.post("/tasks/{task_id}/pause")
def pause_inviting_task(
    task_id: int,
    db: Session = Depends(database.get_db)
):
    """Ставит задачу инвайтинга на паузу."""
    db_task = db.query(models.InvitingTask).filter(
        models.InvitingTask.id == task_id,
        models.InvitingTask.deleted == False
    ).first()
    
    if not db_task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    if db_task.status == "paused":
        return {"message": "Задача уже на паузе"}
    
    old_status = db_task.status
    db_task.status = "paused"
    db_task.updated_at = datetime.now(timezone.utc)
    db.commit()
    
    # Логируем паузу задачи
    log_to_db_with_task(
        f"Задача ID={task_id} поставлена на паузу. Статус изменен: {old_status} -> paused",
        task_id,
        "INFO",
        db
    )
    
    return {"message": "Задача поставлена на паузу", "task_id": task_id}


@router.post("/tasks/{task_id}/stop")
def stop_inviting_task(
    task_id: int,
    db: Session = Depends(database.get_db)
):
    """Останавливает задачу инвайтинга."""
    db_task = db.query(models.InvitingTask).filter(
        models.InvitingTask.id == task_id,
        models.InvitingTask.deleted == False
    ).first()
    
    if not db_task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    if db_task.status == "stopped":
        return {"message": "Задача уже остановлена"}
    
    old_status = db_task.status
    db_task.status = "stopped"
    db_task.updated_at = datetime.now(timezone.utc)
    db.commit()
    
    # Логируем остановку задачи
    log_to_db_with_task(
        f"Задача ID={task_id} остановлена. Статус изменен: {old_status} -> stopped",
        task_id,
        "INFO",
        db
    )
    
    return {"message": "Задача остановлена", "task_id": task_id}


@router.get("/tasks/{task_id}/stats", response_model=schemas.InvitingTaskStats)
def get_inviting_task_stats(
    task_id: int,
    db: Session = Depends(database.get_db)
):
    """Получает статистику по задаче инвайтинга."""
    task = db.query(models.InvitingTask).filter(
        models.InvitingTask.id == task_id
    ).first()
    
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    # Рассчитываем время для статистики "сегодня" (последние 24 часа)
    now = datetime.now(timezone.utc)
    today_start = now - timedelta(hours=24)
    
    # Статистика по попыткам за всё время
    attempts = db.query(models.InvitationAttempt).filter(
        models.InvitationAttempt.task_id == task_id
    ).all()
    
    total_attempts = len(attempts)
    successful = sum(1 for a in attempts if a.status == "success")
    failed = sum(1 for a in attempts if a.status == "failed")
    skipped = sum(1 for a in attempts if a.status == "skipped")
    already_in_channel = sum(1 for a in attempts if a.status == "already_in_channel")
    no_username = sum(1 for a in attempts if a.status == "no_username")
    
    # Статистика по попыткам за сегодня (последние 24 часа)
    attempts_today = db.query(models.InvitationAttempt).filter(
        models.InvitationAttempt.task_id == task_id,
        models.InvitationAttempt.attempted_at >= today_start
    ).all()
    
    total_attempts_today = len(attempts_today)
    successful_today = sum(1 for a in attempts_today if a.status == "success")
    failed_today = sum(1 for a in attempts_today if a.status == "failed")
    skipped_today = sum(1 for a in attempts_today if a.status == "skipped")
    already_in_channel_today = sum(1 for a in attempts_today if a.status == "already_in_channel")
    no_username_today = sum(1 for a in attempts_today if a.status == "no_username")
    
    # Подсчитываем оставшихся подписчиков (тех, кого еще не приглашали)
    invited_subscriber_ids = db.query(models.InvitationAttempt.subscriber_id).filter(
        models.InvitationAttempt.channel_id == task.channel_id,
        models.InvitationAttempt.status.in_(["success", "already_in_channel"])
    ).distinct().all()
    
    invited_ids = {row[0] for row in invited_subscriber_ids}
    total_subscribers = db.query(models.PotentialSubscriber).count()
    remaining_subscribers = total_subscribers - len(invited_ids)
    
    # Статус каждого аккаунта
    task_accounts = db.query(models.InvitingTaskAccount).filter(
        models.InvitingTaskAccount.task_id == task_id
    ).all()
    
    accounts_status = []
    for task_account in task_accounts:
        # Проверяем лимит
        from app.utils.inviting import check_account_limit
        can_invite, remaining = check_account_limit(
            task_account,
            task.max_invites_per_day,
            db
        )
        
        # Считаем успешные приглашения за последние 24 часа
        if task_account.first_invite_time:
            now = datetime.now(timezone.utc)
            # Убеждаемся, что first_invite_time имеет timezone
            first_invite = task_account.first_invite_time
            if first_invite.tzinfo is None:
                first_invite = first_invite.replace(tzinfo=timezone.utc)
            time_limit = first_invite + timedelta(hours=24)
            if now < time_limit:
                successful_count = db.query(func.count(models.InvitationAttempt.id)).filter(
                    models.InvitationAttempt.task_id == task_id,
                    models.InvitationAttempt.account_id == task_account.account_id,
                    models.InvitationAttempt.status == "success",
                    models.InvitationAttempt.attempted_at >= task_account.first_invite_time
                ).scalar()
            else:
                successful_count = 0
        else:
            successful_count = 0
        
        account = db.query(models.Account).filter(
            models.Account.id == task_account.account_id
        ).first()
        
        accounts_status.append({
            "account_id": task_account.account_id,
            "account_phone": account.phone_number if account else None,
            "invites_count": successful_count,
            "max_invites": task.max_invites_per_day,
            "remaining": remaining,
            "can_invite": can_invite,
            "first_invite_time": task_account.first_invite_time.isoformat() if task_account.first_invite_time else None
        })
    
    return {
        "task_id": task_id,
        # Статистика за всё время
        "total_attempts": total_attempts,
        "successful": successful,
        "failed": failed,
        "skipped": skipped,
        "already_in_channel": already_in_channel,
        "no_username": no_username,
        # Статистика за сегодня (последние 24 часа)
        "total_attempts_today": total_attempts_today,
        "successful_today": successful_today,
        "failed_today": failed_today,
        "skipped_today": skipped_today,
        "already_in_channel_today": already_in_channel_today,
        "no_username_today": no_username_today,
        "remaining_subscribers": remaining_subscribers,
        "accounts_status": accounts_status
    }


@router.get("/tasks/{task_id}/attempts", response_model=List[schemas.InvitationAttempt])
def get_inviting_task_attempts(
    task_id: int,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(database.get_db)
):
    """Получает историю попыток приглашения для задачи."""
    attempts = db.query(models.InvitationAttempt).filter(
        models.InvitationAttempt.task_id == task_id
    ).options(
        joinedload(models.InvitationAttempt.subscriber),
        joinedload(models.InvitationAttempt.account),
        joinedload(models.InvitationAttempt.channel)
    ).order_by(
        models.InvitationAttempt.attempted_at.desc()
    ).offset(skip).limit(limit).all()
    
    return attempts


@router.get("/tasks/{task_id}/logs", response_model=List[schemas.Log])
def get_inviting_task_logs(
    task_id: int,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(database.get_db)
):
    """Получает логи для задачи инвайтинга."""
    # Проверяем, что задача существует
    task = db.query(models.InvitingTask).filter(
        models.InvitingTask.id == task_id
    ).first()
    
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    # Получаем логи задачи, отсортированные по времени (новые первыми)
    # Фильтруем только логи для inviting задач
    logs = db.query(models.Log).filter(
        models.Log.task_id == task_id,
        models.Log.task_type == "inviting"
    ).order_by(
        models.Log.created_at.desc()
    ).offset(skip).limit(limit).all()
    
    return logs
