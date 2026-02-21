import { useState, useEffect } from 'react';
import { getChannels } from '../api';
import { getAccounts } from '../api';
import './InvitingTaskForm.css';

function InvitingTaskForm({ task, onSave, onCancel }) {
  const [channels, setChannels] = useState([]);
  const [accounts, setAccounts] = useState([]);
  const [formData, setFormData] = useState({
    channel_id: task?.channel_id || '',
    pause_minutes: task?.pause_minutes || 5,
    max_invites_per_day: task?.max_invites_per_day || 20,
    account_ids: task?.accounts?.map(a => a.id) || []
  });
  const [errors, setErrors] = useState({});
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    fetchChannels();
    fetchAccounts();
  }, []);

  const fetchChannels = async () => {
    try {
      const response = await getChannels(false);
      setChannels(response.data || []);
    } catch (err) {
      console.error('Ошибка при загрузке каналов:', err);
    }
  };

  const fetchAccounts = async () => {
    try {
      const response = await getAccounts(false);
      setAccounts(response.data || []);
    } catch (err) {
      console.error('Ошибка при загрузке аккаунтов:', err);
    }
  };

  const handleChange = (e) => {
    const { name, value, type, checked } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: type === 'checkbox' ? checked : (type === 'number' ? parseInt(value) || 0 : value)
    }));
  };

  const handleAccountToggle = (accountId) => {
    setFormData(prev => {
      const accountIds = prev.account_ids || [];
      if (accountIds.includes(accountId)) {
        return {
          ...prev,
          account_ids: accountIds.filter(id => id !== accountId)
        };
      } else {
        return {
          ...prev,
          account_ids: [...accountIds, accountId]
        };
      }
    });
  };

  const validate = () => {
    const newErrors = {};
    
    if (!formData.channel_id) {
      newErrors.channel_id = 'Выберите канал';
    }
    
    if (!formData.pause_minutes || formData.pause_minutes < 1) {
      newErrors.pause_minutes = 'Пауза должна быть не менее 1 минуты';
    }
    
    if (!formData.max_invites_per_day || formData.max_invites_per_day < 1) {
      newErrors.max_invites_per_day = 'Максимум приглашений должен быть не менее 1';
    }
    
    if (!formData.account_ids || formData.account_ids.length === 0) {
      newErrors.account_ids = 'Выберите хотя бы один аккаунт';
    }
    
    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    
    if (!validate()) {
      return;
    }
    
    setLoading(true);
    try {
      await onSave(formData);
    } catch (err) {
      console.error('Ошибка при сохранении:', err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <form className="inviting-task-form" onSubmit={handleSubmit}>
      <div className="form-group">
        <label htmlFor="channel_id">Канал *</label>
        <select
          id="channel_id"
          name="channel_id"
          value={formData.channel_id}
          onChange={handleChange}
          className={errors.channel_id ? 'error' : ''}
        >
          <option value="">Выберите канал</option>
          {channels.map(channel => (
            <option key={channel.id} value={channel.id}>
              {channel.link} {channel.admin_account ? `(админ: ${channel.admin_account.phone_number})` : ''}
            </option>
          ))}
        </select>
        {errors.channel_id && <span className="error-message">{errors.channel_id}</span>}
      </div>

      <div className="form-group">
        <label htmlFor="pause_minutes">Пауза между приглашениями (минуты) *</label>
        <input
          type="number"
          id="pause_minutes"
          name="pause_minutes"
          value={formData.pause_minutes}
          onChange={handleChange}
          min="1"
          className={errors.pause_minutes ? 'error' : ''}
        />
        {errors.pause_minutes && <span className="error-message">{errors.pause_minutes}</span>}
      </div>

      <div className="form-group">
        <label htmlFor="max_invites_per_day">Максимум приглашений в день на 1 аккаунт *</label>
        <input
          type="number"
          id="max_invites_per_day"
          name="max_invites_per_day"
          value={formData.max_invites_per_day}
          onChange={handleChange}
          min="1"
          className={errors.max_invites_per_day ? 'error' : ''}
        />
        {errors.max_invites_per_day && <span className="error-message">{errors.max_invites_per_day}</span>}
      </div>

      <div className="form-group">
        <label>Аккаунты *</label>
        <div className="accounts-list">
          {accounts.map(account => (
            <label key={account.id} className="account-checkbox">
              <input
                type="checkbox"
                checked={formData.account_ids.includes(account.id)}
                onChange={() => handleAccountToggle(account.id)}
              />
              <span>
                {account.phone_number}
                {account.username && ` (@${account.username})`}
              </span>
            </label>
          ))}
        </div>
        {errors.account_ids && <span className="error-message">{errors.account_ids}</span>}
        {accounts.length === 0 && (
          <p className="info-message">Нет доступных аккаунтов. Добавьте аккаунты в разделе "Аккаунты".</p>
        )}
      </div>

      <div className="form-actions">
        <button type="submit" disabled={loading}>
          {loading ? 'Сохранение...' : (task ? 'Сохранить' : 'Создать')}
        </button>
        <button type="button" onClick={onCancel}>
          Отмена
        </button>
      </div>
    </form>
  );
}

export default InvitingTaskForm;
