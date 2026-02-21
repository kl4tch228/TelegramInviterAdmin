from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app import database, models
from app.routers import proxies, accounts, users, logs, channels, potential_subscribers, inviting, backup, stories
from app.tasks.scheduler import start_scheduler
import logging

# Создаем таблицы
models.Base.metadata.create_all(bind=database.engine)

app = FastAPI(title="Telegram Admin API")

# CORS для работы с React
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(proxies.router, prefix="/api/proxies", tags=["proxies"])
app.include_router(accounts.router, prefix="/api/accounts", tags=["accounts"])
app.include_router(users.router, prefix="/api/users", tags=["users"])
app.include_router(logs.router, prefix="/api/logs", tags=["logs"])
app.include_router(channels.router, prefix="/api/channels", tags=["channels"])
app.include_router(potential_subscribers.router, prefix="/api/potential-subscribers", tags=["potential-subscribers"])
app.include_router(inviting.router, prefix="/api/inviting", tags=["inviting"])
app.include_router(backup.router, prefix="/api/backup", tags=["backup"])
app.include_router(stories.router, prefix="/api/stories", tags=["stories"])

@app.on_event("startup")
async def startup_event():
    """Запускает планировщик задач при старте приложения."""
    logging.basicConfig(level=logging.INFO)
    start_scheduler()

@app.on_event("shutdown")
async def shutdown_event():
    """Останавливает планировщик задач при остановке приложения."""
    from app.tasks.scheduler import stop_scheduler
    stop_scheduler()

@app.get("/")
def read_root():
    return {"message": "Hello World from FastAPI!"}
