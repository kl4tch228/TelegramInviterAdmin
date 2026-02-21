import { useState, useEffect } from 'react';
import { getAccounts, getChannels } from '../api';
import './SyncDialog.css';

function SyncDialog({ onSync, onCancel }) {
  const [accounts, setAccounts] = useState([]);
  const [channels, setChannels] = useState([]);
  const [selectedAccountId, setSelectedAccountId] = useState(null);
  const [selectedChannelId, setSelectedChannelId] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      setLoading(true);
      const [accountsResponse, channelsResponse] = await Promise.all([
        getAccounts(false),
        getChannels(false)
      ]);
      
      const accountsWithSession = accountsResponse.data.filter(acc => acc.session_file_path);
      setAccounts(accountsWithSession);
      if (accountsWithSession.length > 0) {
        setSelectedAccountId(accountsWithSession[0].id);
      }
      
      setChannels(channelsResponse.data || []);
      if (channelsResponse.data && channelsResponse.data.length > 0) {
        setSelectedChannelId(channelsResponse.data[0].id);
      }
      
      setLoading(false);
    } catch (err) {
      console.error('Ошибка при загрузке данных:', err);
      setLoading(false);
    }
  };

  const handleSync = () => {
    if (selectedAccountId) {
      onSync(selectedAccountId, selectedChannelId);
    }
  };

  return (
    <div className="sync-dialog-overlay" onClick={onCancel}>
      <div className="sync-dialog-container" onClick={(e) => e.stopPropagation()}>
        <div className="sync-dialog-header">
          <h2>Синхронизация пользователей</h2>
          <button className="close-btn" onClick={onCancel}>×</button>
        </div>
        
        <div className="sync-dialog-content">
          {loading ? (
            <div className="loading">Загрузка данных...</div>
          ) : accounts.length === 0 ? (
            <div className="error-message">
              Нет доступных аккаунтов с файлами сессии
            </div>
          ) : channels.length === 0 ? (
            <div className="error-message">
              Нет доступных каналов. Сначала создайте канал в разделе "Каналы".
            </div>
          ) : (
            <>
              <div className="form-group">
                <label htmlFor="channel">Выберите канал:</label>
                <select
                  id="channel"
                  value={selectedChannelId || ''}
                  onChange={(e) => setSelectedChannelId(e.target.value === '' ? null : parseInt(e.target.value))}
                  className="channel-select"
                >
                  {channels.map((channel) => (
                    <option key={channel.id} value={channel.id}>
                      @{channel.link}
                    </option>
                  ))}
                </select>
              </div>
              <div className="form-group">
                <label htmlFor="account">Выберите аккаунт:</label>
                <select
                  id="account"
                  value={selectedAccountId || ''}
                  onChange={(e) => setSelectedAccountId(parseInt(e.target.value))}
                  className="account-select"
                >
                  {accounts.map((account) => (
                    <option key={account.id} value={account.id}>
                      {account.phone_number}
                    </option>
                  ))}
                </select>
              </div>
              <div className="sync-info">
                <p>Будут синхронизированы пользователи выбранного канала</p>
              </div>
            </>
          )}
        </div>

        <div className="sync-dialog-actions">
          <button onClick={onCancel} className="btn-cancel">
            Отмена
          </button>
          {accounts.length > 0 && channels.length > 0 && (
            <button onClick={handleSync} className="btn-sync" disabled={!selectedAccountId || !selectedChannelId}>
              Синхронизировать
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

export default SyncDialog;
