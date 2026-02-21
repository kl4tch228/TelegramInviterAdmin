import { useState, useEffect } from 'react';
import { getAccounts } from '../api';
import './ChannelForm.css';

function ChannelForm({ channel, onSave, onCancel }) {
  const [formData, setFormData] = useState({
    link: '',
    admin_account_id: ''
  });
  const [errors, setErrors] = useState({});
  const [accounts, setAccounts] = useState([]);
  const [loadingAccounts, setLoadingAccounts] = useState(true);

  useEffect(() => {
    // Загружаем список активных аккаунтов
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
    if (channel) {
      setFormData({
        link: channel.link || '',
        admin_account_id: channel.admin_account_id || ''
      });
    } else {
      setFormData({
        link: '',
        admin_account_id: ''
      });
    }
  }, [channel]);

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
      newErrors.link = 'Ссылка на канал обязательна';
    }
    
    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (validate()) {
      const adminAccountId = formData.admin_account_id === '' ? null : (formData.admin_account_id === '0' ? null : parseInt(formData.admin_account_id));
      onSave(formData.link, adminAccountId);
    }
  };

  return (
    <div className="channel-form-overlay" onClick={onCancel}>
      <div className="channel-form-container" onClick={(e) => e.stopPropagation()}>
        <div className="channel-form-header">
          <h2>{channel ? 'Редактировать канал' : 'Добавить канал'}</h2>
          <button className="close-btn" onClick={onCancel}>×</button>
        </div>
        
        <form onSubmit={handleSubmit} className="channel-form">
          <div className="form-group">
            <label htmlFor="link">Ссылка на канал *</label>
            <input
              type="text"
              id="link"
              name="link"
              value={formData.link}
              onChange={handleChange}
              className={errors.link ? 'error' : ''}
              placeholder="@channelname или channelname или https://t.me/channelname"
            />
            {errors.link && <span className="error-message">{errors.link}</span>}
            <small className="form-hint">Можно указать username канала в любом формате (@channelname, channelname, https://t.me/channelname)</small>
          </div>

          <div className="form-group">
            <label htmlFor="admin_account_id">Аккаунт администратора</label>
            {loadingAccounts ? (
              <div>Загрузка аккаунтов...</div>
            ) : (
              <select
                id="admin_account_id"
                name="admin_account_id"
                value={formData.admin_account_id}
                onChange={handleChange}
                className={errors.admin_account_id ? 'error' : ''}
              >
                <option value="">Без администратора</option>
                {accounts.map((account) => (
                  <option key={account.id} value={account.id}>
                    {account.phone_number}
                  </option>
                ))}
              </select>
            )}
            {errors.admin_account_id && <span className="error-message">{errors.admin_account_id}</span>}
          </div>

          <div className="form-actions">
            <button type="button" onClick={onCancel} className="btn-cancel">
              Отмена
            </button>
            <button type="submit" className="btn-save">
              {channel ? 'Сохранить' : 'Добавить'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export default ChannelForm;
