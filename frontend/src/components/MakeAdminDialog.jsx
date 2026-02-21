import { useState, useEffect } from 'react';
import { getChannels } from '../api';
import './MakeAdminDialog.css';

function MakeAdminDialog({ account, onMakeAdmin, onCancel }) {
  const [channels, setChannels] = useState([]);
  const [selectedChannelId, setSelectedChannelId] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchChannels();
  }, []);

  const fetchChannels = async () => {
    try {
      setLoading(true);
      setError(null);
      const response = await getChannels(false);
      // Фильтруем каналы, где есть главный администратор с сессией
      const validChannels = response.data.filter(
        channel => channel.admin_account && channel.admin_account.session_file_path
      );
      setChannels(validChannels);
      if (validChannels.length > 0) {
        setSelectedChannelId(validChannels[0].id);
      }
      setLoading(false);
    } catch (err) {
      setError('Ошибка при загрузке каналов');
      console.error(err);
      setLoading(false);
    }
  };

  const handleMakeAdmin = () => {
    if (selectedChannelId) {
      onMakeAdmin(parseInt(selectedChannelId));
    } else {
      alert('Пожалуйста, выберите канал');
    }
  };

  return (
    <div className="make-admin-dialog-overlay" onClick={onCancel}>
      <div className="make-admin-dialog-container" onClick={(e) => e.stopPropagation()}>
        <div className="make-admin-dialog-header">
          <h2>Добавить как администратора</h2>
          <button className="close-btn" onClick={onCancel}>×</button>
        </div>
        
        <div className="make-admin-dialog-content">
          {account && (
            <div className="account-info">
              <p><strong>Аккаунт:</strong> {account.phone_number}</p>
            </div>
          )}
          
          {loading && <div className="loading">Загрузка каналов...</div>}
          {error && <div className="error-message">{error}</div>}
          
          {!loading && !error && (
            <>
              {channels.length === 0 ? (
                <div className="error-message">
                  Нет доступных каналов. Убедитесь, что есть каналы с главным администратором, у которого есть файл сессии.
                </div>
              ) : (
                <>
                  <div className="form-group">
                    <label htmlFor="channel-select">Выберите канал:</label>
                    <select
                      id="channel-select"
                      value={selectedChannelId}
                      onChange={(e) => setSelectedChannelId(e.target.value)}
                      className="channel-select"
                    >
                      {channels.map((channel) => (
                        <option key={channel.id} value={channel.id}>
                          @{channel.link} (Главный админ: {channel.admin_account.phone_number})
                        </option>
                      ))}
                    </select>
                  </div>
                  
                  <div className="info-message">
                    <p>Аккаунт будет назначен администратором с правами только на добавление участников.</p>
                  </div>
                </>
              )}
            </>
          )}
        </div>

        <div className="make-admin-dialog-actions">
          <button onClick={onCancel} className="btn-cancel">
            Отмена
          </button>
          {!loading && !error && channels.length > 0 && (
            <button onClick={handleMakeAdmin} className="btn-make-admin" disabled={!selectedChannelId}>
              Назначить администратором
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

export default MakeAdminDialog;
