import { useState, useEffect } from 'react';
import { getAccounts } from '../api';
import './ParseDialog.css';

function ParseDialog({ sourceChats, onParse, onCancel }) {
  const [accounts, setAccounts] = useState([]);
  const [selectedAccountId, setSelectedAccountId] = useState(null);
  const [selectedSourceIds, setSelectedSourceIds] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchAccounts = async () => {
      try {
        setLoading(true);
        const response = await getAccounts(false);
        const accountsWithSession = response.data.filter(acc => acc.session_file_path);
        setAccounts(accountsWithSession);
        if (accountsWithSession.length > 0) {
          setSelectedAccountId(accountsWithSession[0].id);
        }
        setLoading(false);
      } catch (err) {
        console.error('Ошибка при загрузке аккаунтов:', err);
        setLoading(false);
      }
    };
    fetchAccounts();
  }, []);

  useEffect(() => {
    // По умолчанию выбираем все источники
    if (sourceChats.length > 0) {
      setSelectedSourceIds(sourceChats.map(s => s.id));
    }
  }, [sourceChats]);

  const handleSourceToggle = (sourceId) => {
    setSelectedSourceIds(prev => {
      if (prev.includes(sourceId)) {
        return prev.filter(id => id !== sourceId);
      } else {
        return [...prev, sourceId];
      }
    });
  };

  const handleSelectAll = () => {
    if (selectedSourceIds.length === sourceChats.length) {
      setSelectedSourceIds([]);
    } else {
      setSelectedSourceIds(sourceChats.map(s => s.id));
    }
  };

  const handleParse = () => {
    if (selectedAccountId && selectedSourceIds.length > 0) {
      onParse(selectedAccountId, selectedSourceIds);
    }
  };

  return (
    <div className="parse-dialog-overlay" onClick={onCancel}>
      <div className="parse-dialog-container" onClick={(e) => e.stopPropagation()}>
        <div className="parse-dialog-header">
          <h2>Парсинг подписчиков</h2>
          <button className="close-btn" onClick={onCancel}>×</button>
        </div>
        
        <div className="parse-dialog-content">
          {loading ? (
            <div className="loading">Загрузка данных...</div>
          ) : accounts.length === 0 ? (
            <div className="error-message">
              Нет доступных аккаунтов с файлами сессии
            </div>
          ) : sourceChats.length === 0 ? (
            <div className="error-message">
              Нет доступных источников. Сначала добавьте источник.
            </div>
          ) : (
            <>
              <div className="form-group">
                <label htmlFor="account">Выберите аккаунт для парсинга:</label>
                <select
                  id="account"
                  value={selectedAccountId || ''}
                  onChange={(e) => setSelectedAccountId(parseInt(e.target.value))}
                  className="account-select"
                >
                  {accounts.map((account) => (
                    <option key={account.id} value={account.id}>
                      {account.phone_number} {account.username ? `(@${account.username})` : ''}
                    </option>
                  ))}
                </select>
              </div>

              <div className="form-group">
                <div className="sources-header">
                  <label>Выберите источники для парсинга:</label>
                  <button
                    type="button"
                    className="btn-select-all"
                    onClick={handleSelectAll}
                  >
                    {selectedSourceIds.length === sourceChats.length ? 'Снять все' : 'Выбрать все'}
                  </button>
                </div>
                <div className="sources-list">
                  {sourceChats.map((source) => (
                    <label key={source.id} className="source-checkbox-label">
                      <input
                        type="checkbox"
                        checked={selectedSourceIds.includes(source.id)}
                        onChange={() => handleSourceToggle(source.id)}
                      />
                      <span className="source-name">
                        {source.title || source.link}
                      </span>
                      <span className="source-link-hint">@{source.link}</span>
                    </label>
                  ))}
                </div>
              </div>

              <div className="parse-info">
                <p>Будут обработаны участники выбранных источников</p>
                <p className="parse-count">
                  Выбрано источников: {selectedSourceIds.length} из {sourceChats.length}
                </p>
              </div>
            </>
          )}
        </div>

        <div className="parse-dialog-actions">
          <button onClick={onCancel} className="btn-cancel">
            Отмена
          </button>
          {accounts.length > 0 && sourceChats.length > 0 && (
            <button
              onClick={handleParse}
              className="btn-parse"
              disabled={!selectedAccountId || selectedSourceIds.length === 0}
            >
              Начать парсинг
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

export default ParseDialog;
