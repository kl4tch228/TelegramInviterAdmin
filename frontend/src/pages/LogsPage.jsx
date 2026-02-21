import { useState, useEffect, useRef } from 'react';
import { getLogs, getLogsCount } from '../api';
import './LogsPage.css';

const LOG_TYPES = ['INFO', 'WARNING', 'ERROR', 'SUCCESS'];
const LOGS_PER_PAGE = 100;

function LogsPage() {
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [filterType, setFilterType] = useState(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [totalCount, setTotalCount] = useState(0);
  const scrollContainerRef = useRef(null);
  const scrollPositionRef = useRef(0);

  useEffect(() => {
    fetchLogsCount();
    fetchLogs();
  }, [filterType, currentPage]);

  const fetchLogsCount = async () => {
    try {
      const response = await getLogsCount(filterType);
      setTotalCount(response.data.count);
    } catch (err) {
      console.error('Ошибка при загрузке количества логов:', err);
    }
  };

  const fetchLogs = async () => {
    try {
      setLoading(true);
      const skip = (currentPage - 1) * LOGS_PER_PAGE;
      const response = await getLogs(filterType, skip, LOGS_PER_PAGE);
      setLogs(response.data);
      setError(null);
      
      // Восстанавливаем позицию скролла только если мы на первой странице
      if (currentPage === 1 && scrollPositionRef.current > 0) {
        setTimeout(() => {
          if (scrollContainerRef.current) {
            scrollContainerRef.current.scrollTop = scrollPositionRef.current;
          }
        }, 0);
      } else if (currentPage === 1) {
        // Если первая страница и нет сохраненной позиции, скроллим вверх
        setTimeout(() => {
          if (scrollContainerRef.current) {
            scrollContainerRef.current.scrollTop = 0;
          }
        }, 0);
      }
    } catch (err) {
      setError('Ошибка при загрузке логов');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleScroll = () => {
    if (scrollContainerRef.current) {
      scrollPositionRef.current = scrollContainerRef.current.scrollTop;
    }
  };

  const handleFilterChange = (type) => {
    setFilterType(type);
    setCurrentPage(1); // Сбрасываем на первую страницу при смене фильтра
  };

  const totalPages = Math.ceil(totalCount / LOGS_PER_PAGE);

  const formatDate = (dateString) => {
    if (!dateString) return '—';
    const date = new Date(dateString);
    return date.toLocaleString('ru-RU', {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit'
    });
  };

  const getLogTypeClass = (type) => {
    return `log-type-${type.toLowerCase()}`;
  };

  const handlePageChange = (newPage) => {
    setCurrentPage(newPage);
    // Сохраняем текущую позицию скролла перед сменой страницы
    if (scrollContainerRef.current) {
      scrollPositionRef.current = scrollContainerRef.current.scrollTop;
    }
  };

  return (
    <div className="page-container">
      <header className="page-header">
        <h1>Логи</h1>
        <p>Просмотр системных логов и ошибок</p>
      </header>

      <main className="page-main">
        <div className="logs-controls">
          <div className="filter-group">
            <button
              className={`filter-btn ${filterType === null ? 'active' : ''}`}
              onClick={() => handleFilterChange(null)}
            >
              Все
            </button>
            {LOG_TYPES.map((type) => (
              <button
                key={type}
                className={`filter-btn ${filterType === type ? 'active' : ''} ${getLogTypeClass(type)}`}
                onClick={() => handleFilterChange(type)}
              >
                {type}
              </button>
            ))}
          </div>
          <div className="logs-info">
            <span className="logs-count">
              Всего: {totalCount} | Страница {currentPage} из {totalPages || 1}
            </span>
            <button
              className="btn-refresh"
              onClick={() => {
                setCurrentPage(1);
                fetchLogsCount();
                fetchLogs();
              }}
              disabled={loading}
            >
              {loading ? 'Обновление...' : 'Обновить'}
            </button>
          </div>
        </div>

        {loading && logs.length === 0 && <div className="loading">Загрузка...</div>}
        
        {error && (
          <div className="error">
            {error}
            <button onClick={fetchLogs}>Попробовать снова</button>
          </div>
        )}

        {!loading && !error && (
          <div className="logs-container">
            {logs.length === 0 ? (
              <div className="empty-state">
                <p>Нет логов. Логи будут появляться здесь автоматически.</p>
              </div>
            ) : (
              <>
                <div 
                  className="logs-table-wrapper"
                  ref={scrollContainerRef}
                  onScroll={handleScroll}
                >
                  <table className="logs-table">
                    <thead>
                      <tr>
                        <th style={{ width: '150px' }}>Время</th>
                        <th style={{ width: '120px' }}>Тип</th>
                        <th>Текст</th>
                      </tr>
                    </thead>
                    <tbody>
                      {logs.map((log) => (
                        <tr key={log.id} className={getLogTypeClass(log.log_type)}>
                          <td className="log-time">{formatDate(log.created_at)}</td>
                          <td>
                            <span className={`log-type-badge ${getLogTypeClass(log.log_type)}`}>
                              {log.log_type}
                            </span>
                          </td>
                          <td className="log-text">
                            <pre>{log.text}</pre>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {totalPages > 1 && (
                  <div className="pagination">
                    <button
                      className="pagination-btn"
                      onClick={() => handlePageChange(currentPage - 1)}
                      disabled={currentPage === 1 || loading}
                    >
                      ← Предыдущая
                    </button>
                    <span className="pagination-info">
                      Страница {currentPage} из {totalPages}
                    </span>
                    <button
                      className="pagination-btn"
                      onClick={() => handlePageChange(currentPage + 1)}
                      disabled={currentPage >= totalPages || loading}
                    >
                      Следующая →
                    </button>
                  </div>
                )}
              </>
            )}
          </div>
        )}
      </main>
    </div>
  );
}

export default LogsPage;
