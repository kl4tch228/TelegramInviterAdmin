import { useState, useEffect } from 'react';
import { getProxies, sendAuthCode, verifyAuthCode, getAccountAvatarUrl } from '../api';
import './AccountForm.css';

function AccountForm({ account, onSave, onCancel }) {
  const [authMethod, setAuthMethod] = useState('file'); // 'file' или 'api'
  const [formData, setFormData] = useState({
    phone_number: '',
    username: '',
    first_name: '',
    last_name: '',
    about: '',
    session_file: null,
    avatar_file: null,
    proxy_id: '',
    api_id: '',
    api_hash: '',
    phone_code: '',
    password: ''
  });
  const [authStep, setAuthStep] = useState(1); // 1: ввод данных, 2: код отправлен, 3: ввод кода, 4: ввод пароля
  const [phoneCodeHash, setPhoneCodeHash] = useState(null);
  const [requiresPassword, setRequiresPassword] = useState(false);
  const [errors, setErrors] = useState({});
  const [sessionFileName, setSessionFileName] = useState('');
  const [avatarFileName, setAvatarFileName] = useState('');
  const [avatarPreview, setAvatarPreview] = useState(null);
  const [proxies, setProxies] = useState([]);
  const [loadingProxies, setLoadingProxies] = useState(true);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    // Загружаем список активных прокси
    const fetchProxies = async () => {
      try {
        setLoadingProxies(true);
        const response = await getProxies(false);
        setProxies(response.data || []);
      } catch (err) {
        console.error('Ошибка при загрузке прокси:', err);
        setProxies([]);
      } finally {
        setLoadingProxies(false);
      }
    };
    fetchProxies();
  }, []);

  useEffect(() => {
    if (account) {
      setFormData({
        phone_number: account.phone_number || '',
        username: account.username || '',
        first_name: account.first_name || '',
        last_name: account.last_name || '',
        about: account.about || '',
        session_file: null,
        avatar_file: null,
        proxy_id: account.proxy_id || '',
        api_id: '',
        api_hash: '',
        phone_code: '',
        password: ''
      });
      if (account.session_file_path) {
        const fileName = account.session_file_path.split('/').pop() || account.session_file_path;
        setSessionFileName(fileName);
      }
      if (account.avatar_file_path) {
        setAvatarPreview(getAccountAvatarUrl(account.id));
      } else {
        setAvatarPreview(null);
      }
      setAvatarFileName('');
      setAuthMethod('file');
      setAuthStep(1);
    } else {
      setFormData({
        phone_number: '',
        username: '',
        first_name: '',
        last_name: '',
        about: '',
        session_file: null,
        avatar_file: null,
        proxy_id: '',
        api_id: '',
        api_hash: '',
        phone_code: '',
        password: ''
      });
      setAvatarPreview(null);
      setAvatarFileName('');
      setAuthMethod('file');
      setAuthStep(1);
      setPhoneCodeHash(null);
      setRequiresPassword(false);
    }
  }, [account]);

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

  const handleFileChange = (e) => {
    const file = e.target.files[0];
    if (file) {
      if (!file.name.endsWith('.session')) {
        setErrors(prev => ({
          ...prev,
          session_file: 'Файл должен иметь расширение .session'
        }));
        return;
      }
      if (file.size > 2 * 1024 * 1024) {
        setErrors(prev => ({
          ...prev,
          session_file: 'Размер файла не должен превышать 2 MB'
        }));
        return;
      }
      setFormData(prev => ({
        ...prev,
        session_file: file
      }));
      setSessionFileName(file.name);
      if (errors.session_file) {
        setErrors(prev => {
          const newErrors = { ...prev };
          delete newErrors.session_file;
          return newErrors;
        });
      }
    }
  };

  const handleAvatarChange = (e) => {
    const file = e.target.files[0];
    if (file) {
      const allowedExtensions = ['.jpg', '.jpeg', '.png', '.webp'];
      const fileExtension = file.name.toLowerCase().substring(file.name.lastIndexOf('.'));
      
      if (!allowedExtensions.includes(fileExtension)) {
        setErrors(prev => ({
          ...prev,
          avatar_file: 'Файл должен иметь расширение: .jpg, .jpeg, .png или .webp'
        }));
        return;
      }
      
      if (file.size > 5 * 1024 * 1024) {
        setErrors(prev => ({
          ...prev,
          avatar_file: 'Размер файла не должен превышать 5 MB'
        }));
        return;
      }
      
      setFormData(prev => ({
        ...prev,
        avatar_file: file
      }));
      setAvatarFileName(file.name);
      
      // Создаем preview
      const reader = new FileReader();
      reader.onloadend = () => {
        setAvatarPreview(reader.result);
      };
      reader.readAsDataURL(file);
      
      if (errors.avatar_file) {
        setErrors(prev => {
          const newErrors = { ...prev };
          delete newErrors.avatar_file;
          return newErrors;
        });
      }
    }
  };

  const validate = () => {
    const newErrors = {};
    
    // phone_number обязателен только для метода 'api'
    if (authMethod === 'api' && !formData.phone_number.trim()) {
      newErrors.phone_number = 'Номер телефона обязателен';
    }
    
    if (authMethod === 'api') {
      if (!formData.api_id.trim()) {
        newErrors.api_id = 'API ID обязателен';
      } else {
        const apiIdNum = parseInt(formData.api_id);
        if (isNaN(apiIdNum)) {
          newErrors.api_id = 'API ID должен быть числом';
        } else if (apiIdNum <= 0) {
          newErrors.api_id = 'API ID должен быть положительным числом';
        }
      }
      
      if (!formData.api_hash.trim()) {
        newErrors.api_hash = 'API Hash обязателен';
      } else if (formData.api_hash.trim().length < 10) {
        newErrors.api_hash = 'API Hash слишком короткий';
      }
    } else {
      // Для метода файла сессия не обязательна при редактировании
    }
    
    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSendCode = async (e) => {
    e.preventDefault();
    if (!validate()) return;
    
    setLoading(true);
    setErrors({});
    
    try {
      const proxyId = formData.proxy_id === '' ? null : (formData.proxy_id === '0' ? null : parseInt(formData.proxy_id));
      const response = await sendAuthCode(
        parseInt(formData.api_id),
        formData.api_hash,
        formData.phone_number,
        proxyId
      );
      
      setPhoneCodeHash(response.data.phone_code_hash);
      setAuthStep(3); // Переходим к вводу кода
      setErrors({});
    } catch (err) {
      setErrors({
        general: err.response?.data?.detail || 'Ошибка при отправке кода'
      });
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyCode = async (e) => {
    e.preventDefault();
    
    if (!phoneCodeHash) {
      setErrors({ general: 'Ошибка: phone_code_hash не найден' });
      return;
    }
    
    setLoading(true);
    setErrors({});
    
    try {
      const proxyId = formData.proxy_id === '' ? null : (formData.proxy_id === '0' ? null : parseInt(formData.proxy_id));
      const phoneCode = formData.phone_code || '';
      
      if (!phoneCode.trim()) {
        setErrors({ phone_code: 'Введите код подтверждения' });
        setLoading(false);
        return;
      }
      
      const response = await verifyAuthCode(
        parseInt(formData.api_id),
        formData.api_hash,
        formData.phone_number,
        phoneCode,
        phoneCodeHash,
        proxyId,
        formData.password || null
      );
      
      if (response.data.requires_password) {
        setRequiresPassword(true);
        setAuthStep(4);
        setErrors({});
      } else {
        // Успешная авторизация, аккаунт создан на сервере
        // Вызываем onSave с null, чтобы родительский компонент обновил список
        // Родительский компонент закроет форму
        onSave(null, null, null);
      }
    } catch (err) {
      console.error('Ошибка при проверке кода:', err);
      const errorDetail = err.response?.data?.detail || err.message || 'Ошибка при проверке кода';
      
      if (errorDetail.includes('пароль') || errorDetail.includes('password') || errorDetail.includes('2FA')) {
        setRequiresPassword(true);
        setAuthStep(4);
        setErrors({ password: errorDetail });
      } else if (errorDetail.includes('истек') || errorDetail.includes('expired')) {
        // Код истек, возвращаемся к шагу 1
        setAuthStep(1);
        setPhoneCodeHash(null);
        setFormData(prev => ({ ...prev, phone_code: '' }));
        setErrors({ general: errorDetail });
      } else {
        setErrors({ phone_code: errorDetail });
      }
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (authMethod === 'api') {
      if (authStep === 1) {
        handleSendCode(e);
      } else if (authStep === 2 || authStep === 3) {
        handleVerifyCode(e);
      } else if (authStep === 4) {
        handleVerifyCode(e);
      }
    } else {
      if (validate()) {
        const proxyId = formData.proxy_id === '' ? null : (formData.proxy_id === '0' ? null : parseInt(formData.proxy_id));
        if (account) {
          // При редактировании передаем все поля (phone_number не передаем, так как он readOnly)
          onSave(
            null, // phone_number не передаем при редактировании
            formData.session_file,
            proxyId,
            formData.username,
            formData.first_name,
            formData.last_name,
            null, // about не передаем, так как он readOnly
            formData.avatar_file
          );
        } else {
          // При создании через файл сессии phone_number не передаем (определяется из сессии)
          // При создании через api phone_number передается через отдельный процесс авторизации
          onSave(null, formData.session_file, proxyId);
        }
      }
    }
  };

  return (
    <div className="account-form-overlay" onClick={onCancel}>
      <div className="account-form-container" onClick={(e) => e.stopPropagation()}>
        <div className="account-form-header">
          <h2>{account ? 'Редактировать аккаунт' : 'Добавить аккаунт'}</h2>
          <button className="close-btn" onClick={onCancel}>×</button>
        </div>
        
        <form onSubmit={handleSubmit} className="account-form">
          {!account && (
            <div className="form-group">
              <label>Способ авторизации</label>
              <div className="auth-method-toggle">
                <button
                  type="button"
                  className={`toggle-btn ${authMethod === 'file' ? 'active' : ''}`}
                  onClick={() => {
                    setAuthMethod('file');
                    setAuthStep(1);
                    setPhoneCodeHash(null);
                    setRequiresPassword(false);
                    setErrors({});
                  }}
                >
                  Загрузить файл сессии
                </button>
                <button
                  type="button"
                  className={`toggle-btn ${authMethod === 'api' ? 'active' : ''}`}
                  onClick={() => {
                    setAuthMethod('api');
                    setAuthStep(1);
                    setPhoneCodeHash(null);
                    setRequiresPassword(false);
                    setErrors({});
                  }}
                >
                  Авторизация через API
                </button>
              </div>
            </div>
          )}

          {errors.general && (
            <div className="error-message general-error">
              {errors.general}
            </div>
          )}

          {authMethod === 'api' && !account ? (
            <>
              {/* Шаг 1: Ввод данных */}
              {authStep === 1 && (
                <>
                  <div className="form-group">
                    <label htmlFor="api_id">API ID *</label>
                    <input
                      type="text"
                      id="api_id"
                      name="api_id"
                      value={formData.api_id}
                      onChange={handleChange}
                      className={errors.api_id ? 'error' : ''}
                      placeholder="12345678"
                      disabled={loading}
                    />
                    {errors.api_id && <span className="error-message">{errors.api_id}</span>}
                    <small className="form-hint">Получите на https://my.telegram.org/apps</small>
                  </div>

                  <div className="form-group">
                    <label htmlFor="api_hash">API Hash *</label>
                    <input
                      type="text"
                      id="api_hash"
                      name="api_hash"
                      value={formData.api_hash}
                      onChange={handleChange}
                      className={errors.api_hash ? 'error' : ''}
                      placeholder="abcdef1234567890abcdef1234567890"
                      disabled={loading}
                    />
                    {errors.api_hash && <span className="error-message">{errors.api_hash}</span>}
                    <small className="form-hint">Получите на https://my.telegram.org/apps</small>
                  </div>

                  <div className="form-group">
                    <label htmlFor="phone_number">Номер телефона *</label>
                    <input
                      type="text"
                      id="phone_number"
                      name="phone_number"
                      value={formData.phone_number}
                      onChange={handleChange}
                      className={errors.phone_number ? 'error' : ''}
                      placeholder="+79991234567"
                      disabled={loading}
                    />
                    {errors.phone_number && <span className="error-message">{errors.phone_number}</span>}
                  </div>

                  <div className="form-group">
                    <label htmlFor="proxy_id">Прокси</label>
                    {loadingProxies ? (
                      <div>Загрузка прокси...</div>
                    ) : (
                      <select
                        id="proxy_id"
                        name="proxy_id"
                        value={formData.proxy_id}
                        onChange={handleChange}
                        className={errors.proxy_id ? 'error' : ''}
                        disabled={loading}
                      >
                        <option value="">Без прокси</option>
                        {proxies.map((proxy) => (
                          <option key={proxy.id} value={proxy.id}>
                            {proxy.ip}:{proxy.port}{proxy.note ? ` (${proxy.note})` : ''}
                          </option>
                        ))}
                      </select>
                    )}
                    {errors.proxy_id && <span className="error-message">{errors.proxy_id}</span>}
                  </div>
                </>
              )}

              {/* Шаг 3: Ввод кода */}
              {authStep === 3 && (
                <>
                  <div className="auth-info">
                    <p>Код подтверждения отправлен на номер {formData.phone_number}</p>
                    <p>Проверьте Telegram и введите код ниже</p>
                  </div>

                  <div className="form-group">
                    <label htmlFor="phone_code">Код подтверждения *</label>
                    <input
                      type="text"
                      id="phone_code"
                      name="phone_code"
                      value={formData.phone_code || ''}
                      onChange={(e) => setFormData(prev => ({ ...prev, phone_code: e.target.value }))}
                      className={errors.phone_code ? 'error' : ''}
                      placeholder="12345"
                      disabled={loading}
                      autoFocus
                    />
                    {errors.phone_code && <span className="error-message">{errors.phone_code}</span>}
                  </div>
                </>
              )}

              {/* Шаг 4: Ввод пароля 2FA */}
              {authStep === 4 && (
                <>
                  <div className="auth-info">
                    <p>Требуется пароль двухфакторной аутентификации</p>
                  </div>

                  <div className="form-group">
                    <label htmlFor="password">Пароль 2FA *</label>
                    <input
                      type="password"
                      id="password"
                      name="password"
                      value={formData.password || ''}
                      onChange={(e) => setFormData(prev => ({ ...prev, password: e.target.value }))}
                      className={errors.password ? 'error' : ''}
                      placeholder="Введите пароль"
                      disabled={loading}
                      autoFocus
                    />
                    {errors.password && <span className="error-message">{errors.password}</span>}
                  </div>
                </>
              )}
            </>
          ) : (
            <>
              {/* Обычная форма с файлом сессии */}
              {/* Поле телефона убрано при создании через файл сессии - телефон определяется из сессии */}
              
              <div className="form-group">
                <label htmlFor="proxy_id">Прокси</label>
                {loadingProxies ? (
                  <div>Загрузка прокси...</div>
                ) : (
                  <select
                    id="proxy_id"
                    name="proxy_id"
                    value={formData.proxy_id}
                    onChange={handleChange}
                    className={errors.proxy_id ? 'error' : ''}
                    disabled={loading}
                  >
                    <option value="">Без прокси</option>
                    {proxies.map((proxy) => (
                      <option key={proxy.id} value={proxy.id}>
                        {proxy.ip}:{proxy.port}{proxy.note ? ` (${proxy.note})` : ''}
                      </option>
                    ))}
                  </select>
                )}
                {errors.proxy_id && <span className="error-message">{errors.proxy_id}</span>}
              </div>

              <div className="form-group">
                <label htmlFor="session_file">Файл сессии (.session)</label>
                {account && account.session_file_path && !formData.session_file && (
                  <div className="current-file">
                    <span>Текущий файл: {sessionFileName}</span>
                  </div>
                )}
                <input
                  type="file"
                  id="session_file"
                  name="session_file"
                  onChange={handleFileChange}
                  accept=".session"
                  className={errors.session_file ? 'error' : ''}
                  disabled={loading}
                />
                {sessionFileName && formData.session_file && (
                  <div className="selected-file">
                    Выбран: {sessionFileName}
                  </div>
                )}
                {errors.session_file && <span className="error-message">{errors.session_file}</span>}
              </div>

              {/* Поля редактирования профиля (только при редактировании) */}
              {account && (
                <>
                  <div className="form-group">
                    <label htmlFor="phone_number">Номер телефона</label>
                    <input
                      type="text"
                      id="phone_number"
                      name="phone_number"
                      value={formData.phone_number}
                      readOnly
                      className="readonly-field"
                      placeholder="+79991234567"
                      disabled={loading}
                    />
                  </div>

                  <div className="form-group">
                    <label htmlFor="username">Username</label>
                    <input
                      type="text"
                      id="username"
                      name="username"
                      value={formData.username}
                      onChange={handleChange}
                      className={errors.username ? 'error' : ''}
                      placeholder="@username"
                      disabled={loading}
                    />
                    {errors.username && <span className="error-message">{errors.username}</span>}
                  </div>

                  <div className="form-group">
                    <label htmlFor="first_name">Имя</label>
                    <input
                      type="text"
                      id="first_name"
                      name="first_name"
                      value={formData.first_name}
                      onChange={handleChange}
                      className={errors.first_name ? 'error' : ''}
                      placeholder="Имя"
                      disabled={loading}
                    />
                    {errors.first_name && <span className="error-message">{errors.first_name}</span>}
                  </div>

                  <div className="form-group">
                    <label htmlFor="last_name">Фамилия</label>
                    <input
                      type="text"
                      id="last_name"
                      name="last_name"
                      value={formData.last_name}
                      onChange={handleChange}
                      className={errors.last_name ? 'error' : ''}
                      placeholder="Фамилия"
                      disabled={loading}
                    />
                    {errors.last_name && <span className="error-message">{errors.last_name}</span>}
                  </div>

                  <div className="form-group">
                    <label htmlFor="about">Био</label>
                    <textarea
                      id="about"
                      name="about"
                      value={formData.about}
                      readOnly
                      className={`readonly-field ${errors.about ? 'error' : ''}`}
                      placeholder="О себе..."
                      rows="3"
                      disabled={loading}
                    />
                    {errors.about && <span className="error-message">{errors.about}</span>}
                  </div>

                  <div className="form-group">
                    <label htmlFor="avatar_file">Аватарка</label>
                    {avatarPreview && (
                      <div className="avatar-preview">
                        <img src={avatarPreview} alt="Avatar preview" className="avatar-preview-img" />
                      </div>
                    )}
                    <input
                      type="file"
                      id="avatar_file"
                      name="avatar_file"
                      onChange={handleAvatarChange}
                      accept=".jpg,.jpeg,.png,.webp"
                      className={errors.avatar_file ? 'error' : ''}
                      disabled={loading}
                    />
                    {avatarFileName && (
                      <div className="selected-file">
                        Выбран: {avatarFileName}
                      </div>
                    )}
                    {errors.avatar_file && <span className="error-message">{errors.avatar_file}</span>}
                    <small className="form-hint">Форматы: JPG, PNG, WebP. Максимальный размер: 5 MB</small>
                  </div>
                </>
              )}
            </>
          )}

          <div className="form-actions">
            {authMethod === 'api' && !account && (authStep === 3 || authStep === 4) && (
              <button
                type="button"
                onClick={() => {
                  if (authStep === 4) {
                    setAuthStep(3);
                    setRequiresPassword(false);
                    setFormData(prev => ({ ...prev, password: '' }));
                  } else {
                    setAuthStep(1);
                    setPhoneCodeHash(null);
                    setRequiresPassword(false);
                    setFormData(prev => ({ ...prev, phone_code: '', password: '' }));
                  }
                  setErrors({});
                }}
                className="btn-back"
                disabled={loading}
              >
                Назад
              </button>
            )}
            <button type="button" onClick={onCancel} className="btn-cancel" disabled={loading}>
              Отмена
            </button>
            <button type="submit" className="btn-save" disabled={loading}>
              {loading ? 'Обработка...' : 
               authMethod === 'api' && !account ? (
                 authStep === 1 ? 'Отправить код' :
                 authStep === 3 ? 'Подтвердить' :
                 authStep === 4 ? 'Войти' : 'Добавить'
               ) : (
                 account ? 'Сохранить' : 'Добавить'
               )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export default AccountForm;
