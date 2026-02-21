from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func
from typing import List, Optional
from datetime import datetime, timezone
from app import database, models, schemas
from app.utils.logger import log_to_db_with_task

router = APIRouter()


@router.get("/tasks", response_model=List[schemas.StoryCheckTask])
def read_story_check_tasks(
    deleted: bool = False,
    db: Session = Depends(database.get_db)
):
    """Получает список задач проверки stories."""
    tasks = db.query(models.StoryCheckTask).filter(
        models.StoryCheckTask.deleted == deleted
    ).options(
        joinedload(models.StoryCheckTask.account)
    ).all()
    return tasks


@router.get("/tasks/{task_id}", response_model=schemas.StoryCheckTask)
def read_story_check_task(
    task_id: int,
    db: Session = Depends(database.get_db)
):
    """Получает задачу проверки stories по ID."""
    task = db.query(models.StoryCheckTask).filter(
        models.StoryCheckTask.id == task_id
    ).options(
        joinedload(models.StoryCheckTask.account)
    ).first()
    
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    return task


@router.post("/tasks", response_model=schemas.StoryCheckTask)
def create_story_check_task(
    task: schemas.StoryCheckTaskCreate,
    db: Session = Depends(database.get_db)
):
    """Создает новую задачу проверки stories."""
    # Проверяем, что аккаунт существует
    account = db.query(models.Account).filter(
        models.Account.id == task.account_id,
        models.Account.deleted == False
    ).first()
    
    if not account:
        raise HTTPException(status_code=404, detail="Аккаунт не найден")
    
    # Создаем задачу
    db_task = models.StoryCheckTask(
        account_id=task.account_id,
        max_stories_total=task.max_stories_total,
        status="paused"  # По умолчанию задача на паузе
    )
    db.add(db_task)
    db.commit()
    db.refresh(db_task)
    
    # Загружаем связанные данные
    db_task = db.query(models.StoryCheckTask).filter(
        models.StoryCheckTask.id == db_task.id
    ).options(
        joinedload(models.StoryCheckTask.account)
    ).first()
    
    return db_task


@router.put("/tasks/{task_id}", response_model=schemas.StoryCheckTask)
def update_story_check_task(
    task_id: int,
    task_update: schemas.StoryCheckTaskUpdate,
    db: Session = Depends(database.get_db)
):
    """Обновляет задачу проверки stories."""
    db_task = db.query(models.StoryCheckTask).filter(
        models.StoryCheckTask.id == task_id
    ).first()
    
    if not db_task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    # Обновляем поля
    if task_update.account_id is not None:
        # Проверяем, что аккаунт существует
        account = db.query(models.Account).filter(
            models.Account.id == task_update.account_id,
            models.Account.deleted == False
        ).first()
        if not account:
            raise HTTPException(status_code=404, detail="Аккаунт не найден")
        db_task.account_id = task_update.account_id
    
    if task_update.max_stories_total is not None:
        db_task.max_stories_total = task_update.max_stories_total
    
    if task_update.status is not None:
        db_task.status = task_update.status
    
    if task_update.deleted is not None:
        db_task.deleted = task_update.deleted
    
    db_task.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(db_task)
    
    # Загружаем связанные данные
    db_task = db.query(models.StoryCheckTask).filter(
        models.StoryCheckTask.id == db_task.id
    ).options(
        joinedload(models.StoryCheckTask.account)
    ).first()
    
    return db_task


@router.delete("/tasks/{task_id}")
def delete_story_check_task(
    task_id: int,
    db: Session = Depends(database.get_db)
):
    """Удаляет задачу проверки stories (мягкое удаление)."""
    db_task = db.query(models.StoryCheckTask).filter(
        models.StoryCheckTask.id == task_id,
        models.StoryCheckTask.deleted == False
    ).first()
    
    if not db_task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    db_task.deleted = True
    db_task.updated_at = datetime.now(timezone.utc)
    db.commit()
    
    return {"message": "Задача удалена", "task_id": task_id}


@router.post("/tasks/{task_id}/start")
def start_story_check_task(
    task_id: int,
    db: Session = Depends(database.get_db)
):
    """Запускает задачу проверки stories."""
    db_task = db.query(models.StoryCheckTask).filter(
        models.StoryCheckTask.id == task_id,
        models.StoryCheckTask.deleted == False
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
        f"Задача проверки stories ID={task_id} {status_text}. Статус изменен: {old_status} -> active",
        task_id,
        "INFO",
        db
    )
    
    return {"message": "Задача запущена", "task_id": task_id}


@router.post("/tasks/{task_id}/pause")
def pause_story_check_task(
    task_id: int,
    db: Session = Depends(database.get_db)
):
    """Ставит задачу проверки stories на паузу."""
    db_task = db.query(models.StoryCheckTask).filter(
        models.StoryCheckTask.id == task_id,
        models.StoryCheckTask.deleted == False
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
        f"Задача проверки stories ID={task_id} поставлена на паузу. Статус изменен: {old_status} -> paused",
        task_id,
        "INFO",
        db
    )
    
    return {"message": "Задача поставлена на паузу", "task_id": task_id}


@router.post("/tasks/{task_id}/stop")
def stop_story_check_task(
    task_id: int,
    db: Session = Depends(database.get_db)
):
    """Останавливает задачу проверки stories."""
    db_task = db.query(models.StoryCheckTask).filter(
        models.StoryCheckTask.id == task_id,
        models.StoryCheckTask.deleted == False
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
        f"Задача проверки stories ID={task_id} остановлена. Статус изменен: {old_status} -> stopped",
        task_id,
        "INFO",
        db
    )
    
    return {"message": "Задача остановлена", "task_id": task_id}


@router.get("/tasks/{task_id}/stats", response_model=schemas.StoryCheckTaskStats)
def get_story_check_task_stats(
    task_id: int,
    db: Session = Depends(database.get_db)
):
    """Получает статистику по задаче проверки stories."""
    task = db.query(models.StoryCheckTask).filter(
        models.StoryCheckTask.id == task_id
    ).first()
    
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    # Используем агрегатные функции SQL для оптимизации
    # Статистика по попыткам - все вычисления на стороне БД
    total_attempts = db.query(
        func.count(models.StoryCheckAttempt.id)
    ).filter(
        models.StoryCheckAttempt.task_id == task_id
    ).scalar() or 0
    
    with_stories = db.query(
        func.count(models.StoryCheckAttempt.id)
    ).filter(
        models.StoryCheckAttempt.task_id == task_id,
        models.StoryCheckAttempt.has_stories == True
    ).scalar() or 0
    
    total_stories_found = db.query(
        func.sum(models.StoryCheckAttempt.stories_count)
    ).filter(
        models.StoryCheckAttempt.task_id == task_id,
        models.StoryCheckAttempt.has_stories == True
    ).scalar() or 0
    
    without_stories = total_attempts - with_stories
    
    # Подсчитываем оставшихся подписчиков (тех, кого еще не проверяли)
    # Используем подзапрос для оптимизации
    checked_count = db.query(
        func.count(func.distinct(models.StoryCheckAttempt.subscriber_id))
    ).filter(
        models.StoryCheckAttempt.task_id == task_id
    ).scalar() or 0
    
    total_subscribers = db.query(func.count(models.PotentialSubscriber.id)).scalar() or 0
    remaining_subscribers = max(0, total_subscribers - checked_count)
    
    # Проверяем, достигнут ли лимит
    stories_limit_reached = total_stories_found >= task.max_stories_total
    
    return {
        "task_id": task_id,
        "total_attempts": total_attempts,
        "with_stories": with_stories,
        "without_stories": without_stories,
        "total_stories_found": total_stories_found,
        "remaining_subscribers": remaining_subscribers,
        "max_stories_total": task.max_stories_total,
        "stories_limit_reached": stories_limit_reached
    }


@router.get("/tasks/{task_id}/attempts", response_model=List[schemas.StoryCheckAttempt])
def get_story_check_task_attempts(
    task_id: int,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(database.get_db)
):
    """Получает историю попыток проверки stories для задачи."""
    attempts = db.query(models.StoryCheckAttempt).filter(
        models.StoryCheckAttempt.task_id == task_id
    ).options(
        joinedload(models.StoryCheckAttempt.subscriber),
        joinedload(models.StoryCheckAttempt.account)
    ).order_by(
        models.StoryCheckAttempt.checked_at.desc()
    ).offset(skip).limit(limit).all()
    
    return attempts


@router.get("/tasks/{task_id}/logs", response_model=List[schemas.Log])
def get_story_check_task_logs(
    task_id: int,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(database.get_db)
):
    """Получает логи для задачи проверки stories."""
    # Проверяем, что задача существует
    task = db.query(models.StoryCheckTask).filter(
        models.StoryCheckTask.id == task_id
    ).first()
    
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    # Получаем логи задачи, отсортированные по времени (новые первыми)
    # Фильтруем только логи для story_check задач
    logs = db.query(models.Log).filter(
        models.Log.task_id == task_id,
        models.Log.task_type == "story_check"
    ).order_by(
        models.Log.created_at.desc()
    ).offset(skip).limit(limit).all()
    
    return logs
