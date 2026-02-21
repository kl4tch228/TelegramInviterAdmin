import { useState, useEffect } from 'react';
import './ProxyForm.css';

function ProxyForm({ proxy, onSave, onCancel }) {
  const [formData, setFormData] = useState({
    ip: '',
    port: '',
    username: '',
    password: '',
    date_expires: '',
    note: ''
  });
  const [errors, setErrors] = useState({});

  useEffect(() => {
    if (proxy) {
      setFormData({
        ip: proxy.ip || '',
        port: proxy.port || '',
        username: proxy.username || '',
        password: proxy.password || '',
        date_expires: proxy.date_expires ? new Date(proxy.date_expires).toISOString().slice(0, 16) : '',
        note: proxy.note || ''
      });
    }
  }, [proxy]);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: value
    }));
    // Очистить ошибку для этого поля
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
    
    if (!formData.ip.trim()) {
      newErrors.ip = 'IP обязателен';
    } else if (!/^(\d{1,3}\.){3}\d{1,3}$/.test(formData.ip)) {
      newErrors.ip = 'Неверный формат IP';
    }
    
    if (!formData.port) {
      newErrors.port = 'Порт обязателен';
    } else {
      const portNum = parseInt(formData.port);
      if (isNaN(portNum) || portNum < 1 || portNum > 65535) {
        newErrors.port = 'Порт должен быть от 1 до 65535';
      }
    }
    
    if (!formData.username.trim()) {
      newErrors.username = 'Логин обязателен';
    }
    
    if (!formData.password.trim()) {
      newErrors.password = 'Пароль обязателен';
    }
    
    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (validate()) {
      const submitData = {
        ...formData,
        port: parseInt(formData.port),
        date_expires: formData.date_expires ? new Date(formData.date_expires).toISOString() : null
      };
      onSave(submitData);
    }
  };

  return (
    <div className="proxy-form-overlay" onClick={onCancel}>
      <div className="proxy-form-container" onClick={(e) => e.stopPropagation()}>
        <div className="proxy-form-header">
          <h2>{proxy ? 'Редактировать прокси' : 'Добавить прокси'}</h2>
          <button className="close-btn" onClick={onCancel}>×</button>
        </div>
        
        <form onSubmit={handleSubmit} className="proxy-form">
          <div className="form-group">
            <label htmlFor="ip">IP адрес *</label>
            <input
              type="text"
              id="ip"
              name="ip"
              value={formData.ip}
              onChange={handleChange}
              className={errors.ip ? 'error' : ''}
              placeholder="192.168.1.1"
            />
            {errors.ip && <span className="error-message">{errors.ip}</span>}
          </div>

          <div className="form-group">
            <label htmlFor="port">Порт *</label>
            <input
              type="number"
              id="port"
              name="port"
              value={formData.port}
              onChange={handleChange}
              className={errors.port ? 'error' : ''}
              placeholder="8080"
              min="1"
              max="65535"
            />
            {errors.port && <span className="error-message">{errors.port}</span>}
          </div>

          <div className="form-group">
            <label htmlFor="username">Логин *</label>
            <input
              type="text"
              id="username"
              name="username"
              value={formData.username}
              onChange={handleChange}
              className={errors.username ? 'error' : ''}
              placeholder="proxy_user"
            />
            {errors.username && <span className="error-message">{errors.username}</span>}
          </div>

          <div className="form-group">
            <label htmlFor="password">Пароль *</label>
            <input
              type="text"
              id="password"
              name="password"
              value={formData.password}
              onChange={handleChange}
              className={errors.password ? 'error' : ''}
              placeholder="••••••••"
            />
            {errors.password && <span className="error-message">{errors.password}</span>}
          </div>

          <div className="form-group">
            <label htmlFor="date_expires">Дата окончания</label>
            <input
              type="datetime-local"
              id="date_expires"
              name="date_expires"
              value={formData.date_expires}
              onChange={handleChange}
            />
          </div>

          <div className="form-group">
            <label htmlFor="note">Примечание</label>
            <textarea
              id="note"
              name="note"
              value={formData.note}
              onChange={handleChange}
              rows="3"
              placeholder="Дополнительная информация"
            />
          </div>

          <div className="form-actions">
            <button type="button" onClick={onCancel} className="btn-cancel">
              Отмена
            </button>
            <button type="submit" className="btn-save">
              {proxy ? 'Сохранить' : 'Добавить'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export default ProxyForm;
