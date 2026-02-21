import { useState, useEffect } from 'react';
import { getSourceChats, createSourceChat, updateSourceChat, deleteSourceChat, getPotentialSubscribers, getPotentialSubscribersCount, parsePotentialSubscribers } from '../api';
import SourceChatForm from '../components/SourceChatForm';
import ParseDialog from '../components/ParseDialog';
import './PotentialSubscribersPage.css';

const SUBSCRIBERS_PER_PAGE = 100;

function PotentialSubscribersPage() {
  const [sourceChats, setSourceChats] = useState([]);
  const [subscribers, setSubscribers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [showSourceForm, setShowSourceForm] = useState(false);
  const [editingSource, setEditingSource] = useState(null);
  const [showParseDialog, setShowParseDialog] = useState(false);
  const [selectedSourceChatId, setSelectedSourceChatId] = useState(null);
  const [parsing, setParsing] = useState(false);
  const [currentPage, setCurrentPage] = useState(1);
  const [totalCount, setTotalCount] = useState(0);

  useEffect(() => {
    fetchSourceChats();
  }, []);

  useEffect(() => {
    setCurrentPage(1); // Сбрасываем на первую страницу при смене фильтра
    fetchSubscribersCount();
    fetchSubscribers();
  }, [selectedSourceChatId]);

  useEffect(() => {
    fetchSubscribers();
  }, [currentPage]);

  const fetchSourceChats = async () => {
    try {
      const response = await getSourceChats(false);
      setSourceChats(response.data);
      setError(null);
    } catch (err) {
      setError('Ошибка при загрузке источников');
      console.error(err);
    }
  };

  const fetchSubscribersCount = async () => {
    try {
      const response = await getPotentialSubscribersCount(selectedSourceChatId);
      setTotalCount(response.data.count);
    } catch (err) {
      console.error('Ошибка при загрузке количества подписчиков:', err);
    }
  };

  const fetchSubscribers = async () => {
    try {
      setLoading(true);
      const skip = (currentPage - 1) * SUBSCRIBERS_PER_PAGE;
      const response = await getPotentialSubscribers(selectedSourceChatId, skip, SUBSCRIBERS_PER_PAGE);
      setSubscribers(response.data);
      setError(null);
    } catch (err) {
      setError('Ошибка при загрузке подписчиков');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleAddSource = () => {
    setEditingSource(null);
    setShowSourceForm(true);
  };

  const handleEditSource = (source) => {
    setEditingSource(source);
    setShowSourceForm(true);
  };

  const handleSaveSource = async (link, accountId) => {
    try {
      if (editingSource) {
        await updateSourceChat(editingSource.id, link, null, accountId);
      } else {
        await createSourceChat(link, accountId);
      }
      setShowSourceForm(false);
      setEditingSource(null);
      fetchSourceChats();
    } catch (err) {
      setError('Ошибка при сохранении источника');
      console.error(err);
    }
  };

  const handleDeleteSource = async (source) => {
    if (window.confirm(`Вы уверены, что хотите удалить источник "${source.title || source.link}"?`)) {
      try {
        await deleteSourceChat(source.id);
        fetchSourceChats();
        // Если удаленный источник был выбран для фильтрации, сбрасываем фильтр
        if (selectedSourceChatId === source.id) {
          setSelectedSourceChatId(null);
        }
      } catch (err) {
        setError('Ошибка при удалении источника');
        console.error(err);
      }
    }
  };

  const handleParse = async (accountId, sourceChatIds) => {
    setShowParseDialog(false);
    setParsing(true);
    setError(null);
    try {
      const response = await parsePotentialSubscribers(accountId, sourceChatIds);
      alert(`Парсинг завершен. Добавлено: ${response.data.total_added}, Обновлено: ${response.data.total_updated}`);
      fetchSubscribersCount();
      fetchSubscribers();
    } catch (err) {
      setError('Ошибка при парсинге');
      console.error(err);
    } finally {
      setParsing(false);
    }
  };

  const handlePageChange = (newPage) => {
    if (newPage > 0 && newPage <= Math.ceil(totalCount / SUBSCRIBERS_PER_PAGE)) {
      setCurrentPage(newPage);
    }
  };

  const totalPages = Math.ceil(totalCount / SUBSCRIBERS_PER_PAGE);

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

  return (
    <div className="page-container">
      <header className="page-header">
        <h1>Потенциальные подписчики</h1>
        <p>Управление источниками и парсинг подписчиков</p>
      </header>

      <main className="page-main">
        {error && (
          <div className="error">
            {error}
            <button onClick={() => { fetchSourceChats(); fetchSubscribers(); }}>Попробовать снова</button>
          </div>
        )}

        {/* Секция источников */}
        <section className="sources-section">
          <div className="section-header">
            <h2>Источники</h2>
            <div className="section-actions">
              <button className="btn-add" onClick={handleAddSource}>
                + Добавить источник
              </button>
              {sourceChats.length > 0 && (
                <button 
                  className="btn-parse" 
                  onClick={() => setShowParseDialog(true)}
                  disabled={parsing}
                >
                  {parsing ? 'Парсинг...' : 'Обновить данные'}
                </button>
              )}
            </div>
          </div>

          {sourceChats.length === 0 ? (
            <div className="empty-state">
              <p>Нет источников. Добавьте ссылку на чат для начала парсинга.</p>
            </div>
          ) : (
            <div className="sources-list">
              {sourceChats.map((source) => (
                <div key={source.id} className="source-item">
                  <div className="source-info">
                    <h3>{source.title || source.link}</h3>
                    <p className="source-link">@{source.link}</p>
                    {source.account && (
                      <p className="source-account">Аккаунт: {source.account.phone_number}</p>
                    )}
                    <p className="source-date">Добавлен: {formatDate(source.date_added)}</p>
                  </div>
                  <div className="source-actions">
                    <button
                      className="action-btn edit-btn"
                      onClick={() => handleEditSource(source)}
                      title="Редактировать"
                    >
                      ✏️
                    </button>
                    <button
                      className="action-btn delete-btn"
                      onClick={() => handleDeleteSource(source)}
                      title="Удалить"
                    >
                      🗑️
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* Секция подписчиков */}
        <section className="subscribers-section">
          <div className="section-header">
            <h2>Потенциальные подписчики</h2>
            <div className="filter-group">
              <button
                className={`filter-btn ${selectedSourceChatId === null ? 'active' : ''}`}
                onClick={() => setSelectedSourceChatId(null)}
              >
                Все
              </button>
              {sourceChats.map((source) => (
                <button
                  key={source.id}
                  className={`filter-btn ${selectedSourceChatId === source.id ? 'active' : ''}`}
                  onClick={() => setSelectedSourceChatId(source.id)}
                >
                  {source.title || source.link}
                </button>
              ))}
            </div>
            {totalCount > 0 && (
              <div className="subscribers-count">
                Всего: {totalCount}
              </div>
            )}
          </div>

          {loading && subscribers.length === 0 && <div className="loading">Загрузка...</div>}
          
          {!loading && subscribers.length === 0 && (
            <div className="empty-state">
              <p>Нет подписчиков. Запустите парсинг источников для получения данных.</p>
            </div>
          )}

          {!loading && subscribers.length > 0 && (
            <>
              <div className="subscribers-table-wrapper">
                <table className="subscribers-table">
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Username</th>
                      <th>Телефон</th>
                      <th>Имя</th>
                      <th>Фамилия</th>
                      <th>Чаты</th>
                      <th>Дата добавления</th>
                    </tr>
                  </thead>
                  <tbody>
                    {subscribers.map((subscriber) => (
                      <tr key={subscriber.id}>
                        <td>{subscriber.user_id}</td>
                        <td className="username-cell">
                          {subscriber.username ? (
                            <span className="username-exists">@{subscriber.username}</span>
                          ) : (
                            <span className="username-missing">—</span>
                          )}
                        </td>
                        <td className="phone-cell">{subscriber.phone || '—'}</td>
                        <td>{subscriber.first_name || '—'}</td>
                        <td>{subscriber.last_name || '—'}</td>
                        <td className="chats-cell">
                          {subscriber.source_chats && subscriber.source_chats.length > 0 ? (
                            <div className="chats-list">
                              {subscriber.source_chats.map((chat) => (
                                <span key={chat.id} className="chat-badge">
                                  {chat.title || chat.link}
                                </span>
                              ))}
                            </div>
                          ) : (
                            '—'
                          )}
                        </td>
                        <td>{formatDate(subscriber.date_added)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {totalPages > 1 && (
                <div className="pagination-controls">
                  <button 
                    onClick={() => handlePageChange(currentPage - 1)} 
                    disabled={currentPage === 1 || loading}
                    className="pagination-btn"
                  >
                    Предыдущая
                  </button>
                  <span className="pagination-info">
                    Страница {currentPage} из {totalPages}
                  </span>
                  <button 
                    onClick={() => handlePageChange(currentPage + 1)} 
                    disabled={currentPage === totalPages || loading}
                    className="pagination-btn"
                  >
                    Следующая
                  </button>
                </div>
              )}
            </>
          )}
        </section>
      </main>

      {showSourceForm && (
        <SourceChatForm
          source={editingSource}
          onSave={handleSaveSource}
          onCancel={() => {
            setShowSourceForm(false);
            setEditingSource(null);
          }}
        />
      )}

      {showParseDialog && (
        <ParseDialog
          sourceChats={sourceChats}
          onParse={handleParse}
          onCancel={() => setShowParseDialog(false)}
        />
      )}
    </div>
  );
}

export default PotentialSubscribersPage;
