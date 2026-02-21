import { useState, useEffect } from 'react';
import {
  getStoryCheckTasks,
  createStoryCheckTask,
  updateStoryCheckTask,
  deleteStoryCheckTask,
  startStoryCheckTask,
  pauseStoryCheckTask,
  stopStoryCheckTask,
  getStoryCheckTaskStats,
  getStoryCheckTaskAttempts
} from '../api';
import StoryCheckTaskForm from '../components/StoryCheckTaskForm';
import StoryCheckTaskLogsDialog from '../components/StoryCheckTaskLogsDialog';
import './StoriesPage.css';

function StoriesPage() {
  const [tasks, setTasks] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [showForm, setShowForm] = useState(false);
  const [editingTask, setEditingTask] = useState(null);
  const [stats, setStats] = useState({});
  const [logsTaskId, setLogsTaskId] = useState(null);
  const [subscribersTaskId, setSubscribersTaskId] = useState(null);
  const [subscribersWithStories, setSubscribersWithStories] = useState([]);
  const [loadingSubscribers, setLoadingSubscribers] = useState(false);

  useEffect(() => {
    fetchTasks();
  }, []);

  useEffect(() => {
    // Обновляем статистику каждые 10 секунд для активных задач
    const interval = setInterval(() => {
      const activeTasks = tasks.filter(task => task.status === 'active');
      if (activeTasks.length > 0) {
        // Загружаем статистику параллельно для всех активных задач
        const statsPromises = activeTasks.map(task => 
          getStoryCheckTaskStats(task.id).then(
            response => ({ taskId: task.id, stats: response.data }),
            err => {
              console.error(`Ошибка при загрузке статистики для задачи ${task.id}:`, err);
              return null;
            }
          )
        );
        
        Promise.all(statsPromises).then(results => {
          setStats(prev => {
            const newStats = { ...prev };
            results.forEach(result => {
              if (result) {
                newStats[result.taskId] = result.stats;
              }
            });
            return newStats;
          });
        });
      }
    }, 10000);

    return () => clearInterval(interval);
  }, [tasks]);

  const fetchTasks = async () => {
    try {
      setLoading(true);
      const response = await getStoryCheckTasks(false);
      setTasks(response.data || []);
      setError(null);
      
      // Загружаем статистику для всех задач параллельно
      if (response.data && response.data.length > 0) {
        const statsPromises = response.data.map(task => 
          getStoryCheckTaskStats(task.id).then(
            statsResponse => ({ taskId: task.id, stats: statsResponse.data }),
            err => {
              console.error(`Ошибка при загрузке статистики для задачи ${task.id}:`, err);
              return null;
            }
          )
        );
        
        const statsResults = await Promise.all(statsPromises);
        const newStats = {};
        statsResults.forEach(result => {
          if (result) {
            newStats[result.taskId] = result.stats;
          }
        });
        setStats(newStats);
      }
    } catch (err) {
      setError('Ошибка при загрузке задач');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const fetchTaskStats = async (taskId) => {
    try {
      const response = await getStoryCheckTaskStats(taskId);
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
        await updateStoryCheckTask(editingTask.id, formData);
      } else {
        await createStoryCheckTask(formData);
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
      await deleteStoryCheckTask(taskId);
      fetchTasks();
    } catch (err) {
      console.error('Ошибка при удалении:', err);
      alert('Ошибка при удалении задачи');
    }
  };

  const handleStart = async (taskId) => {
    try {
      await startStoryCheckTask(taskId);
      fetchTasks();
    } catch (err) {
      console.error('Ошибка при запуске:', err);
      alert('Ошибка при запуске задачи');
    }
  };

  const handlePause = async (taskId) => {
    try {
      await pauseStoryCheckTask(taskId);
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
      await stopStoryCheckTask(taskId);
      fetchTasks();
    } catch (err) {
      console.error('Ошибка при остановке:', err);
      alert('Ошибка при остановке задачи');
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

  const handleViewSubscribers = async (taskId) => {
    setSubscribersTaskId(taskId);
    setLoadingSubscribers(true);
    try {
      // Загружаем все попытки с stories
      const response = await getStoryCheckTaskAttempts(taskId, 0, 1000);
      const attempts = response.data || [];
      // Фильтруем только тех, у кого есть stories
      const withStories = attempts.filter(attempt => attempt.has_stories);
      setSubscribersWithStories(withStories);
    } catch (err) {
      console.error('Ошибка при загрузке пользователей:', err);
      alert('Ошибка при загрузке списка пользователей');
    } finally {
      setLoadingSubscribers(false);
    }
  };

  return (
    <div className="page-container">
      <header className="page-header">
        <h1>Сторизы потенциальной аудитории</h1>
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
                          {taskStats.with_stories > 0 && (
                            <button
                              className="btn-subscribers"
                              onClick={() => handleViewSubscribers(task.id)}
                            >
                              Пользователи со stories ({taskStats.with_stories})
                            </button>
                          )}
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
                          <span className="info-label">Аккаунт:</span>
                          <span>
                            {task.account?.phone_number || 'Не указан'}
                            {task.account?.username && ` (@${task.account.username})`}
                          </span>
                        </div>
                        <div className="info-row">
                          <span className="info-label">Макс. stories:</span>
                          <span>{task.max_stories_total}</span>
                        </div>
                      </div>

                      {taskStats && Object.keys(taskStats).length > 0 && (
                        <div className="task-stats">
                          <h4>Статистика</h4>
                          <div className="stats-grid">
                            <div className="stat-item">
                              <span className="stat-label">Всего проверок:</span>
                              <span className="stat-value">
                                {taskStats.total_attempts || 0}
                              </span>
                            </div>
                            <div className="stat-item">
                              <span className="stat-label">С stories:</span>
                              <span className="stat-value success">
                                {taskStats.with_stories || 0}
                              </span>
                            </div>
                            <div className="stat-item">
                              <span className="stat-label">Без stories:</span>
                              <span className="stat-value">
                                {taskStats.without_stories || 0}
                              </span>
                            </div>
                            <div className="stat-item">
                              <span className="stat-label">Всего найдено stories:</span>
                              <span className="stat-value success">
                                {taskStats.total_stories_found || 0}
                              </span>
                            </div>
                            <div className="stat-item">
                              <span className="stat-label">Осталось подписчиков:</span>
                              <span className="stat-value">{taskStats.remaining_subscribers || 0}</span>
                            </div>
                            <div className="stat-item">
                              <span className="stat-label">Лимит:</span>
                              <span className={`stat-value ${taskStats.stories_limit_reached ? 'error' : ''}`}>
                                {taskStats.total_stories_found || 0} / {taskStats.max_stories_total || 0}
                                {taskStats.stories_limit_reached && ' (достигнут)'}
                              </span>
                            </div>
                          </div>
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
            <StoryCheckTaskForm
              task={editingTask}
              onSave={handleSave}
              onCancel={() => setShowForm(false)}
            />
          </div>
        </div>
      )}

      <StoryCheckTaskLogsDialog
        taskId={logsTaskId}
        isOpen={logsTaskId !== null}
        onClose={() => setLogsTaskId(null)}
      />

      {subscribersTaskId !== null && (
        <div className="subscribers-dialog-overlay" onClick={() => setSubscribersTaskId(null)}>
          <div className="subscribers-dialog-container" onClick={(e) => e.stopPropagation()}>
            <div className="subscribers-dialog-header">
              <h2>Пользователи со stories (задача #{subscribersTaskId})</h2>
              <button className="close-btn" onClick={() => setSubscribersTaskId(null)}>×</button>
            </div>
            <div className="subscribers-dialog-content">
              {loadingSubscribers ? (
                <div className="loading">Загрузка...</div>
              ) : subscribersWithStories.length === 0 ? (
                <div className="empty-state">
                  <p>Нет пользователей со stories</p>
                </div>
              ) : (
                <div className="subscribers-list">
                  <table className="subscribers-table">
                    <thead>
                      <tr>
                        <th>ID</th>
                        <th>Username</th>
                        <th>Телефон</th>
                        <th>Имя</th>
                        <th>Фамилия</th>
                        <th>Количество stories</th>
                        <th>Дата проверки</th>
                      </tr>
                    </thead>
                    <tbody>
                      {subscribersWithStories.map(attempt => (
                        <tr key={attempt.id}>
                          <td>{attempt.subscriber?.user_id || '-'}</td>
                          <td>
                            {attempt.subscriber?.username ? `@${attempt.subscriber.username}` : '-'}
                          </td>
                          <td>{attempt.subscriber?.phone || '-'}</td>
                          <td>{attempt.subscriber?.first_name || '-'}</td>
                          <td>{attempt.subscriber?.last_name || '-'}</td>
                          <td className="stories-count">{attempt.stories_count}</td>
                          <td>{new Date(attempt.checked_at).toLocaleString('ru-RU')}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default StoriesPage;
