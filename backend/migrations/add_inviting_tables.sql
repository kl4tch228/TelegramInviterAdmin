-- Миграция: добавление таблиц для системы инвайтинга
-- Дата: 2024

-- Таблица inviting_tasks
CREATE TABLE IF NOT EXISTS inviting_tasks (
    id SERIAL PRIMARY KEY,
    channel_id INTEGER NOT NULL REFERENCES channels(id),
    pause_minutes INTEGER NOT NULL DEFAULT 5,
    max_invites_per_day INTEGER NOT NULL DEFAULT 20,
    status VARCHAR(20) NOT NULL DEFAULT 'paused',
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    deleted BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS idx_inviting_tasks_channel_id ON inviting_tasks(channel_id);
CREATE INDEX IF NOT EXISTS idx_inviting_tasks_status ON inviting_tasks(status);
CREATE INDEX IF NOT EXISTS idx_inviting_tasks_deleted ON inviting_tasks(deleted);

-- Таблица inviting_task_accounts
CREATE TABLE IF NOT EXISTS inviting_task_accounts (
    id SERIAL PRIMARY KEY,
    task_id INTEGER NOT NULL REFERENCES inviting_tasks(id) ON DELETE CASCADE,
    account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    invites_count INTEGER NOT NULL DEFAULT 0,
    first_invite_time TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    UNIQUE(task_id, account_id)
);

CREATE INDEX IF NOT EXISTS idx_inviting_task_accounts_task_id ON inviting_task_accounts(task_id);
CREATE INDEX IF NOT EXISTS idx_inviting_task_accounts_account_id ON inviting_task_accounts(account_id);

-- Таблица invitation_attempts
CREATE TABLE IF NOT EXISTS invitation_attempts (
    id SERIAL PRIMARY KEY,
    task_id INTEGER NOT NULL REFERENCES inviting_tasks(id) ON DELETE CASCADE,
    account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    subscriber_id INTEGER NOT NULL REFERENCES potential_subscribers(id) ON DELETE CASCADE,
    channel_id INTEGER NOT NULL REFERENCES channels(id) ON DELETE CASCADE,
    status VARCHAR(20) NOT NULL,
    error_message TEXT,
    attempted_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_invitation_attempts_task_id ON invitation_attempts(task_id);
CREATE INDEX IF NOT EXISTS idx_invitation_attempts_account_id ON invitation_attempts(account_id);
CREATE INDEX IF NOT EXISTS idx_invitation_attempts_subscriber_id ON invitation_attempts(subscriber_id);
CREATE INDEX IF NOT EXISTS idx_invitation_attempts_channel_id ON invitation_attempts(channel_id);
CREATE INDEX IF NOT EXISTS idx_invitation_attempts_status ON invitation_attempts(status);
CREATE INDEX IF NOT EXISTS idx_invitation_attempts_attempted_at ON invitation_attempts(attempted_at);
-- Составной индекс для проверки, был ли пользователь уже приглашен
CREATE INDEX IF NOT EXISTS idx_invitation_attempts_subscriber_channel ON invitation_attempts(subscriber_id, channel_id);
-- Составной индекс для расчета лимитов
CREATE INDEX IF NOT EXISTS idx_invitation_attempts_task_account_time ON invitation_attempts(task_id, account_id, attempted_at);
