import { useState, useEffect } from 'react';
import { getAccounts, createAccount, updateAccount, deleteAccount, downloadSession, makeAccountAdmin, updateAccountInfo, getAccountAvatarUrl } from '../api';
import axios from 'axios';
import AccountForm from '../components/AccountForm';
import MakeAdminDialog from '../components/MakeAdminDialog';
import './AccountsPage.css';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8001';

function AccountsPage() {
  const [accounts, setAccounts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [filterDeleted, setFilterDeleted] = useState(false);
  const [showForm, setShowForm] = useState(false);
  const [editingAccount, setEditingAccount] = useState(null);
  const [showMakeAdminDialog, setShowMakeAdminDialog] = useState(false);
  const [selectedAccountForAdmin, setSelectedAccountForAdmin] = useState(null);
  const [expandedAccounts, setExpandedAccounts] = useState(new Set());

  useEffect(() => {
    fetchAccounts();
  }, [filterDeleted]);

  const fetchAccounts = async () => {
    try {
      setLoading(true);
      const response = await getAccounts(filterDeleted);
      setAccounts(response.data);
      setError(null);
    } catch (err) {
      setError('Ошибка при загрузке данных');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleAdd = () => {
    setEditingAccount(null);
    setShowForm(true);
  };

  const handleEdit = (account) => {
    setEditingAccount(account);
    setShowForm(true);
  };

  const handleSave = async (
    phoneNumber, 
    sessionFile, 
    proxyId, 
    username = null,
    firstName = null,
    lastName = null,
    about = null,
    avatarFile = null
  ) => {
    try {
      // Если все параметры null, значит аккаунт уже создан через API авторизацию
      if (phoneNumber === null && sessionFile === null && proxyId === null) {
        // Просто обновляем список и закрываем форму
        setShowForm(false);
        setEditingAccount(null);
        fetchAccounts();
        return;
      }
      
      if (editingAccount) {
        await updateAccount(
          editingAccount.id, 
          phoneNumber, 
          sessionFile, 
          proxyId,
          null, // deleted
          username,
          firstName,
          lastName,
          about,
          avatarFile
        );
      } else {
        await createAccount(phoneNumber, sessionFile, proxyId);
      }
      setShowForm(false);
      setEditingAccount(null);
      fetchAccounts();
    } catch (err) {
      setError('Ошибка при сохранении аккаунта');
      console.error(err);
    }
  };

  const handleDelete = async (account) => {
    if (window.confirm(`Вы уверены, что хотите ${account.deleted ? 'восстановить' : 'удалить'} этот аккаунт?`)) {
      try {
        if (account.deleted) {
          // Восстанавливаем аккаунт
          await updateAccount(account.id, account.phone_number, null, account.proxy_id || null, false);
        } else {
          await deleteAccount(account.id);
        }
        fetchAccounts();
      } catch (err) {
        setError('Ошибка при удалении аккаунта');
        console.error(err);
      }
    }
  };

  const handleDownloadSession = async (account) => {
    try {
      const response = await downloadSession(account.id);
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `account_${account.id}.session`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setError('Ошибка при скачивании файла сессии');
      console.error(err);
    }
  };

  const handleMakeAdminClick = (account) => {
    setSelectedAccountForAdmin(account);
    setShowMakeAdminDialog(true);
  };

  const handleMakeAdmin = async (channelId) => {
    if (!selectedAccountForAdmin) return;
    
    try {
      setError(null);
      await makeAccountAdmin(selectedAccountForAdmin.id, channelId);
      setShowMakeAdminDialog(false);
      setSelectedAccountForAdmin(null);
      alert('Аккаунт успешно назначен администратором канала');
      fetchAccounts(); // Обновляем список аккаунтов
    } catch (err) {
      const errorMsg = err.response?.data?.detail || 'Ошибка при назначении администратора';
      setError(errorMsg);
      console.error(err);
    }
  };

  const handleUpdateInfo = async (account) => {
    try {
      setError(null);
      await updateAccountInfo(account.id);
      alert('Информация об аккаунте успешно обновлена');
      fetchAccounts();
    } catch (err) {
      const errorMsg = err.response?.data?.detail || 'Ошибка при обновлении информации';
      setError(errorMsg);
      console.error(err);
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

  const toggleAccountExpand = (accountId) => {
    setExpandedAccounts(prev => {
      const newSet = new Set(prev);
      if (newSet.has(accountId)) {
        newSet.delete(accountId);
      } else {
        newSet.add(accountId);
      }
      return newSet;
    });
  };

  return (
    <div className="page-container">
      <header className="page-header">
        <h1>Аккаунты</h1>
        <p>Управление Telegram аккаунтами</p>
      </header>

      <main className="page-main">
        {loading && <div className="loading">Загрузка...</div>}
        
        {error && (
          <div className="error">
            {error}
            <button onClick={fetchAccounts}>Попробовать снова</button>
          </div>
        )}

        {!loading && !error && (
          <div className="accounts-container">
            <div className="accounts-controls">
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
                  + Добавить аккаунт
                </button>
              )}
            </div>

            {accounts.length === 0 ? (
              <div className="empty-state">
                <p>Нет {filterDeleted ? 'удаленных' : 'активных'} аккаунтов.</p>
              </div>
            ) : (
              <div className="accounts-table-wrapper">
                <table className="accounts-table">
                  <thead>
                    <tr>
                      <th>Аватарка</th>
                      <th>ID</th>
                      <th>Номер телефона</th>
                      <th>Имя</th>
                      <th>Фамилия</th>
                      <th>Username</th>
                      <th>Био</th>
                      <th>Дата добавления</th>
                      <th>Прокси</th>
                      <th>Файл сессии</th>
                      <th>Админ</th>
                      <th>Действия</th>
                    </tr>
                  </thead>
                  <tbody>
                    {accounts.map((account) => {
                      const isExpanded = expandedAccounts.has(account.id);
                      const adminChannels = account.admin_channels || [];
                      const adminChannelsCount = adminChannels.filter(ch => !ch.deleted).length;
                      
                      return (
                        <>
                          <tr 
                            key={account.id}
                            className={isExpanded ? 'expanded' : ''}
                            onClick={() => toggleAccountExpand(account.id)}
                            style={{ cursor: 'pointer' }}
                          >
                            <td className="avatar-cell">
                              {account.avatar_file_path ? (
                                <img 
                                  src={getAccountAvatarUrl(account.id)} 
                                  alt="Avatar" 
                                  className="avatar-img"
                                  onError={(e) => {
                                    e.target.style.display = 'none';
                                    e.target.nextSibling.style.display = 'inline-block';
                                  }}
                                />
                              ) : null}
                              <span className="avatar-placeholder" style={{ display: account.avatar_file_path ? 'none' : 'inline-block' }}>
                                👤
                              </span>
                            </td>
                            <td>{account.id}</td>
                            <td className="phone-cell">{account.phone_number}</td>
                            <td className="first-name-cell">
                              {account.first_name || <span className="text-missing">—</span>}
                            </td>
                            <td className="last-name-cell">
                              {account.last_name || <span className="text-missing">—</span>}
                            </td>
                            <td className="username-cell">
                              {account.username ? (
                                <span className="username-exists">@{account.username}</span>
                              ) : (
                                <span className="username-missing">—</span>
                              )}
                            </td>
                            <td className="about-cell">
                              {account.about ? (
                                <span className="about-text" title={account.about}>
                                  {account.about.length > 50 ? `${account.about.substring(0, 50)}...` : account.about}
                                </span>
                              ) : (
                                <span className="text-missing">—</span>
                              )}
                            </td>
                            <td>{formatDate(account.date_added)}</td>
                            <td className="proxy-cell">
                              {account.proxy ? (
                                <span className="proxy-info">
                                  {account.proxy.ip}:{account.proxy.port}
                                  {account.proxy.note ? ` (${account.proxy.note})` : ''}
                                </span>
                              ) : (
                                <span className="proxy-none">—</span>
                              )}
                            </td>
                            <td className="session-cell">
                              {account.session_file_path ? (
                                <span className="session-exists">✓ Есть</span>
                              ) : (
                                <span className="session-missing">— Нет</span>
                              )}
                            </td>
                            <td className="admin-cell">
                              {adminChannelsCount > 0 ? (
                                <span className="admin-badge">
                                  {adminChannelsCount} {adminChannelsCount === 1 ? 'канал' : adminChannelsCount < 5 ? 'канала' : 'каналов'}
                                  <span className="expand-icon">{isExpanded ? '▼' : '▶'}</span>
                                </span>
                              ) : (
                                <span className="admin-none">—</span>
                              )}
                            </td>
                            <td className="actions-cell" onClick={(e) => e.stopPropagation()}>
                              <div className="actions-buttons">
                            {account.session_file_path && (
                              <>
                                <button
                                  className="action-btn update-info-btn"
                                  onClick={() => handleUpdateInfo(account)}
                                  title="Обновить информацию"
                                >
                                  🔄
                                </button>
                                <button
                                  className="action-btn download-btn"
                                  onClick={() => handleDownloadSession(account)}
                                  title="Скачать файл сессии"
                                >
                                  ⬇️
                                </button>
                                {!filterDeleted && (
                                  <button
                                    className="action-btn admin-btn"
                                    onClick={() => handleMakeAdminClick(account)}
                                    title="Добавить как администратора"
                                  >
                                    👑
                                  </button>
                                )}
                              </>
                            )}
                            {!filterDeleted && (
                              <>
                                <button
                                  className="action-btn edit-btn"
                                  onClick={() => handleEdit(account)}
                                  title="Редактировать"
                                >
                                  ✏️
                                </button>
                                <button
                                  className="action-btn delete-btn"
                                  onClick={() => handleDelete(account)}
                                  title="Удалить"
                                >
                                  🗑️
                                </button>
                              </>
                            )}
                            {filterDeleted && (
                              <button
                                className="action-btn restore-btn"
                                onClick={() => handleDelete(account)}
                                title="Восстановить"
                              >
                                ↻
                              </button>
                            )}
                              </div>
                            </td>
                          </tr>
                      {isExpanded && adminChannelsCount > 0 && (
                        <tr className="expanded-row">
                          <td colSpan="12">
                            <div className="admin-channels-detail">
                              <h4>Каналы, где аккаунт является администратором:</h4>
                              <ul className="channels-list">
                                {adminChannels.filter(ch => !ch.deleted).map(channel => (
                                  <li key={channel.id}>
                                    <span className="channel-link">{channel.link}</span>
                                    {channel.admin_account && channel.admin_account.id === account.id && (
                                      <span className="channel-note"> (главный админ)</span>
                                    )}
                                  </li>
                                ))}
                              </ul>
                            </div>
                          </td>
                        </tr>
                      )}
                    </>
                    );
                  })}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </main>

      {showForm && (
        <AccountForm
          account={editingAccount}
          onSave={handleSave}
          onCancel={() => {
            setShowForm(false);
            setEditingAccount(null);
          }}
        />
      )}

      {showMakeAdminDialog && selectedAccountForAdmin && (
        <MakeAdminDialog
          account={selectedAccountForAdmin}
          onMakeAdmin={handleMakeAdmin}
          onCancel={() => {
            setShowMakeAdminDialog(false);
            setSelectedAccountForAdmin(null);
          }}
        />
      )}
    </div>
  );
}

export default AccountsPage;
