import { Link, useLocation } from 'react-router-dom';
import './Sidebar.css';

function Sidebar() {
  const location = useLocation();

  return (
    <aside className="sidebar">
      <div className="sidebar-header">
        <h2>Telegram Admin</h2>
      </div>
      <nav className="sidebar-nav">
        <Link 
          to="/proxies" 
          className={`nav-link ${location.pathname === '/proxies' || location.pathname === '/' ? 'active' : ''}`}
        >
          Прокси
        </Link>
        <Link 
          to="/accounts" 
          className={`nav-link ${location.pathname === '/accounts' ? 'active' : ''}`}
        >
          Аккаунты
        </Link>
        <Link 
          to="/channels" 
          className={`nav-link ${location.pathname === '/channels' ? 'active' : ''}`}
        >
          Каналы
        </Link>
        <Link 
          to="/users" 
          className={`nav-link ${location.pathname === '/users' ? 'active' : ''}`}
        >
          Пользователи
        </Link>
            <Link 
              to="/logs" 
              className={`nav-link ${location.pathname === '/logs' ? 'active' : ''}`}
            >
              Логи
            </Link>
            <Link 
              to="/potential-subscribers" 
              className={`nav-link ${location.pathname === '/potential-subscribers' ? 'active' : ''}`}
            >
              Потенциальные подписчики
            </Link>
            <Link 
              to="/inviting" 
              className={`nav-link ${location.pathname === '/inviting' ? 'active' : ''}`}
            >
              Инвайтинг
            </Link>
            <Link 
              to="/backup" 
              className={`nav-link ${location.pathname === '/backup' ? 'active' : ''}`}
            >
              Бэкап
            </Link>
          </nav>
        </aside>
      );
    }

    export default Sidebar;
