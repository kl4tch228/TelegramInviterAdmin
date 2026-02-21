import { useState, useEffect } from 'react';
import {
  getInvitingTasks,
  createInvitingTask,
  updateInvitingTask,
  deleteInvitingTask,
  startInvitingTask,
  pauseInvitingTask,
  stopInvitingTask,
  getInvitingTaskStats,
  resetInvitingTaskCounters
} from '../api';
import InvitingTaskForm from '../components/InvitingTaskForm';
import InvitingTaskLogsDialog from '../components/InvitingTaskLogsDialog';
import './InvitingPage.css';

function InvitingPage() {
  const [tasks, setTasks] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [showForm, setShowForm] = useState(false);
  const [editingTask, setEditingTask] = useState(null);
  const [stats, setStats] = useState({});
  const [logsTaskId, setLogsTaskId] = useState(null);

  useEffect(() => {
    fetchTasks();
  }, []);

  useEffect(() => {
    // Обновляем статистику каждые 10 секунд для активных задач
    const interval = setInterval(() => {
      tasks.forEach(task => {
        if (task.status === 'active') {
          fetchTaskStats(task.id);
        }
      });
    }, 10000);

    return () => clearInterval(interval);
  }, [tasks]);

  const fetchTasks = async () => {
    try {
      setLoading(true);
      const response = await getInvitingTasks(false);
      setTasks(response.data || []);
      setError(null);
      
      // Загружаем статистику для всех задач
      response.data?.forEach(task => {
        fetchTaskStats(task.id);
      });
    } catch (err) {
      setError('Ошибка при загрузке задач');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const fetchTaskStats = async (taskId) => {
    try {
      const response = await getInvitingTaskStats(taskId);
      setStats(prev => ({
        ...prev,
        [taskId]: response.data
      }));
    } catch (err) {
      console.error('Ошибка при загрузке статистики:', err);
    }
  };

  const handleCreate = () => {
    setEditingTask(null);
    setShowForm(true);
  };

  const handleEdit = (task) => {
    setEditingTask(task);
    setShowForm(true);
  };

  const handleSave = async (formData) => {
    try {
      if (editingTask) {
        await updateInvitingTask(editingTask.id, formData);
      } else {
        await createInvitingTask(formData);
      }
      setShowForm(false);
      setEditingTask(null);
      fetchTasks();
    } catch (err) {
      console.error('Ошибка при сохранении:', err);
      alert('Ошибка при сохранении задачи');
    }
  };

  const handleDelete = async (taskId) => {
    if (!window.confirm('Вы уверены, что хотите удалить эту задачу?')) {
      return;
    }
    
    try {
      await deleteInvitingTask(taskId);
      fetchTasks();
    } catch (err) {
      console.error('Ошибка при удалении:', err);
      alert('Ошибка при удалении задачи');
    }
  };

  const handleStart = async (taskId) => {
    try {
      await startInvitingTask(taskId);
      fetchTasks();
    } catch (err) {
      console.error('Ошибка при запуске:', err);
      alert('Ошибка при запуске задачи');
    }
  };

  const handlePause = async (taskId) => {
    try {
      await pauseInvitingTask(taskId);
      fetchTasks();
    } catch (err) {
      console.error('Ошибка при паузе:', err);
      alert('Ошибка при постановке задачи на паузу');
    }
  };

  const handleStop = async (taskId) => {
    if (!window.confirm('Вы уверены, что хотите остановить эту задачу?')) {
      return;
    }
    
    try {
      await stopInvitingTask(taskId);
      fetchTasks();
    } catch (err) {
      console.error('Ошибка при остановке:', err);
      alert('Ошибка при остановке задачи');
    }
  };

  const handleResetCounters = async (taskId) => {
    if (!window.confirm('Вы уверены, что хотите сбросить счетчики приглашений для всех аккаунтов этой задачи?')) {
      return;
    }
    
    try {
      await resetInvitingTaskCounters(taskId);
      // Обновляем статистику после сброса
      fetchTaskStats(taskId);
      alert('Счетчики успешно сброшены');
    } catch (err) {
      console.error('Ошибка при сбросе счетчиков:', err);
      alert('Ошибка при сбросе счетчиков');
    }
  };

  const getStatusLabel = (status) => {
    const labels = {
      active: 'Активна',
      paused: 'На паузе',
      stopped: 'Остановлена',
      completed: 'Завершена'
    };
    return labels[status] || status;
  };

  const getStatusClass = (status) => {
    const classes = {
      active: 'status-active',
      paused: 'status-paused',
      stopped: 'status-stopped',
      completed: 'status-completed'
    };
    return classes[status] || '';
  };

  return (
    <div className="page-container">
      <header className="page-header">
        <h1>Инвайтинг</h1>
        <button className="btn-primary" onClick={handleCreate}>
          Создать задачу
        </button>
      </header>

      <main className="page-main">
        {loading && <div className="loading">Загрузка...</div>}
        
        {error && (
          <div className="error">
            {error}
            <button onClick={fetchTasks}>Попробовать снова</button>
          </div>
        )}

        {!loading && !error && (
          <div className="tasks-container">
            {tasks.length === 0 ? (
              <div className="empty-state">
                <p>Нет задач. Создайте первую задачу для начала работы.</p>
              </div>
            ) : (
              <div className="tasks-list">
                {tasks.map(task => {
                  const taskStats = stats[task.id] || {};
                  return (
                    <div key={task.id} className="task-card">
                      <div className="task-header">
                        <div className="task-title">
                          <h3>Задача #{task.id}</h3>
                          <span className={`status-badge ${getStatusClass(task.status)}`}>
                            {getStatusLabel(task.status)}
                          </span>
                        </div>
                        <div className="task-actions">
                          {task.status === 'active' ? (
                            <button
                              className="btn-pause"
                              onClick={() => handlePause(task.id)}
                            >
                              Пауза
                            </button>
                          ) : (task.status === 'paused' || task.status === 'stopped') ? (
                            <button
                              className="btn-start"
                              onClick={() => handleStart(task.id)}
                            >
                              Старт
                            </button>
                          ) : null}
                          {task.status !== 'stopped' && (
                            <button
                              className="btn-stop"
                              onClick={() => handleStop(task.id)}
                            >
                              Стоп
                            </button>
                          )}
                          <button
                            className="btn-logs"
                            onClick={() => setLogsTaskId(task.id)}
                          >
                            Логи
                          </button>
                          <button
                            className="btn-reset"
                            onClick={() => handleResetCounters(task.id)}
                            title="Сбросить счетчики приглашений для всех аккаунтов"
                          >
                            Сбросить счетчики
                          </button>
                          <button
                            className="btn-edit"
                            onClick={() => handleEdit(task)}
                          >
                            Редактировать
                          </button>
                          <button
                            className="btn-delete"
                            onClick={() => handleDelete(task.id)}
                          >
                            Удалить
                          </button>
                        </div>
                      </div>

                      <div className="task-info">
                        <div className="info-row">
                          <span className="info-label">Канал:</span>
                          <span>{task.channel?.link || 'Не указан'}</span>
                        </div>
                        <div className="info-row">
                          <span className="info-label">Пауза:</span>
                          <span>{task.pause_minutes} мин</span>
                        </div>
                        <div className="info-row">
                          <span className="info-label">Лимит на аккаунт:</span>
                          <span>{task.max_invites_per_day} в день</span>
                        </div>
                        <div className="info-row">
                          <span className="info-label">Аккаунты:</span>
                          <span>{task.accounts?.length || 0}</span>
                        </div>
                      </div>

                      {taskStats && Object.keys(taskStats).length > 0 && (
                        <div className="task-stats">
                          <h4>Статистика</h4>
                          <p className="stats-hint">Формат: Сегодня / За всё время</p>
                          <div className="stats-grid">
                            <div className="stat-item">
                              <span className="stat-label">Всего попыток:</span>
                              <span className="stat-value">
                                {taskStats.total_attempts_today || 0} / {taskStats.total_attempts || 0}
                              </span>
                            </div>
                            <div className="stat-item">
                              <span className="stat-label">Успешно:</span>
                              <span className="stat-value success">
                                {taskStats.successful_today || 0} / {taskStats.successful || 0}
                              </span>
                            </div>
                            <div className="stat-item">
                              <span className="stat-label">Ошибок:</span>
                              <span className="stat-value error">
                                {taskStats.failed_today || 0} / {taskStats.failed || 0}
                              </span>
                            </div>
                            <div className="stat-item">
                              <span className="stat-label">Уже в канале:</span>
                              <span className="stat-value">
                                {taskStats.already_in_channel_today || 0} / {taskStats.already_in_channel || 0}
                              </span>
                            </div>
                            <div className="stat-item">
                              <span className="stat-label">Без username:</span>
                              <span className="stat-value">
                                {taskStats.no_username_today || 0} / {taskStats.no_username || 0}
                              </span>
                            </div>
                            <div className="stat-item">
                              <span className="stat-label">Осталось подписчиков:</span>
                              <span className="stat-value">{taskStats.remaining_subscribers || 0}</span>
                            </div>
                          </div>

                          {taskStats.accounts_status && taskStats.accounts_status.length > 0 && (
                            <div className="accounts-stats">
                              <h5>Статус аккаунтов:</h5>
                              {taskStats.accounts_status.map(acc => (
                                <div key={acc.account_id} className="account-stat">
                                  <span>{acc.account_phone}:</span>
                                  <span>
                                    {acc.invites_count}/{acc.max_invites} приглашений
                                    {acc.can_invite ? (
                                      <span className="can-invite"> (можно приглашать)</span>
                                    ) : (
                                      <span className="limit-reached"> (лимит достигнут)</span>
                                    )}
                                  </span>
                                </div>
                              ))}
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        )}
      </main>

      {showForm && (
        <div className="form-overlay" onClick={() => setShowForm(false)}>
          <div className="form-container" onClick={(e) => e.stopPropagation()}>
            <div className="form-header">
              <h2>{editingTask ? 'Редактировать задачу' : 'Создать задачу'}</h2>
              <button className="close-btn" onClick={() => setShowForm(false)}>×</button>
            </div>
            <InvitingTaskForm
              task={editingTask}
              onSave={handleSave}
              onCancel={() => setShowForm(false)}
            />
          </div>
        </div>
      )}

      <InvitingTaskLogsDialog
        taskId={logsTaskId}
        isOpen={logsTaskId !== null}
        onClose={() => setLogsTaskId(null)}
      />
    </div>
  );
}

export default InvitingPage;
