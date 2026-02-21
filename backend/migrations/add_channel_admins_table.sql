-- Создание таблицы channel_admins для хранения связи между аккаунтами и каналами,
-- где аккаунт является администратором (не владельцем)

CREATE TABLE IF NOT EXISTS channel_admins (
    id SERIAL PRIMARY KEY,
    account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    channel_id INTEGER NOT NULL REFERENCES channels(id) ON DELETE CASCADE,
    date_added TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    deleted BOOLEAN NOT NULL DEFAULT FALSE,
    UNIQUE(account_id, channel_id)
);

-- Создание индексов для быстрого поиска
CREATE INDEX IF NOT EXISTS idx_channel_admins_account_id ON channel_admins(account_id);
CREATE INDEX IF NOT EXISTS idx_channel_admins_channel_id ON channel_admins(channel_id);
CREATE INDEX IF NOT EXISTS idx_channel_admins_deleted ON channel_admins(deleted);
