import { useState, useEffect } from 'react';
import { getProxies, createProxy, updateProxy, deleteProxy, checkProxy } from '../api';
import ProxyForm from '../components/ProxyForm';
import './ProxiesPage.css';

function ProxiesPage() {
  const [proxies, setProxies] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [visiblePasswords, setVisiblePasswords] = useState({});
  const [filterDeleted, setFilterDeleted] = useState(false);
  const [showForm, setShowForm] = useState(false);
  const [editingProxy, setEditingProxy] = useState(null);
  const [checkingProxies, setCheckingProxies] = useState({});
  const [checkResults, setCheckResults] = useState({});

  useEffect(() => {
    fetchProxies();
  }, [filterDeleted]);

  const fetchProxies = async () => {
    try {
      setLoading(true);
      const response = await getProxies(filterDeleted);
      setProxies(response.data);
      setError(null);
    } catch (err) {
      setError('Ошибка при загрузке данных');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleAdd = () => {
    setEditingProxy(null);
    setShowForm(true);
  };

  const handleEdit = (proxy) => {
    setEditingProxy(proxy);
    setShowForm(true);
  };

  const handleSave = async (formData) => {
    try {
      if (editingProxy) {
        await updateProxy(editingProxy.id, formData);
      } else {
        await createProxy(formData);
      }
      setShowForm(false);
      setEditingProxy(null);
      fetchProxies();
    } catch (err) {
      setError('Ошибка при сохранении прокси');
      console.error(err);
    }
  };

  const handleDelete = async (proxy) => {
    if (window.confirm(`Вы уверены, что хотите ${proxy.deleted ? 'восстановить' : 'удалить'} этот прокси?`)) {
      try {
        if (proxy.deleted) {
          await updateProxy(proxy.id, { deleted: false });
        } else {
          await deleteProxy(proxy.id);
        }
        fetchProxies();
      } catch (err) {
        setError('Ошибка при удалении прокси');
        console.error(err);
      }
    }
  };

  const handleCheck = async (proxy) => {
    setCheckingProxies(prev => ({ ...prev, [proxy.id]: true }));
    setCheckResults(prev => {
      const newResults = { ...prev };
      delete newResults[proxy.id];
      return newResults;
    });

    try {
      const response = await checkProxy(proxy.id);
      setCheckResults(prev => ({
        ...prev,
        [proxy.id]: response.data
      }));
    } catch (err) {
      setCheckResults(prev => ({
        ...prev,
        [proxy.id]: {
          status: 'failed',
          error: 'Ошибка при проверке прокси'
        }
      }));
    } finally {
      setCheckingProxies(prev => {
        const newState = { ...prev };
        delete newState[proxy.id];
        return newState;
      });
    }
  };

  const togglePasswordVisibility = (id) => {
    setVisiblePasswords(prev => ({
      ...prev,
      [id]: !prev[id]
    }));
  };

  const formatDate = (dateString) => {
    if (!dateString) return '—';
    const date = new Date(dateString);
    return date.toLocaleString('ru-RU', {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  return (
    <div className="page-container">
      <header className="page-header">
        <h1>Прокси</h1>
        <p>Управление списком SOCKS5 прокси</p>
      </header>

      <main className="page-main">
        {loading && <div className="loading">Загрузка...</div>}
        
        {error && (
          <div className="error">
            {error}
            <button onClick={fetchProxies}>Попробовать снова</button>
          </div>
        )}

        {!loading && !error && (
          <div className="proxies-container">
            <div className="proxies-controls">
              <div className="filter-group">
                <button
                  className={`filter-btn ${!filterDeleted ? 'active' : ''}`}
                  onClick={() => setFilterDeleted(false)}
                >
                  Активные
                </button>
                <button
                  className={`filter-btn ${filterDeleted ? 'active' : ''}`}
                  onClick={() => setFilterDeleted(true)}
                >
                  Удаленные
                </button>
              </div>
              {!filterDeleted && (
                <button className="btn-add" onClick={handleAdd}>
                  + Добавить прокси
                </button>
              )}
            </div>

            {proxies.length === 0 ? (
              <div className="empty-state">
                <p>Нет {filterDeleted ? 'удаленных' : 'активных'} прокси.</p>
              </div>
            ) : (
              <div className="proxies-table-wrapper">
                <table className="proxies-table">
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>IP</th>
                      <th>Порт</th>
                      <th>Логин</th>
                      <th>Пароль</th>
                      <th>Дата добавления</th>
                      <th>Дата окончания</th>
                      <th>Примечание</th>
                      <th>Действия</th>
                    </tr>
                  </thead>
                  <tbody>
                    {proxies.map((proxy) => (
                      <tr key={proxy.id}>
                        <td>{proxy.id}</td>
                        <td className="ip-cell">{proxy.ip}</td>
                        <td>{proxy.port}</td>
                        <td>{proxy.username}</td>
                        <td className="password-cell">
                          <span className="password-value">
                            {visiblePasswords[proxy.id] ? proxy.password : '••••••••'}
                          </span>
                          <button
                            className="toggle-password-btn"
                            onClick={() => togglePasswordVisibility(proxy.id)}
                            title={visiblePasswords[proxy.id] ? 'Скрыть пароль' : 'Показать пароль'}
                          >
                            {visiblePasswords[proxy.id] ? '👁️' : '👁️‍🗨️'}
                          </button>
                        </td>
                        <td>{formatDate(proxy.date_added)}</td>
                        <td>{formatDate(proxy.date_expires)}</td>
                        <td className="note-cell">{proxy.note || '—'}</td>
                        <td className="actions-cell">
                          <div className="actions-buttons">
                            <button
                              className="action-btn check-btn"
                              onClick={() => handleCheck(proxy)}
                              disabled={checkingProxies[proxy.id]}
                              title="Проверить прокси"
                            >
                              {checkingProxies[proxy.id] ? (
                                <span className="spinner">⟳</span>
                              ) : checkResults[proxy.id] ? (
                                checkResults[proxy.id].status === 'working' ? (
                                  <span className="check-success">✓</span>
                                ) : (
                                  <span className="check-failed">✗</span>
                                )
                              ) : (
                                'Проверить'
                              )}
                            </button>
                            {!filterDeleted && (
                              <>
                                <button
                                  className="action-btn edit-btn"
                                  onClick={() => handleEdit(proxy)}
                                  title="Редактировать"
                                >
                                  ✏️
                                </button>
                                <button
                                  className="action-btn delete-btn"
                                  onClick={() => handleDelete(proxy)}
                                  title="Удалить"
                                >
                                  🗑️
                                </button>
                              </>
                            )}
                            {filterDeleted && (
                              <button
                                className="action-btn restore-btn"
                                onClick={() => handleDelete(proxy)}
                                title="Восстановить"
                              >
                                ↻
                              </button>
                            )}
                          </div>
                          {checkResults[proxy.id] && (
                            <div className={`check-result ${checkResults[proxy.id].status}`}>
                              {checkResults[proxy.id].status === 'working' ? (
                                <span>Работает ({checkResults[proxy.id].response_time}с)</span>
                              ) : (
                                <span>{checkResults[proxy.id].error || 'Не работает'}</span>
                              )}
                            </div>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </main>

      {showForm && (
        <ProxyForm
          proxy={editingProxy}
          onSave={handleSave}
          onCancel={() => {
            setShowForm(false);
            setEditingProxy(null);
          }}
        />
      )}
    </div>
  );
}

export default ProxiesPage;
