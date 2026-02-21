import { useState, useEffect } from 'react';
import { getChannels, createChannel, updateChannel, deleteChannel } from '../api';
import ChannelForm from '../components/ChannelForm';
import './ChannelsPage.css';

function ChannelsPage() {
  const [channels, setChannels] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [filterDeleted, setFilterDeleted] = useState(false);
  const [showForm, setShowForm] = useState(false);
  const [editingChannel, setEditingChannel] = useState(null);

  useEffect(() => {
    fetchChannels();
  }, [filterDeleted]);

  const fetchChannels = async () => {
    try {
      setLoading(true);
      const response = await getChannels(filterDeleted);
      setChannels(response.data);
      setError(null);
    } catch (err) {
      setError('Ошибка при загрузке данных');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleAdd = () => {
    setEditingChannel(null);
    setShowForm(true);
  };

  const handleEdit = (channel) => {
    setEditingChannel(channel);
    setShowForm(true);
  };

  const handleSave = async (link, adminAccountId) => {
    try {
      if (editingChannel) {
        await updateChannel(editingChannel.id, link, adminAccountId);
      } else {
        await createChannel(link, adminAccountId);
      }
      setShowForm(false);
      setEditingChannel(null);
      fetchChannels();
    } catch (err) {
      setError('Ошибка при сохранении канала');
      console.error(err);
    }
  };

  const handleDelete = async (channel) => {
    if (window.confirm(`Вы уверены, что хотите ${channel.deleted ? 'восстановить' : 'удалить'} этот канал?`)) {
      try {
        if (channel.deleted) {
          await updateChannel(channel.id, null, null, false);
        } else {
          await deleteChannel(channel.id);
        }
        fetchChannels();
      } catch (err) {
        setError('Ошибка при удалении канала');
        console.error(err);
      }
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
        <h1>Каналы</h1>
        <p>Управление Telegram каналами</p>
      </header>

      <main className="page-main">
        {loading && <div className="loading">Загрузка...</div>}
        
        {error && (
          <div className="error">
            {error}
            <button onClick={fetchChannels}>Попробовать снова</button>
          </div>
        )}

        {!loading && !error && (
          <div className="channels-container">
            <div className="channels-controls">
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
                  + Добавить канал
                </button>
              )}
            </div>

            {channels.length === 0 ? (
              <div className="empty-state">
                <p>Нет {filterDeleted ? 'удаленных' : 'активных'} каналов.</p>
              </div>
            ) : (
              <div className="channels-table-wrapper">
                <table className="channels-table">
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Ссылка</th>
                      <th>Аккаунт администратора</th>
                      <th>Дата добавления</th>
                      <th>Действия</th>
                    </tr>
                  </thead>
                  <tbody>
                    {channels.map((channel) => (
                      <tr key={channel.id}>
                        <td>{channel.id}</td>
                        <td className="link-cell">@{channel.link}</td>
                        <td className="admin-cell">
                          {channel.admin_account ? (
                            <span>{channel.admin_account.phone_number}</span>
                          ) : (
                            <span className="no-admin">—</span>
                          )}
                        </td>
                        <td>{formatDate(channel.date_added)}</td>
                        <td className="actions-cell">
                          <div className="actions-buttons">
                            {!filterDeleted && (
                              <>
                                <button
                                  className="action-btn edit-btn"
                                  onClick={() => handleEdit(channel)}
                                  title="Редактировать"
                                >
                                  ✏️
                                </button>
                                <button
                                  className="action-btn delete-btn"
                                  onClick={() => handleDelete(channel)}
                                  title="Удалить"
                                >
                                  🗑️
                                </button>
                              </>
                            )}
                            {filterDeleted && (
                              <button
                                className="action-btn restore-btn"
                                onClick={() => handleDelete(channel)}
                                title="Восстановить"
                              >
                                ↻
                              </button>
                            )}
                          </div>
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
        <ChannelForm
          channel={editingChannel}
          onSave={handleSave}
          onCancel={() => {
            setShowForm(false);
            setEditingChannel(null);
          }}
        />
      )}
    </div>
  );
}

export default ChannelsPage;
