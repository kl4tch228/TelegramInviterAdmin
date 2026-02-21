import { useState, useEffect } from 'react';
import { getAccounts } from '../api';
import './SourceChatForm.css';

function SourceChatForm({ source, onSave, onCancel }) {
  const [formData, setFormData] = useState({
    link: '',
    account_id: ''
  });
  const [errors, setErrors] = useState({});
  const [accounts, setAccounts] = useState([]);
  const [loadingAccounts, setLoadingAccounts] = useState(true);

  useEffect(() => {
    const fetchAccounts = async () => {
      try {
        setLoadingAccounts(true);
        const response = await getAccounts(false);
        setAccounts(response.data || []);
      } catch (err) {
        console.error('Ошибка при загрузке аккаунтов:', err);
        setAccounts([]);
      } finally {
        setLoadingAccounts(false);
      }
    };
    fetchAccounts();
  }, []);

  useEffect(() => {
    if (source) {
      setFormData({
        link: source.link || '',
        account_id: source.account_id || ''
      });
    } else {
      setFormData({
        link: '',
        account_id: ''
      });
    }
  }, [source]);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: value
    }));
    if (errors[name]) {
      setErrors(prev => {
        const newErrors = { ...prev };
        delete newErrors[name];
        return newErrors;
      });
    }
  };

  const validate = () => {
    const newErrors = {};
    
    if (!formData.link.trim()) {
      newErrors.link = 'Ссылка на чат обязательна';
    }
    
    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (validate()) {
      const accountId = formData.account_id === '' ? null : (formData.account_id === '0' ? null : parseInt(formData.account_id));
      onSave(formData.link, accountId);
    }
  };

  return (
    <div className="source-chat-form-overlay" onClick={onCancel}>
      <div className="source-chat-form-container" onClick={(e) => e.stopPropagation()}>
        <div className="source-chat-form-header">
          <h2>{source ? 'Редактировать источник' : 'Добавить источник'}</h2>
          <button className="close-btn" onClick={onCancel}>×</button>
        </div>
        
        <form onSubmit={handleSubmit} className="source-chat-form">
          <div className="form-group">
            <label htmlFor="link">Ссылка на чат *</label>
            <input
              type="text"
              id="link"
              name="link"
              value={formData.link}
              onChange={handleChange}
              className={errors.link ? 'error' : ''}
              placeholder="@chatname или chatname или https://t.me/chatname"
            />
            {errors.link && <span className="error-message">{errors.link}</span>}
            <small className="form-hint">Можно указать username чата в любом формате (@chatname, chatname, https://t.me/chatname)</small>
          </div>

          <div className="form-group">
            <label htmlFor="account_id">Аккаунт для парсинга</label>
            {loadingAccounts ? (
              <div>Загрузка аккаунтов...</div>
            ) : (
              <select
                id="account_id"
                name="account_id"
                value={formData.account_id}
                onChange={handleChange}
                className={errors.account_id ? 'error' : ''}
              >
                <option value="">Без аккаунта</option>
                {accounts.map((account) => (
                  <option key={account.id} value={account.id}>
                    {account.phone_number} {account.username ? `(@${account.username})` : ''}
                  </option>
                ))}
              </select>
            )}
            {errors.account_id && <span className="error-message">{errors.account_id}</span>}
            <small className="form-hint">Аккаунт будет использован для получения названия чата и парсинга участников</small>
          </div>

          <div className="form-actions">
            <button type="button" onClick={onCancel} className="btn-cancel">
              Отмена
            </button>
            <button type="submit" className="btn-save">
              {source ? 'Сохранить' : 'Добавить'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export default SourceChatForm;
