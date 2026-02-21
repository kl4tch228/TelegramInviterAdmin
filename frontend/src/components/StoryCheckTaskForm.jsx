import { useState, useEffect } from 'react';
import { getAccounts } from '../api';
import './StoryCheckTaskForm.css';

function StoryCheckTaskForm({ task, onSave, onCancel }) {
  const [accounts, setAccounts] = useState([]);
  const [formData, setFormData] = useState({
    account_id: task?.account_id || '',
    max_stories_total: task?.max_stories_total || 100
  });
  const [errors, setErrors] = useState({});
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    fetchAccounts();
  }, []);

  const fetchAccounts = async () => {
    try {
      const response = await getAccounts(false);
      setAccounts(response.data || []);
    } catch (err) {
      console.error('Ошибка при загрузке аккаунтов:', err);
    }
  };

  const handleChange = (e) => {
    const { name, value, type } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: type === 'number' ? parseInt(value) || 0 : value
    }));
  };

  const validate = () => {
    const newErrors = {};
    
    if (!formData.account_id) {
      newErrors.account_id = 'Выберите аккаунт';
    }
    
    if (!formData.max_stories_total || formData.max_stories_total < 1) {
      newErrors.max_stories_total = 'Максимальное количество stories должно быть не менее 1';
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
    <form className="story-check-task-form" onSubmit={handleSubmit}>
      <div className="form-group">
        <label htmlFor="account_id">Аккаунт *</label>
        <select
          id="account_id"
          name="account_id"
          value={formData.account_id}
          onChange={handleChange}
          className={errors.account_id ? 'error' : ''}
        >
          <option value="">Выберите аккаунт</option>
          {accounts.map(account => (
            <option key={account.id} value={account.id}>
              {account.phone_number}
              {account.username && ` (@${account.username})`}
            </option>
          ))}
        </select>
        {errors.account_id && <span className="error-message">{errors.account_id}</span>}
        {accounts.length === 0 && (
          <p className="info-message">Нет доступных аккаунтов. Добавьте аккаунты в разделе "Аккаунты".</p>
        )}
      </div>

      <div className="form-group">
        <label htmlFor="max_stories_total">Максимальное общее количество найденных stories *</label>
        <input
          type="number"
          id="max_stories_total"
          name="max_stories_total"
          value={formData.max_stories_total}
          onChange={handleChange}
          min="1"
          className={errors.max_stories_total ? 'error' : ''}
        />
        <p className="form-hint">Задача остановится, когда общее количество найденных stories достигнет этого значения</p>
        {errors.max_stories_total && <span className="error-message">{errors.max_stories_total}</span>}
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

export default StoryCheckTaskForm;
