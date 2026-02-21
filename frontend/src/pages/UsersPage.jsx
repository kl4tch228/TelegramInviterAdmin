import { useState, useEffect } from 'react';
import { getUsers, syncUsers, getUsersStats, getChannels } from '../api';
import { getAccounts } from '../api';
import SyncDialog from '../components/SyncDialog';
import './UsersPage.css';

function UsersPage() {
  const [users, setUsers] = useState([]);
  const [stats, setStats] = useState({ total: 0, active: 0, unsubscribed: 0 });
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState(null);
  const [filterUnsubscribed, setFilterUnsubscribed] = useState(null);
  const [filterChannelId, setFilterChannelId] = useState(null);
  const [channels, setChannels] = useState([]);
  const [showSyncDialog, setShowSyncDialog] = useState(false);
  const [lastSyncTime, setLastSyncTime] = useState(null);

  useEffect(() => {
    // Загружаем список каналов
    const fetchChannels = async () => {
      try {
        const response = await getChannels(false);
        setChannels(response.data || []);
      } catch (err) {
        console.error('Ошибка при загрузке каналов:', err);
        setChannels([]);
      }
    };
    fetchChannels();
  }, []);

  useEffect(() => {
    fetchUsers();
    fetchStats();
  }, [filterUnsubscribed, filterChannelId]);

  const fetchUsers = async () => {
    try {
      setLoading(true);
      const response = await getUsers(filterUnsubscribed, filterChannelId);
      setUsers(response.data);
      setError(null);
    } catch (err) {
      setError('Ошибка при загрузке данных');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const fetchStats = async () => {
    try {
      const response = await getUsersStats(filterChannelId);
      setStats(response.data);
    } catch (err) {
      console.error('Ошибка при загрузке статистики:', err);
    }
  };

  const handleSync = async (accountId, channelId) => {
    setShowSyncDialog(false);
    setSyncing(true);
    setError(null);
    try {
      await syncUsers(accountId, channelId);
      setLastSyncTime(new Date());
      // Обновляем фильтр по каналу, если был выбран канал
      if (channelId) {
        setFilterChannelId(channelId);
      }
      await fetchUsers();
      await fetchStats();
    } catch (err) {
      setError('Ошибка при синхронизации');
      console.error(err);
    } finally {
      setSyncing(false);
    }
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
        <h1>Пользователи</h1>
        <p>Управление пользователями каналов</p>
      </header>

      <main className="page-main">
        {loading && <div className="loading">Загрузка...</div>}
        
        {error && (
          <div className="error">
            {error}
            <button onClick={fetchUsers}>Попробовать снова</button>
          </div>
        )}

        {!loading && !error && (
          <div className="users-container">
            <div className="users-stats">
              <div className="stat-card">
                <div className="stat-value">{stats.total}</div>
                <div className="stat-label">Всего</div>
              </div>
              <div className="stat-card active">
                <div className="stat-value">{stats.active}</div>
                <div className="stat-label">Активных</div>
              </div>
              <div className="stat-card unsubscribed">
                <div className="stat-value">{stats.unsubscribed}</div>
                <div className="stat-label">Отписанных</div>
              </div>
            </div>

            <div className="users-controls">
              <div className="filter-group">
                <select
                  className="channel-filter-select"
                  value={filterChannelId || ''}
                  onChange={(e) => setFilterChannelId(e.target.value === '' ? null : parseInt(e.target.value))}
                >
                  <option value="">Все каналы</option>
                  {channels.map((channel) => (
                    <option key={channel.id} value={channel.id}>
                      @{channel.link}
                    </option>
                  ))}
                </select>
                <button
                  className={`filter-btn ${filterUnsubscribed === null ? 'active' : ''}`}
                  onClick={() => setFilterUnsubscribed(null)}
                >
                  Все
                </button>
                <button
                  className={`filter-btn ${filterUnsubscribed === false ? 'active' : ''}`}
                  onClick={() => setFilterUnsubscribed(false)}
                >
                  Активные
                </button>
                <button
                  className={`filter-btn ${filterUnsubscribed === true ? 'active' : ''}`}
                  onClick={() => setFilterUnsubscribed(true)}
                >
                  Отписанные
                </button>
              </div>
              <div className="sync-controls">
                {lastSyncTime && (
                  <span className="last-sync">
                    Последняя синхронизация: {formatDate(lastSyncTime)}
                  </span>
                )}
                <button
                  className="btn-sync"
                  onClick={() => setShowSyncDialog(true)}
                  disabled={syncing}
                >
                  {syncing ? 'Синхронизация...' : 'Синхронизировать'}
                </button>
              </div>
            </div>

            {users.length === 0 ? (
              <div className="empty-state">
                <p>Нет пользователей. Запустите синхронизацию для получения списка.</p>
              </div>
            ) : (
              <div className="users-table-wrapper">
                <table className="users-table">
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Telegram User ID</th>
                      <th>Дата добавления</th>
                      <th>Дата отписки</th>
                      <th>Статус</th>
                    </tr>
                  </thead>
                  <tbody>
                    {users.map((user) => (
                      <tr key={user.id}>
                        <td>{user.id}</td>
                        <td className="user-id-cell">{user.user_id}</td>
                        <td>{formatDate(user.date_added)}</td>
                        <td>{formatDate(user.date_unsubscribed)}</td>
                        <td>
                          {user.date_unsubscribed ? (
                            <span className="status-badge unsubscribed">Отписан</span>
                          ) : (
                            <span className="status-badge active">Активен</span>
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

      {showSyncDialog && (
        <SyncDialog
          onSync={handleSync}
          onCancel={() => setShowSyncDialog(false)}
        />
      )}
    </div>
  );
}

export default UsersPage;
