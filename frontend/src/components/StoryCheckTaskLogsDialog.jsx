import { useState, useEffect, useRef } from 'react';
import { getStoryCheckTaskLogs } from '../api';
import './StoryCheckTaskLogsDialog.css';

function StoryCheckTaskLogsDialog({ taskId, isOpen, onClose }) {
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const contentRef = useRef(null);
  const isInitialLoad = useRef(true);
  const lastLogId = useRef(null);

  useEffect(() => {
    if (isOpen && taskId) {
      isInitialLoad.current = true;
      lastLogId.current = null;
      fetchLogs(true);
      // Автообновление каждые 5 секунд для активных задач
      const interval = setInterval(() => {
        fetchLogs(false);
      }, 5000);

      return () => clearInterval(interval);
    } else {
      // Сбрасываем состояние при закрытии
      setLogs([]);
      isInitialLoad.current = true;
      lastLogId.current = null;
    }
  }, [isOpen, taskId]);

  const fetchLogs = async (isInitial = false) => {
    try {
      // Показываем loading только при первой загрузке
      if (isInitial) {
        setLoading(true);
      }
      setError(null);
      
      // Сохраняем позицию скролла перед обновлением
      const scrollContainer = contentRef.current;
      const wasAtBottom = scrollContainer ? 
        scrollContainer.scrollHeight - scrollContainer.scrollTop <= scrollContainer.clientHeight + 10 : false;
      const previousScrollTop = scrollContainer ? scrollContainer.scrollTop : 0;
      
      const response = await getStoryCheckTaskLogs(taskId, 0, 200);
      const newLogs = response.data || [];
      
      // Проверяем, есть ли новые логи
      const hasNewLogs = isInitial || (newLogs.length > 0 && newLogs[0].id !== lastLogId.current);
      
      setLogs(newLogs);
      
      if (newLogs.length > 0) {
        lastLogId.current = newLogs[0].id;
      }
      
      // Восстанавливаем позицию скролла после обновления
      if (scrollContainer) {
        // Используем requestAnimationFrame для корректного восстановления скролла
        requestAnimationFrame(() => {
          if (isInitial) {
            // При первой загрузке всегда скроллим в начало
            scrollContainer.scrollTop = 0;
          } else if (wasAtBottom && hasNewLogs) {
            // Если пользователь был внизу и есть новые логи - скроллим вниз
            scrollContainer.scrollTop = scrollContainer.scrollHeight;
          } else {
            // Иначе восстанавливаем предыдущую позицию
            scrollContainer.scrollTop = previousScrollTop;
          }
        });
      }
    } catch (err) {
      setError('Ошибка при загрузке логов');
      console.error(err);
    } finally {
      if (isInitial) {
        setLoading(false);
      }
      isInitialLoad.current = false;
    }
  };

  const getLogTypeClass = (logType) => {
    const classes = {
      INFO: 'log-info',
      WARNING: 'log-warning',
      ERROR: 'log-error',
      SUCCESS: 'log-success'
    };
    return classes[logType] || 'log-info';
  };

  const formatDate = (dateString) => {
    const date = new Date(dateString);
    return date.toLocaleString('ru-RU');
  };

  if (!isOpen) return null;

  return (
    <div className="logs-dialog-overlay" onClick={onClose}>
      <div className="logs-dialog-container" onClick={(e) => e.stopPropagation()}>
        <div className="logs-dialog-header">
          <h2>Логи задачи проверки stories #{taskId}</h2>
          <button className="close-btn" onClick={onClose}>×</button>
        </div>
        
        <div className="logs-dialog-content" ref={contentRef}>
          {loading && logs.length === 0 && (
            <div className="loading">Загрузка логов...</div>
          )}
          
          {error && (
            <div className="error">
              {error}
              <button onClick={() => fetchLogs(true)}>Попробовать снова</button>
            </div>
          )}

          {!loading && !error && logs.length === 0 && (
            <div className="empty-state">
              <p>Логи отсутствуют</p>
            </div>
          )}

          {logs.length > 0 && (
            <div className="logs-list">
              {logs.map(log => (
                <div key={log.id} className={`log-item ${getLogTypeClass(log.log_type)}`}>
                  <div className="log-header">
                    <span className="log-type">{log.log_type}</span>
                    <span className="log-time">{formatDate(log.created_at)}</span>
                  </div>
                  <div className="log-text">{log.text}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default StoryCheckTaskLogsDialog;
