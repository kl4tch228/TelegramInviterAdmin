-- Миграция: добавление поля task_id в таблицу logs
-- Дата: 2024

ALTER TABLE logs ADD COLUMN IF NOT EXISTS task_id INTEGER REFERENCES inviting_tasks(id) ON DELETE SET NULL;
CREATE INDEX IF NOT EXISTS idx_logs_task_id ON logs(task_id);
