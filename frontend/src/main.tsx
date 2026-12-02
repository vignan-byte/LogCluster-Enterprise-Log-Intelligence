import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';
import './index.css';

// Synchronize saved theme preference before first paint (CSP-safe without inline scripts)
try {
  const savedTheme = localStorage.getItem('logcluster_theme');
  if (savedTheme === 'light') {
    document.documentElement.classList.remove('dark');
  } else {
    document.documentElement.classList.add('dark');
  }
} catch {
  document.documentElement.classList.add('dark');
}

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
