from sqlalchemy import Column, Integer, String, DateTime, Boolean, BigInteger, ForeignKey, Table
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.database import Base

class Proxy(Base):
    __tablename__ = "proxies"

    id = Column(Integer, primary_key=True, index=True)
    ip = Column(String, nullable=False, index=True)
    port = Column(Integer, nullable=False)
    username = Column(String, nullable=False)
    password = Column(String, nullable=False)
    date_added = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    date_expires = Column(DateTime(timezone=True), nullable=True)
    note = Column(String, nullable=True)
    deleted = Column(Boolean, default=False, nullable=False, index=True)

class Account(Base):
    __tablename__ = "accounts"

    id = Column(Integer, primary_key=True, index=True)
    phone_number = Column(String, nullable=False, index=True)
    username = Column(String, nullable=True, index=True)
    first_name = Column(String, nullable=True)
    last_name = Column(String, nullable=True)
    about = Column(String, nullable=True)
    avatar_file_path = Column(String, nullable=True)
    date_added = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    session_file_path = Column(String, nullable=True)
    proxy_id = Column(Integer, ForeignKey("proxies.id"), nullable=True, index=True)
    deleted = Column(Boolean, default=False, nullable=False, index=True)
    proxy = relationship("Proxy", backref="accounts")
    # Связь с каналами, где аккаунт является администратором (назначенным)
    assigned_admin_channels = relationship("ChannelAdmin", back_populates="account", cascade="all, delete-orphan")

class Channel(Base):
    __tablename__ = "channels"

    id = Column(Integer, primary_key=True, index=True)
    link = Column(String, nullable=False, index=True)
    admin_account_id = Column(Integer, ForeignKey("accounts.id"), nullable=True, index=True)
    date_added = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    deleted = Column(Boolean, default=False, nullable=False, index=True)
    admin_account = relationship("Account", foreign_keys=[admin_account_id], backref="owned_channels")
    # Связь с администраторами через таблицу channel_admins
    assigned_admins = relationship("ChannelAdmin", back_populates="channel", cascade="all, delete-orphan")

class ChannelAdmin(Base):
    __tablename__ = "channel_admins"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=False, index=True)
    channel_id = Column(Integer, ForeignKey("channels.id"), nullable=False, index=True)
    date_added = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    deleted = Column(Boolean, default=False, nullable=False, index=True)
    account = relationship("Account", back_populates="assigned_admin_channels")
    channel = relationship("Channel", back_populates="assigned_admins")

class ChannelUser(Base):
    __tablename__ = "channel_users"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(BigInteger, nullable=False, index=True)
    date_added = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    date_unsubscribed = Column(DateTime(timezone=True), nullable=True)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=True)
    channel_id = Column(Integer, ForeignKey("channels.id"), nullable=True, index=True)
    last_checked = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    channel = relationship("Channel", backref="users")

class Log(Base):
    __tablename__ = "logs"

    id = Column(Integer, primary_key=True, index=True)
    text = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    log_type = Column(String, nullable=False, index=True)  # INFO, WARNING, ERROR, SUCCESS
    task_id = Column(Integer, nullable=True, index=True)  # ID задачи (может быть inviting или story_check)
    task_type = Column(String, nullable=True, index=True)  # Тип задачи: 'inviting' или 'story_check'

class SourceChat(Base):
    __tablename__ = "source_chats"

    id = Column(Integer, primary_key=True, index=True)
    link = Column(String, nullable=False, index=True)  # Нормализованная ссылка на чат
    title = Column(String, nullable=True)  # Название чата
    chat_id = Column(BigInteger, nullable=True, index=True)  # ID чата в Telegram
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=True, index=True)  # Аккаунт для парсинга
    date_added = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    deleted = Column(Boolean, default=False, nullable=False, index=True)
    account = relationship("Account", backref="source_chats")
    # Связь многие-ко-многим с PotentialSubscriber
    subscribers = relationship(
        "PotentialSubscriber",
        secondary="potential_subscriber_chats",
        back_populates="source_chats"
    )

class PotentialSubscriber(Base):
    __tablename__ = "potential_subscribers"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(BigInteger, nullable=False, index=True)  # ID пользователя в Telegram
    username = Column(String, nullable=True, index=True)
    phone = Column(String, nullable=True, index=True)
    first_name = Column(String, nullable=True)
    last_name = Column(String, nullable=True)
    date_added = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_updated = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    # Связь многие-ко-многим с SourceChat через промежуточную таблицу
    source_chats = relationship(
        "SourceChat",
        secondary="potential_subscriber_chats",
        back_populates="subscribers"
    )

class PotentialSubscriberChat(Base):
    __tablename__ = "potential_subscriber_chats"

    id = Column(Integer, primary_key=True, index=True)
    subscriber_id = Column(Integer, ForeignKey("potential_subscribers.id"), nullable=False, index=True)
    source_chat_id = Column(Integer, ForeignKey("source_chats.id"), nullable=False, index=True)
    date_added = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    subscriber = relationship("PotentialSubscriber", backref="subscriber_chat_relations")
    source_chat = relationship("SourceChat", backref="subscriber_chat_relations")

class InvitingTask(Base):
    __tablename__ = "inviting_tasks"

    id = Column(Integer, primary_key=True, index=True)
    channel_id = Column(Integer, ForeignKey("channels.id"), nullable=False, index=True)
    pause_minutes = Column(Integer, nullable=False, default=5)
    max_invites_per_day = Column(Integer, nullable=False, default=20)
    status = Column(String, nullable=False, default="paused", index=True)  # active, paused, stopped, completed
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    deleted = Column(Boolean, default=False, nullable=False, index=True)
    channel = relationship("Channel", backref="inviting_tasks")
    accounts = relationship("Account", secondary="inviting_task_accounts", backref="inviting_tasks")
    task_accounts = relationship("InvitingTaskAccount", back_populates="task", cascade="all, delete-orphan")
    attempts = relationship("InvitationAttempt", back_populates="task", cascade="all, delete-orphan")

class InvitingTaskAccount(Base):
    __tablename__ = "inviting_task_accounts"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("inviting_tasks.id"), nullable=False, index=True)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=False, index=True)
    invites_count = Column(Integer, nullable=False, default=0)
    first_invite_time = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    task = relationship("InvitingTask", back_populates="task_accounts")
    account = relationship("Account", backref="task_accounts")

class InvitationAttempt(Base):
    __tablename__ = "invitation_attempts"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("inviting_tasks.id"), nullable=False, index=True)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=False, index=True)
    subscriber_id = Column(Integer, ForeignKey("potential_subscribers.id"), nullable=False, index=True)
    channel_id = Column(Integer, ForeignKey("channels.id"), nullable=False, index=True)
    status = Column(String, nullable=False, index=True)  # success, failed, skipped, already_in_channel, no_username
    error_message = Column(String, nullable=True)
    attempted_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    task = relationship("InvitingTask", back_populates="attempts")
    account = relationship("Account", backref="invitation_attempts")
    subscriber = relationship("PotentialSubscriber", backref="invitation_attempts")
    channel = relationship("Channel", backref="invitation_attempts")

class StoryCheckTask(Base):
    __tablename__ = "story_check_tasks"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=False, index=True)
    max_stories_total = Column(Integer, nullable=False, default=100)
    status = Column(String, nullable=False, default="paused", index=True)  # active, paused, stopped, completed
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    deleted = Column(Boolean, default=False, nullable=False, index=True)
    account = relationship("Account", backref="story_check_tasks")
    attempts = relationship("StoryCheckAttempt", back_populates="task", cascade="all, delete-orphan")

class StoryCheckAttempt(Base):
    __tablename__ = "story_check_attempts"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("story_check_tasks.id"), nullable=False, index=True)
    subscriber_id = Column(Integer, ForeignKey("potential_subscribers.id"), nullable=False, index=True)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=False, index=True)
    has_stories = Column(Boolean, nullable=False, default=False)
    stories_count = Column(Integer, nullable=False, default=0)
    checked_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    task = relationship("StoryCheckTask", back_populates="attempts")
    account = relationship("Account", backref="story_check_attempts")
    subscriber = relationship("PotentialSubscriber", backref="story_check_attempts")
