import { useState } from 'react';
import { exportBackup, importBackup } from '../api';
import './BackupPage.css';

function BackupPage() {
  const [exporting, setExporting] = useState(false);
  const [importing, setImporting] = useState(false);
  const [importFile, setImportFile] = useState(null);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);

  const handleExport = async () => {
    try {
      setExporting(true);
      setError(null);
      setSuccess(null);
      
      const response = await exportBackup();
      
      // Создаем blob и скачиваем файл
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      
      // Получаем имя файла из заголовка Content-Disposition или используем дефолтное
      const contentDisposition = response.headers['content-disposition'];
      let filename = 'backup.zip';
      if (contentDisposition) {
        const filenameMatch = contentDisposition.match(/filename="?(.+)"?/i);
        if (filenameMatch) {
          filename = filenameMatch[1];
        }
      }
      
      link.setAttribute('download', filename);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
      
      setSuccess('Бэкап успешно экспортирован');
    } catch (err) {
      setError('Ошибка при экспорте бэкапа: ' + (err.response?.data?.detail || err.message));
      console.error(err);
    } finally {
      setExporting(false);
    }
  };

  const handleImport = async () => {
    if (!importFile) {
      setError('Выберите файл для импорта');
      return;
    }

    if (!window.confirm(
      'ВНИМАНИЕ: Импорт полностью заменит все данные в базе данных (кроме логов). ' +
      'Все текущие данные будут удалены. Продолжить?'
    )) {
      return;
    }

    try {
      setImporting(true);
      setError(null);
      setSuccess(null);
      
      const response = await importBackup(importFile);
      
      setSuccess(`Импорт завершен успешно. Обновлено ${response.data.accounts_updated || 0} путей к session файлам.`);
      setImportFile(null);
      
      // Очищаем input
      const fileInput = document.querySelector('input[type="file"]');
      if (fileInput) {
        fileInput.value = '';
      }
    } catch (err) {
      setError('Ошибка при импорте бэкапа: ' + (err.response?.data?.detail || err.message));
      console.error(err);
    } finally {
      setImporting(false);
    }
  };

  const handleFileChange = (e) => {
    const file = e.target.files[0];
    if (file) {
      if (!file.name.endsWith('.zip')) {
        setError('Файл должен быть ZIP архивом');
        return;
      }
      setImportFile(file);
      setError(null);
    }
  };

  return (
    <div className="page-container">
      <div className="page-header">
        <h1>Бэкап и восстановление</h1>
      </div>

      <div className="backup-content">
        {error && (
          <div className="alert alert-error">
            {error}
          </div>
        )}

        {success && (
          <div className="alert alert-success">
            {success}
          </div>
        )}

        <div className="backup-section">
          <h2>Экспорт данных</h2>
          <p className="section-description">
            Создает архив с дампом базы данных (без логов) и всеми session файлами аккаунтов.
          </p>
          <button
            className="btn btn-export"
            onClick={handleExport}
            disabled={exporting}
          >
            {exporting ? 'Экспорт...' : 'Экспортировать бэкап'}
          </button>
        </div>

        <div className="backup-section">
          <h2>Импорт данных</h2>
          <p className="section-description">
            <strong>ВНИМАНИЕ:</strong> Импорт полностью заменит все данные в базе данных (кроме логов).
            Все текущие данные будут удалены перед восстановлением из архива.
          </p>
          <div className="import-controls">
            <input
              type="file"
              accept=".zip"
              onChange={handleFileChange}
              disabled={importing}
              className="file-input"
            />
            <button
              className="btn btn-import"
              onClick={handleImport}
              disabled={importing || !importFile}
            >
              {importing ? 'Импорт...' : 'Импортировать бэкап'}
            </button>
          </div>
          {importFile && (
            <div className="file-info">
              Выбран файл: {importFile.name} ({(importFile.size / 1024 / 1024).toFixed(2)} MB)
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default BackupPage;
