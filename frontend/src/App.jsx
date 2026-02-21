import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import Sidebar from './components/Sidebar';
import ProxiesPage from './pages/ProxiesPage';
import AccountsPage from './pages/AccountsPage';
import ChannelsPage from './pages/ChannelsPage';
import UsersPage from './pages/UsersPage';
import LogsPage from './pages/LogsPage';
import PotentialSubscribersPage from './pages/PotentialSubscribersPage';
import InvitingPage from './pages/InvitingPage';
import BackupPage from './pages/BackupPage';
import StoriesPage from './pages/StoriesPage';
import './App.css';

function App() {
  return (
    <Router>
      <div className="app">
        <Sidebar />
        <div className="app-content">
          <Routes>
            <Route path="/" element={<ProxiesPage />} />
            <Route path="/proxies" element={<ProxiesPage />} />
            <Route path="/accounts" element={<AccountsPage />} />
            <Route path="/channels" element={<ChannelsPage />} />
            <Route path="/users" element={<UsersPage />} />
            <Route path="/logs" element={<LogsPage />} />
            <Route path="/potential-subscribers" element={<PotentialSubscribersPage />} />
            <Route path="/inviting" element={<InvitingPage />} />
            <Route path="/stories" element={<StoriesPage />} />
            <Route path="/backup" element={<BackupPage />} />
          </Routes>
        </div>
      </div>
    </Router>
  );
}

export default App;
