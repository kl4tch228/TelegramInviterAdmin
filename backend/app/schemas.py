from pydantic import BaseModel
from datetime import datetime
from typing import Optional

class ProxyBase(BaseModel):
    ip: str
    port: int
    username: str
    password: str
    date_expires: Optional[datetime] = None
    note: Optional[str] = None

class ProxyCreate(ProxyBase):
    pass

class ProxyUpdate(BaseModel):
    ip: Optional[str] = None
    port: Optional[int] = None
    username: Optional[str] = None
    password: Optional[str] = None
    date_expires: Optional[datetime] = None
    note: Optional[str] = None
    deleted: Optional[bool] = None

class Proxy(ProxyBase):
    id: int
    date_added: datetime
    deleted: bool

    class Config:
        from_attributes = True

class AccountBase(BaseModel):
    phone_number: str
    username: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    about: Optional[str] = None

class AccountCreate(AccountBase):
    proxy_id: Optional[int] = None

class AccountUpdate(BaseModel):
    phone_number: Optional[str] = None
    username: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    about: Optional[str] = None
    proxy_id: Optional[int] = None
    deleted: Optional[bool] = None

# Упрощенная схема Account без admin_channels для использования внутри Channel (избегаем циклической ссылки)
class AccountSimple(AccountBase):
    id: int
    date_added: datetime
    session_file_path: Optional[str] = None
    proxy_id: Optional[int] = None
    deleted: bool
    proxy: Optional[Proxy] = None
    avatar_file_path: Optional[str] = None

    class Config:
        from_attributes = True

class Account(AccountBase):
    id: int
    date_added: datetime
    session_file_path: Optional[str] = None
    proxy_id: Optional[int] = None
    deleted: bool
    proxy: Optional[Proxy] = None
    avatar_file_path: Optional[str] = None
    admin_channels: list["ChannelSimple"] = []

    class Config:
        from_attributes = True

class ChannelBase(BaseModel):
    link: str
    admin_account_id: Optional[int] = None

class ChannelCreate(ChannelBase):
    pass

class ChannelUpdate(BaseModel):
    link: Optional[str] = None
    admin_account_id: Optional[int] = None
    deleted: Optional[bool] = None

# Упрощенная схема Channel без admin_account для использования внутри Account (избегаем циклической ссылки)
class ChannelSimple(ChannelBase):
    id: int
    date_added: datetime
    deleted: bool

    class Config:
        from_attributes = True

class Channel(ChannelBase):
    id: int
    date_added: datetime
    deleted: bool
    admin_account: Optional[AccountSimple] = None

    class Config:
        from_attributes = True

class ChannelUserBase(BaseModel):
    user_id: int

class ChannelUser(ChannelUserBase):
    id: int
    date_added: datetime
    date_unsubscribed: Optional[datetime] = None
    account_id: Optional[int] = None
    channel_id: Optional[int] = None
    last_checked: datetime
    channel: Optional[Channel] = None

    class Config:
        from_attributes = True

class LogBase(BaseModel):
    text: str
    log_type: str  # INFO, WARNING, ERROR, SUCCESS

class LogCreate(LogBase):
    pass

class Log(LogBase):
    id: int
    created_at: datetime
    task_id: Optional[int] = None
    task_type: Optional[str] = None  # 'inviting' или 'story_check'

    class Config:
        from_attributes = True

class SourceChatBase(BaseModel):
    link: str
    account_id: Optional[int] = None

class SourceChatCreate(SourceChatBase):
    pass

class SourceChatUpdate(BaseModel):
    link: Optional[str] = None
    title: Optional[str] = None
    account_id: Optional[int] = None
    deleted: Optional[bool] = None

class SourceChat(SourceChatBase):
    id: int
    title: Optional[str] = None
    chat_id: Optional[int] = None
    date_added: datetime
    deleted: bool
    account: Optional[Account] = None

    class Config:
        from_attributes = True

class PotentialSubscriberBase(BaseModel):
    user_id: int
    username: Optional[str] = None
    phone: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None

class PotentialSubscriber(PotentialSubscriberBase):
    id: int
    date_added: datetime
    last_updated: datetime
    source_chats: list[SourceChat] = []

    class Config:
        from_attributes = True

class PotentialSubscriberChat(BaseModel):
    id: int
    subscriber_id: int
    source_chat_id: int
    date_added: datetime
    source_chat: Optional[SourceChat] = None

    class Config:
        from_attributes = True

class ParseRequest(BaseModel):
    account_id: int
    source_chat_ids: list[int]  # Список ID источников для парсинга

class InvitingTaskBase(BaseModel):
    channel_id: int
    pause_minutes: int = 5
    max_invites_per_day: int = 20
    account_ids: list[int]  # Список ID аккаунтов (только для создания)

class InvitingTaskCreate(InvitingTaskBase):
    pass

class InvitingTaskUpdate(BaseModel):
    channel_id: Optional[int] = None
    pause_minutes: Optional[int] = None
    max_invites_per_day: Optional[int] = None
    account_ids: Optional[list[int]] = None
    status: Optional[str] = None
    deleted: Optional[bool] = None

class InvitingTaskAccountBase(BaseModel):
    task_id: int
    account_id: int
    invites_count: int = 0
    first_invite_time: Optional[datetime] = None

class InvitingTaskAccount(InvitingTaskAccountBase):
    id: int
    created_at: datetime
    account: Optional[Account] = None

    class Config:
        from_attributes = True

class InvitingTask(BaseModel):
    id: int
    channel_id: int
    pause_minutes: int
    max_invites_per_day: int
    status: str
    created_at: datetime
    updated_at: datetime
    deleted: bool
    channel: Optional[Channel] = None
    accounts: list[Account] = []

    class Config:
        from_attributes = True

class InvitationAttemptBase(BaseModel):
    task_id: int
    account_id: int
    subscriber_id: int
    channel_id: int
    status: str
    error_message: Optional[str] = None

class InvitationAttempt(InvitationAttemptBase):
    id: int
    attempted_at: datetime
    created_at: datetime
    subscriber: Optional[PotentialSubscriber] = None
    account: Optional[Account] = None
    channel: Optional[Channel] = None

    class Config:
        from_attributes = True

class InvitingTaskStats(BaseModel):
    task_id: int
    # Статистика за всё время
    total_attempts: int
    successful: int
    failed: int
    skipped: int
    already_in_channel: int
    no_username: int
    # Статистика за сегодня (последние 24 часа)
    total_attempts_today: int
    successful_today: int
    failed_today: int
    skipped_today: int
    already_in_channel_today: int
    no_username_today: int
    remaining_subscribers: int
    accounts_status: list[dict]  # Статус каждого аккаунта (лимит, оставшиеся и т.д.)

class StoryCheckTaskCreate(BaseModel):
    account_id: int
    max_stories_total: int

class StoryCheckTaskUpdate(BaseModel):
    account_id: Optional[int] = None
    max_stories_total: Optional[int] = None
    status: Optional[str] = None
    deleted: Optional[bool] = None

class StoryCheckAttemptBase(BaseModel):
    task_id: int
    subscriber_id: int
    account_id: int
    has_stories: bool
    stories_count: int

class StoryCheckAttempt(StoryCheckAttemptBase):
    id: int
    checked_at: datetime
    created_at: datetime
    subscriber: Optional[PotentialSubscriber] = None
    account: Optional[Account] = None

    class Config:
        from_attributes = True

class StoryCheckTask(BaseModel):
    id: int
    account_id: int
    max_stories_total: int
    status: str
    created_at: datetime
    updated_at: datetime
    deleted: bool
    account: Optional[Account] = None
    attempts: list[StoryCheckAttempt] = []

    class Config:
        from_attributes = True

class StoryCheckTaskStats(BaseModel):
    task_id: int
    total_attempts: int
    with_stories: int
    without_stories: int
    total_stories_found: int
    remaining_subscribers: int
    max_stories_total: int
    stories_limit_reached: bool
