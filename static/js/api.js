/**
 * api.js — Shared API utility for standalone pages (e.g. mock exam test.html)
 * Mirrors the inline API object in base.html so standalone pages can use the same pattern.
 */

const API = {
  token: () => localStorage.getItem('token'),
  headers: () => ({
    'Content-Type': 'application/json',
    'Authorization': 'Bearer ' + (localStorage.getItem('token') || '')
  }),
  async call(method, url, body = null) {
    const opts = { method, headers: API.headers() };
    if (body) opts.body = JSON.stringify(body);
    try {
      const res = await fetch(url, opts);
      const data = await res.json().catch(() => ({}));
      if (res.status === 401) { logout(); return null; }
      return { ok: res.ok, status: res.status, data };
    } catch (e) {
      console.error('API error:', e);
      return null;
    }
  },
  get:  (url)       => API.call('GET', url),
  post: (url, body) => API.call('POST', url, body),
  put:  (url, body) => API.call('PUT', url, body),
};

function logout() {
  localStorage.removeItem('token');
  localStorage.removeItem('user');
  window.location.href = '/auth/login';
}

function getCurrentUser() {
  try { return JSON.parse(localStorage.getItem('user') || '{}'); }
  catch { return {}; }
}

function showToast(msg, type = 'info', duration = 3000) {
  let container = document.getElementById('toast-container');
  if (!container) {
    container = document.createElement('div');
    container.id = 'toast-container';
    container.style.cssText = 'position:fixed;bottom:24px;right:24px;z-index:9999;display:flex;flex-direction:column;gap:8px;';
    document.body.appendChild(container);
  }
  const el = document.createElement('div');
  el.className = `toast toast-${type}`;
  el.textContent = msg;
  container.appendChild(el);
  setTimeout(() => el.remove(), duration);
}

// Guard: redirect to login if no token
(function authGuard() {
  const token = localStorage.getItem('token');
  const pub = ['/auth/login', '/auth/register'];
  if (!token && !pub.includes(location.pathname)) {
    window.location.href = '/auth/login';
  }
})();
