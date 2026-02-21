-- Миграция: добавление таблиц для системы проверки stories
-- Дата: 2024

-- Таблица story_check_tasks
CREATE TABLE IF NOT EXISTS story_check_tasks (
    id SERIAL PRIMARY KEY,
    account_id INTEGER NOT NULL REFERENCES accounts(id),
    max_stories_total INTEGER NOT NULL DEFAULT 100,
    status VARCHAR(20) NOT NULL DEFAULT 'paused',
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    deleted BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS idx_story_check_tasks_account_id ON story_check_tasks(account_id);
CREATE INDEX IF NOT EXISTS idx_story_check_tasks_status ON story_check_tasks(status);
CREATE INDEX IF NOT EXISTS idx_story_check_tasks_deleted ON story_check_tasks(deleted);

-- Таблица story_check_attempts
CREATE TABLE IF NOT EXISTS story_check_attempts (
    id SERIAL PRIMARY KEY,
    task_id INTEGER NOT NULL REFERENCES story_check_tasks(id) ON DELETE CASCADE,
    subscriber_id INTEGER NOT NULL REFERENCES potential_subscribers(id) ON DELETE CASCADE,
    account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    has_stories BOOLEAN NOT NULL DEFAULT FALSE,
    stories_count INTEGER NOT NULL DEFAULT 0,
    checked_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_story_check_attempts_task_id ON story_check_attempts(task_id);
CREATE INDEX IF NOT EXISTS idx_story_check_attempts_subscriber_id ON story_check_attempts(subscriber_id);
CREATE INDEX IF NOT EXISTS idx_story_check_attempts_account_id ON story_check_attempts(account_id);
CREATE INDEX IF NOT EXISTS idx_story_check_attempts_checked_at ON story_check_attempts(checked_at);
CREATE INDEX IF NOT EXISTS idx_story_check_attempts_has_stories ON story_check_attempts(has_stories);
