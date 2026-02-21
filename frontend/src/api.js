import axios from 'axios';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8001';

const api = axios.create({
  baseURL: API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const getProxies = (deleted = false) => api.get('/api/proxies/', { params: { deleted } });
export const getProxy = (id) => api.get(`/api/proxies/${id}`);
export const createProxy = (data) => api.post('/api/proxies/', data);
export const updateProxy = (id, data) => api.put(`/api/proxies/${id}`, data);
export const deleteProxy = (id) => api.delete(`/api/proxies/${id}`);
export const checkProxy = (id) => api.post(`/api/proxies/${id}/check`);

export const getAccounts = (deleted = false) => api.get('/api/accounts/', { params: { deleted } });
export const getAccount = (id) => api.get(`/api/accounts/${id}`);
export const createAccount = (phoneNumber, sessionFile, proxyId = null) => {
  const formData = new FormData();
  formData.append('phone_number', phoneNumber);
  if (sessionFile) {
    formData.append('session_file', sessionFile);
  }
  if (proxyId !== null && proxyId !== undefined && proxyId !== '') {
    formData.append('proxy_id', proxyId);
  }
  return api.post('/api/accounts/', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
};
export const updateAccount = (
  id, 
  phoneNumber, 
  sessionFile, 
  proxyId = null, 
  deleted = null,
  username = null,
  firstName = null,
  lastName = null,
  about = null,
  avatarFile = null
) => {
  const formData = new FormData();
  if (phoneNumber !== undefined && phoneNumber !== null) {
    formData.append('phone_number', phoneNumber);
  }
  if (username !== undefined && username !== null) {
    formData.append('username', username);
  }
  if (firstName !== undefined && firstName !== null) {
    formData.append('first_name', firstName);
  }
  if (lastName !== undefined && lastName !== null) {
    formData.append('last_name', lastName);
  }
  if (about !== undefined && about !== null) {
    formData.append('about', about);
  }
  if (sessionFile) {
    formData.append('session_file', sessionFile);
  }
  if (avatarFile) {
    formData.append('avatar_file', avatarFile);
  }
  if (proxyId !== null && proxyId !== undefined && proxyId !== '') {
    formData.append('proxy_id', proxyId);
  }
  if (deleted !== null && deleted !== undefined) {
    formData.append('deleted', deleted.toString());
  }
  return api.put(`/api/accounts/${id}`, formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
};
export const deleteAccount = (id) => api.delete(`/api/accounts/${id}`);
export const downloadSession = (id) => {
  return api.get(`/api/accounts/${id}/session`, {
    responseType: 'blob',
  });
};
export const uploadSession = (id, file) => {
  const formData = new FormData();
  formData.append('session_file', file);
  return api.post(`/api/accounts/${id}/session`, formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
};

export const sendAuthCode = (apiId, apiHash, phoneNumber, proxyId = null) => {
  const data = {
    api_id: parseInt(apiId),
    api_hash: apiHash,
    phone_number: phoneNumber
  };
  if (proxyId !== null && proxyId !== undefined && proxyId !== '') {
    data.proxy_id = parseInt(proxyId);
  }
  return api.post('/api/accounts/auth/send-code', data);
};

export const verifyAuthCode = (apiId, apiHash, phoneNumber, phoneCode, phoneCodeHash, proxyId = null, password = null) => {
  const data = {
    api_id: parseInt(apiId),
    api_hash: apiHash,
    phone_number: phoneNumber,
    phone_code: phoneCode,
    phone_code_hash: phoneCodeHash
  };
  if (proxyId !== null && proxyId !== undefined && proxyId !== '') {
    data.proxy_id = parseInt(proxyId);
  }
  if (password !== null && password !== undefined && password !== '') {
    data.password = password;
  }
  return api.post('/api/accounts/auth/verify-code', data);
};

export const makeAccountAdmin = (accountId, channelId) => {
  return api.post(`/api/accounts/${accountId}/make-admin`, {
    channel_id: parseInt(channelId)
  });
};

export const updateAccountInfo = (accountId) => {
  return api.post(`/api/accounts/${accountId}/update-info`);
};

export const getAccountAvatarUrl = (accountId) => {
  return `${API_URL}/api/accounts/${accountId}/avatar`;
};

// Potential Subscribers API
export const getSourceChats = (deleted = false) => {
  return api.get('/api/potential-subscribers/sources', { params: { deleted } });
};

export const getSourceChat = (id) => {
  return api.get(`/api/potential-subscribers/sources/${id}`);
};

export const createSourceChat = (link, accountId = null) => {
  const data = { link };
  if (accountId !== null && accountId !== undefined && accountId !== '') {
    data.account_id = accountId;
  }
  return api.post('/api/potential-subscribers/sources', data);
};

export const updateSourceChat = (id, link = null, title = null, accountId = null, deleted = null) => {
  const data = {};
  if (link !== null && link !== undefined) {
    data.link = link;
  }
  if (title !== null && title !== undefined) {
    data.title = title;
  }
  if (accountId !== null && accountId !== undefined) {
    if (accountId === '' || accountId === 0) {
      data.account_id = null;
    } else {
      data.account_id = accountId;
    }
  }
  if (deleted !== null && deleted !== undefined) {
    data.deleted = deleted;
  }
  return api.put(`/api/potential-subscribers/sources/${id}`, data);
};

export const deleteSourceChat = (id) => {
  return api.delete(`/api/potential-subscribers/sources/${id}`);
};

export const getPotentialSubscribers = (sourceChatId = null, skip = 0, limit = 100) => {
  const params = { skip, limit };
  if (sourceChatId !== null && sourceChatId !== undefined) {
    params.source_chat_id = sourceChatId;
  }
  return api.get('/api/potential-subscribers/', { params });
};

export const getPotentialSubscribersCount = (sourceChatId = null) => {
  const params = {};
  if (sourceChatId !== null && sourceChatId !== undefined) {
    params.source_chat_id = sourceChatId;
  }
  return api.get('/api/potential-subscribers/count', { params });
};

export const parsePotentialSubscribers = (accountId, sourceChatIds) => {
  return api.post('/api/potential-subscribers/parse', {
    account_id: parseInt(accountId),
    source_chat_ids: sourceChatIds.map(id => parseInt(id))
  });
};

export const getUsers = (unsubscribed = null, channelId = null) => {
  const params = {};
  if (unsubscribed !== null) {
    params.unsubscribed = unsubscribed;
  }
  if (channelId !== null && channelId !== undefined) {
    params.channel_id = channelId;
  }
  return api.get('/api/users/', { params });
};

export const getUser = (id) => api.get(`/api/users/${id}`);
export const syncUsers = (accountId, channelId = null) => {
  const data = { account_id: accountId };
  if (channelId !== null && channelId !== undefined) {
    data.channel_id = channelId;
  }
  return api.post('/api/users/sync', data);
};
export const getUsersStats = (channelId = null) => {
  const params = {};
  if (channelId !== null && channelId !== undefined) {
    params.channel_id = channelId;
  }
  return api.get('/api/users/stats', { params });
};

export const getLogs = (logType = null, skip = 0, limit = 100) => {
  const params = { skip, limit };
  if (logType) {
    params.log_type = logType;
  }
  return api.get('/api/logs/', { params });
};
export const getLogsCount = (logType = null) => {
  const params = {};
  if (logType) {
    params.log_type = logType;
  }
  return api.get('/api/logs/count', { params });
};
export const getLog = (id) => api.get(`/api/logs/${id}`);
export const createLog = (data) => api.post('/api/logs/', data);
export const deleteLog = (id) => api.delete(`/api/logs/${id}`);

export const getChannels = (deleted = false) => api.get('/api/channels/', { params: { deleted } });
export const getChannel = (id) => api.get(`/api/channels/${id}`);
export const createChannel = (link, adminAccountId = null) => {
  const data = { link };
  if (adminAccountId !== null && adminAccountId !== undefined && adminAccountId !== '') {
    data.admin_account_id = adminAccountId;
  }
  return api.post('/api/channels/', data);
};
export const updateChannel = (id, link = null, adminAccountId = null, deleted = null) => {
  const data = {};
  if (link !== null && link !== undefined) {
    data.link = link;
  }
  if (adminAccountId !== null && adminAccountId !== undefined) {
    if (adminAccountId === '' || adminAccountId === 0) {
      data.admin_account_id = 0; // Убрать администратора
    } else {
      data.admin_account_id = adminAccountId;
    }
  }
  if (deleted !== null && deleted !== undefined) {
    data.deleted = deleted;
  }
  return api.put(`/api/channels/${id}`, data);
};
export const deleteChannel = (id) => api.delete(`/api/channels/${id}`);

// Inviting API
export const getInvitingTasks = (deleted = false) => {
  return api.get('/api/inviting/tasks', { params: { deleted } });
};

export const getInvitingTask = (id) => {
  return api.get(`/api/inviting/tasks/${id}`);
};

export const createInvitingTask = (data) => {
  return api.post('/api/inviting/tasks', data);
};

export const updateInvitingTask = (id, data) => {
  return api.put(`/api/inviting/tasks/${id}`, data);
};

export const deleteInvitingTask = (id) => {
  return api.delete(`/api/inviting/tasks/${id}`);
};

export const startInvitingTask = (id) => {
  return api.post(`/api/inviting/tasks/${id}/start`);
};

export const pauseInvitingTask = (id) => {
  return api.post(`/api/inviting/tasks/${id}/pause`);
};

export const stopInvitingTask = (id) => {
  return api.post(`/api/inviting/tasks/${id}/stop`);
};

export const getInvitingTaskStats = (id) => {
  return api.get(`/api/inviting/tasks/${id}/stats`);
};

export const resetInvitingTaskCounters = (id) => {
  return api.post(`/api/inviting/tasks/${id}/reset-counters`);
};

export const getInvitingTaskAttempts = (id, skip = 0, limit = 100) => {
  return api.get(`/api/inviting/tasks/${id}/attempts`, { params: { skip, limit } });
};

export const getInvitingTaskLogs = (id, skip = 0, limit = 100) => {
  return api.get(`/api/inviting/tasks/${id}/logs`, { params: { skip, limit } });
};

// Stories API
export const getStoryCheckTasks = (deleted = false) => {
  return api.get('/api/stories/tasks', { params: { deleted } });
};

export const getStoryCheckTask = (id) => {
  return api.get(`/api/stories/tasks/${id}`);
};

export const createStoryCheckTask = (data) => {
  return api.post('/api/stories/tasks', data);
};

export const updateStoryCheckTask = (id, data) => {
  return api.put(`/api/stories/tasks/${id}`, data);
};

export const deleteStoryCheckTask = (id) => {
  return api.delete(`/api/stories/tasks/${id}`);
};

export const startStoryCheckTask = (id) => {
  return api.post(`/api/stories/tasks/${id}/start`);
};

export const pauseStoryCheckTask = (id) => {
  return api.post(`/api/stories/tasks/${id}/pause`);
};

export const stopStoryCheckTask = (id) => {
  return api.post(`/api/stories/tasks/${id}/stop`);
};

export const getStoryCheckTaskStats = (id) => {
  return api.get(`/api/stories/tasks/${id}/stats`);
};

export const getStoryCheckTaskAttempts = (id, skip = 0, limit = 100) => {
  return api.get(`/api/stories/tasks/${id}/attempts`, { params: { skip, limit } });
};

export const getStoryCheckTaskLogs = (id, skip = 0, limit = 100) => {
  return api.get(`/api/stories/tasks/${id}/logs`, { params: { skip, limit } });
};

// Backup API
export const exportBackup = () => {
  return api.get('/api/backup/export', {
    responseType: 'blob',
  });
};

export const importBackup = (file) => {
  const formData = new FormData();
  formData.append('file', file);
  return api.post('/api/backup/import', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
};
