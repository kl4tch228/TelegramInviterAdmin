-- Миграция: добавление поля task_type в таблицу logs для различения типов задач
-- Дата: 2024

-- Удаляем ForeignKey constraint с task_id, чтобы он мог ссылаться на разные таблицы
ALTER TABLE logs DROP CONSTRAINT IF EXISTS logs_task_id_fkey;

-- Добавляем поле task_type для различения типов задач
ALTER TABLE logs ADD COLUMN IF NOT EXISTS task_type VARCHAR(20);

-- Обновляем существующие записи - помечаем их как inviting
UPDATE logs SET task_type = 'inviting' WHERE task_id IS NOT NULL AND task_type IS NULL;

-- Создаем индекс для быстрого поиска по task_type и task_id
CREATE INDEX IF NOT EXISTS idx_logs_task_type_task_id ON logs(task_type, task_id);
