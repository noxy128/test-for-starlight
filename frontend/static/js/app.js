// Main Application Entry Point
// Handles global functionality: navigation, auth state, API client

const API_BASE = '/api/v1';
const TOKEN_STORAGE_KEY = 'ai_tokens_access_token';

// Global state
const state = {
  user: null,
  token: null,
  isAuthenticated: false
};

// ========================================
// Token Storage Helpers (localStorage fallback for iOS Safari/HTTP localhost)
// ========================================
function saveTokenToStorage(token) {
  try {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } catch (e) {
    // Ignore (private mode, quota exceeded, etc.)
  }
}

function loadTokenFromStorage() {
  try {
    return localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch (e) {
    return null;
  }
}

function clearTokenStorage() {
  try {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  } catch (e) {
    // Ignore
  }
}

// ========================================
// API Client
// ========================================
class ApiClient {
  constructor() {
    this.baseUrl = API_BASE;
    this.accessToken = loadTokenFromStorage();
  }

  setToken(token) {
    this.accessToken = token;
    if (token) {
      saveTokenToStorage(token);
    } else {
      clearTokenStorage();
    }
  }

  async request(endpoint, options = {}) {
    const url = `${this.baseUrl}${endpoint}`;
    const headers = {
      'Content-Type': 'application/json',
      ...options.headers
    };

    if (this.accessToken) {
      headers['Authorization'] = `Bearer ${this.accessToken}`;
    }

    const config = {
      ...options,
      headers,
      credentials: 'include' // For cookies
    };

    if (options.body && typeof options.body === 'object') {
      config.body = JSON.stringify(options.body);
    }

    try {
      const response = await fetch(url, config);
      
      // Handle 401 - token expired
      if (response.status === 401) {
        await this.handleUnauthorized();
        throw new Error('Unauthorized');
      }

      const data = await response.json().catch(() => ({}));
      
      if (!response.ok) {
        throw new Error(data.detail || `HTTP ${response.status}`);
      }

      return data;
    } catch (error) {
      if (error.message === 'Unauthorized') {
        throw error;
      }
      console.error('API Error:', error);
      throw error;
    }
  }

  async handleUnauthorized() {
    // Try to refresh token
    try {
      await this.refreshToken();
    } catch {
      // Refresh failed, logout
      this.logout();
    }
  }

  async refreshToken() {
    const response = await fetch(`${this.baseUrl}/auth/refresh`, {
      method: 'POST',
      credentials: 'include'
    });
    
    if (!response.ok) throw new Error('Refresh failed');
    
    const data = await response.json();
    this.setToken(data.access_token);
    return data;
  }

  logout() {
    this.accessToken = null;
    state.isAuthenticated = false;
    state.user = null;
    clearTokenStorage();
    // Clear cookies via API
    fetch(`${this.baseUrl}/auth/logout`, { method: 'POST', credentials: 'include' });
    // Redirect to home
    window.location.href = '/';
  }

  // Auth endpoints
  async login(email, password, rememberMe = false) {
    const data = await this.request('/auth/login', {
      method: 'POST',
      body: { email, password, remember_me: rememberMe }
    });
    this.setToken(data.access_token);
    return data;
  }

  async register(userData) {
    const data = await this.request('/auth/register', {
      method: 'POST',
      body: userData
    });
    this.setToken(data.access_token);
    return data;
  }

  async getMe() {
    return this.request('/auth/me');
  }

  async updateMe(data) {
    return this.request('/auth/me', {
      method: 'PATCH',
      body: data
    });
  }

  async changePassword(data) {
    return this.request('/auth/change-password', {
      method: 'POST',
      body: data
    });
  }

  // Plans
  async getPlans() {
    return this.request('/plans');
  }

  async getPlan(id) {
    return this.request(`/plans/${id}`);
  }

  async subscribe(planId, billingCycle = 'monthly') {
    return this.request('/plans/subscribe', {
      method: 'POST',
      body: { plan_id: planId, billing_cycle: billingCycle }
    });
  }

  async cancelSubscription() {
    return this.request('/plans/cancel', { method: 'POST' });
  }

  // Blog
  async getPosts(params = {}) {
    const query = new URLSearchParams(params).toString();
    return this.request(`/blog?${query}`);
  }

  async getPost(slug) {
    return this.request(`/blog/${slug}`);
  }

  async getCategories() {
    return this.request('/blog/categories');
  }

  async getTags() {
    return this.request('/blog/tags');
  }

  async getFeaturedPost() {
    return this.request('/blog/featured');
  }

  // Payments
  async initPayment(data) {
    return this.request('/payments/init', {
      method: 'POST',
      body: data
    });
  }

  async getInvoices(params = {}) {
    const query = new URLSearchParams(params).toString();
    return this.request(`/payments/invoices?${query}`);
  }

  // AI Usage
  async getModels(filters = {}) {
    const query = new URLSearchParams(filters).toString();
    return this.request(`/ai/models?${query}`);
  }

  async chatCompletion(data) {
    return this.request('/ai/chat', {
      method: 'POST',
      body: data
    });
  }

  async generateImages(data) {
    return this.request('/ai/images', {
      method: 'POST',
      body: data
    });
  }

  async getUsage(params = {}) {
    const query = new URLSearchParams(params).toString();
    return this.request(`/ai/usage?${query}`);
  }

  async getBalance() {
    return this.request('/ai/balance');
  }

  // Dashboard
  async getDashboardStats() {
    return this.request('/dashboard/stats');
  }

  async getDashboardActivity(params = {}) {
    const query = new URLSearchParams(params).toString();
    return this.request(`/dashboard/activity?${query}`);
  }

  async getDashboardModels(params = {}) {
    const query = new URLSearchParams(params).toString();
    return this.request(`/dashboard/models?${query}`);
  }

  async getUsageSummaryData(params = {}) {
    const query = new URLSearchParams(params).toString();
    return this.request(`/dashboard/usage/summary?${query}`);
  }

  async getUsageDetailsData(params = {}) {
    const query = new URLSearchParams(params).toString();
    return this.request(`/dashboard/usage/details?${query}`);
  }

  async getUsageExport(params = {}) {
    const query = new URLSearchParams(params).toString();
    const response = await fetch(`${this.baseUrl}/dashboard/usage/export?${query}`, {
      method: 'GET',
      headers: {
        'Authorization': `Bearer ${this.accessToken}`,
      },
      credentials: 'include'
    });
    return response.blob();
  }

  async getCurrentPlan() {
    return this.request('/dashboard/subscription/current');
  }

  async getAvailablePlans() {
    return this.request('/dashboard/subscription/plans');
  }

  async subscribeToPlan(planId, billingCycle = 'monthly') {
    return this.request('/dashboard/subscription/subscribe', {
      method: 'POST',
      body: { plan_id: planId, billing_cycle: billingCycle }
    });
  }

  async cancelSubscription() {
    return this.request('/dashboard/subscription/cancel', { method: 'POST' });
  }

  async getProfile() {
    return this.request('/dashboard/profile');
  }

  async updateProfile(data) {
    return this.request('/dashboard/profile', {
      method: 'PATCH',
      body: data
    });
  }

  // API Keys
  async createApiKey(data) {
    return this.request('/auth/api-keys', {
      method: 'POST',
      body: data
    });
  }

  async listApiKeys() {
    return this.request('/auth/api-keys');
  }

  async revokeApiKey(keyId) {
    return this.request(`/auth/api-keys/${keyId}`, { method: 'DELETE' });
  }

  // Sessions
  async listSessions() {
    return this.request('/auth/sessions');
  }

  async revokeSession(sessionId) {
    return this.request(`/auth/sessions/${sessionId}`, { method: 'DELETE' });
  }

  async revokeAllSessions() {
    return this.request('/auth/sessions', { method: 'DELETE' });
  }

  // Dashboard - legacy method names for dashboard.js compatibility
  async checkAuth() {
    try {
      await this.getMe();
      return true;
    } catch {
      return false;
    }
  }

  async getCurrentUser() {
    return this.getMe();
  }

  async getUsageStats(period = 'month') {
    return this.getUsageSummary({ period });
  }

  async getRecentActivity(limit = 10) {
    const data = await this.getDashboardActivity({ limit });
    return data.items || data;
  }

  async getAvailableModels() {
    return this.getDashboardModels();
  }

  async getUsageSummary(period = 'month', model = null) {
    const params = { period };
    if (model) params.model = model;
    return this.getUsageSummaryData(params);
  }

  async getUsageDetails(period = 'month', model = null, page = 1, pageSize = 50) {
    const params = { period, page, page_size: pageSize };
    if (model) params.model = model;
    return this.getUsageDetailsData(params);
  }

  async exportUsageCSV(period = 'month', model = null) {
    const params = { period, format: 'csv' };
    if (model) params.model = model;
    const blob = await this.getUsageExport(params);
    return blob.text();
  }

  async getApiKeys() {
    return this.listApiKeys();
  }

  async createCheckoutSession(planId) {
    return this.request(`/dashboard/subscription/checkout?plan_id=${planId}`, {
      method: 'POST',
    });
  }

  async getBillingHistory(limit = 20) {
    return this.request('/dashboard/subscription/history', {
      method: 'GET',
    });
  }

  async uploadAvatar(file) {
    const formData = new FormData();
    formData.append('avatar', file);
    return this.request('/auth/me/avatar', {
      method: 'POST',
      body: formData,
      headers: {} // Let browser set Content-Type for FormData
    });
  }

  async updateNotificationPreferences(data) {
    return this.request('/dashboard/profile/notifications', {
      method: 'PATCH',
      body: data
    });
  }

  async deleteAccount(email) {
    return this.request('/dashboard/profile', {
      method: 'DELETE',
      body: { email }
    });
  }

  // Legacy logout method
  async logout() {
    this.logout();
  }
}
const api = new ApiClient();

// ========================================
// Auth State Management
// ========================================
async function initAuth() {
  // Check for access token in cookie (set by backend)
  // The token is in httpOnly cookie, so we need to call /auth/me
  try {
    const user = await api.getMe();
    state.user = user;
    state.isAuthenticated = true;
    updateAuthUI();
    return user;
  } catch {
    state.isAuthenticated = false;
    state.user = null;
    updateAuthUI();
    return null;
  }
}

function updateAuthUI() {
  const authButtons = document.querySelectorAll('[data-auth-button]');
  const userMenu = document.querySelector('[data-user-menu]');
  const userAvatar = document.querySelector('[data-user-avatar]');
  const userName = document.querySelector('[data-user-name]');
  const tokenBalance = document.querySelector('[data-token-balance]');

  if (state.isAuthenticated && state.user) {
    // Hide auth buttons, show user menu
    authButtons.forEach(btn => btn.hidden = true);
    if (userMenu) userMenu.hidden = false;
    if (userAvatar) userAvatar.src = state.user.avatar_url || `/api/avatar/${state.user.email}`;
    if (userName) userName.textContent = state.user.full_name || state.user.email;
    if (tokenBalance) tokenBalance.textContent = state.user.tokens_balance?.toLocaleString() || '0';
  } else {
    // Show auth buttons, hide user menu
    authButtons.forEach(btn => btn.hidden = false);
    if (userMenu) userMenu.hidden = true;
  }
}

// ========================================
// Mobile Menu Toggle
// ========================================
function initMobileMenu() {
  const toggle = document.querySelector('.header__mobile-toggle');
  const menu = document.getElementById('mobile-menu');

  if (!toggle || !menu) return;

  toggle.addEventListener('click', () => {
    const expanded = toggle.getAttribute('aria-expanded') === 'true';
    toggle.setAttribute('aria-expanded', !expanded);
    menu.hidden = expanded;
  });

  // Close on link click
  menu.querySelectorAll('a').forEach(link => {
    link.addEventListener('click', () => {
      toggle.setAttribute('aria-expanded', 'false');
      menu.hidden = true;
    });
  });

  // Close on escape
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !menu.hidden) {
      toggle.setAttribute('aria-expanded', 'false');
      menu.hidden = true;
    }
  });
}

// ========================================
// Dropdown Menus
// ========================================
function initDropdowns() {
  document.addEventListener('click', (e) => {
    const dropdown = e.target.closest('.dropdown');
    
    // Close all dropdowns
    document.querySelectorAll('.dropdown__menu').forEach(menu => {
      menu.hidden = true;
    });
    document.querySelectorAll('.dropdown__trigger').forEach(trigger => {
      trigger.setAttribute('aria-expanded', 'false');
    });

    // Open clicked dropdown
    if (dropdown) {
      const trigger = dropdown.querySelector('.dropdown__trigger');
      const menu = dropdown.querySelector('.dropdown__menu');
      if (trigger && menu) {
        const expanded = trigger.getAttribute('aria-expanded') === 'true';
        trigger.setAttribute('aria-expanded', !expanded);
        menu.hidden = expanded;
      }
    }
  });
}

// ========================================
// Tabs
// ========================================
function initTabs() {
  document.querySelectorAll('.tabs__list').forEach(list => {
    list.addEventListener('click', (e) => {
      const trigger = e.target.closest('.tabs__trigger');
      if (!trigger) return;

      const tabs = list.closest('.tabs');
      const targetId = trigger.getAttribute('aria-controls');

      // Update triggers
      list.querySelectorAll('.tabs__trigger').forEach(t => {
        t.setAttribute('aria-selected', 'false');
      });
      trigger.setAttribute('aria-selected', 'true');

      // Update panels
      tabs.querySelectorAll('.tabs__panel').forEach(panel => {
        panel.hidden = panel.id !== targetId;
      });
    });
  });
}

// ========================================
// Toast Notifications
// ========================================
function showToast(message, type = 'info', duration = 5000) {
  const container = getToastContainer();
  
  const toast = document.createElement('div');
  toast.className = `toast toast--${type}`;
  toast.setAttribute('role', 'alert');
  toast.setAttribute('aria-live', 'polite');
  toast.innerHTML = `
    <div class="toast__icon" aria-hidden="true">
      ${getToastIcon(type)}
    </div>
    <div class="toast__content">
      <p class="toast__message">${escapeHtml(message)}</p>
    </div>
    <button class="toast__close" aria-label="Закрыть">
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <path d="M18 6L6 18M6 6l12 12"/>
      </svg>
    </button>
  `;

  toast.querySelector('.toast__close').addEventListener('click', () => {
    removeToast(toast);
  });

  container.appendChild(toast);
  
  // Animate in
  requestAnimationFrame(() => {
    toast.classList.add('toast--visible');
  });

  // Auto remove
  setTimeout(() => removeToast(toast), duration);

  return toast;
}

function getToastContainer() {
  let container = document.getElementById('toast-container');
  if (!container) {
    container = document.createElement('div');
    container.id = 'toast-container';
    container.className = 'toast-container';
    document.body.appendChild(container);
  }
  return container;
}

function removeToast(toast) {
  toast.classList.remove('toast--visible');
  toast.addEventListener('transitionend', () => toast.remove(), { once: true });
}

function getToastIcon(type) {
  const icons = {
    info: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/></svg>',
    success: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>',
    warning: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>',
    error: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>'
  };
  return icons[type] || icons.info;
}

function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}

function copyToClipboard(text) {
  return navigator.clipboard.writeText(text);
}

// ========================================
// Loading States
// ========================================
function showLoading(element) {
  if (element.classList.contains('btn')) {
    element.classList.add('btn--loading');
    element.disabled = true;
  } else {
    element.classList.add('loading');
    const spinner = document.createElement('div');
    spinner.className = 'spinner';
    spinner.setAttribute('aria-hidden', 'true');
    element.appendChild(spinner);
  }
}

function hideLoading(element) {
  if (element.classList.contains('btn')) {
    element.classList.remove('btn--loading');
    element.disabled = false;
  } else {
    element.classList.remove('loading');
    const spinner = element.querySelector('.spinner');
    if (spinner) spinner.remove();
  }
}

// ========================================
// Form Helpers
// ========================================
function serializeForm(form) {
  const data = {};
  new FormData(form).forEach((value, key) => {
    if (data[key]) {
      if (!Array.isArray(data[key])) data[key] = [data[key]];
      data[key].push(value);
    } else {
      data[key] = value;
    }
  });
  return data;
}

function setFormErrors(form, errors) {
  // Clear existing errors
  form.querySelectorAll('.form-error').forEach(el => el.remove());
  form.querySelectorAll('.form-input--error').forEach(el => el.classList.remove('form-input--error'));

  // Set new errors
  Object.entries(errors).forEach(([field, message]) => {
    const input = form.querySelector(`[name="${field}"]`);
    if (input) {
      input.classList.add('form-input--error');
      const errorEl = document.createElement('p');
      errorEl.className = 'form-error';
      errorEl.textContent = message;
      input.parentNode.appendChild(errorEl);
    }
  });
}

function clearFormErrors(form) {
  form.querySelectorAll('.form-error').forEach(el => el.remove());
  form.querySelectorAll('.form-input--error').forEach(el => el.classList.remove('form-input--error'));
}

// ========================================
// Utility Functions
// ========================================
function formatNumber(num) {
  return new Intl.NumberFormat('ru-RU').format(num);
}

function formatCurrency(amount, currency = 'RUB') {
  return new Intl.NumberFormat('ru-RU', {
    style: 'currency',
    currency,
    minimumFractionDigits: 0,
    maximumFractionDigits: 0
  }).format(amount);
}

function formatDate(date, options = {}) {
  const defaultOptions = {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
    ...options
  };
  return new Intl.DateTimeFormat('ru-RU', defaultOptions).format(new Date(date));
}

function formatRelativeTime(date) {
  const now = new Date();
  const then = new Date(date);
  const diffMs = now - then;
  const diffSec = Math.floor(diffMs / 1000);
  const diffMin = Math.floor(diffSec / 60);
  const diffHour = Math.floor(diffMin / 60);
  const diffDay = Math.floor(diffHour / 24);

  if (diffSec < 60) return 'только что';
  if (diffMin < 60) return `${diffMin} мин. назад`;
  if (diffHour < 24) return `${diffHour} ч. назад`;
  if (diffDay < 7) return `${diffDay} дн. назад`;
  return formatDate(date);
}

function debounce(fn, delay) {
  let timeoutId;
  return (...args) => {
    clearTimeout(timeoutId);
    timeoutId = setTimeout(() => fn(...args), delay);
  };
}

function throttle(fn, limit) {
  let inThrottle;
  return (...args) => {
    if (!inThrottle) {
      fn(...args);
      inThrottle = true;
      setTimeout(() => inThrottle = false, limit);
    }
  };
}

// ========================================
// Initialize on DOM Ready
// ========================================
document.addEventListener('DOMContentLoaded', async () => {
  // Initialize global components
  initMobileMenu();
  initDropdowns();
  initTabs();

  // Logout button handler
  document.getElementById('btn-logout')?.addEventListener('click', () => {
    api.logout();
  });
  document.getElementById('btn-logout-mobile')?.addEventListener('click', () => {
    api.logout();
  });

  // Initialize auth state
  await initAuth();

  // Dispatch custom event for page-specific init
  document.dispatchEvent(new CustomEvent('app:ready', { detail: { api, state } }));
});

// Export for module usage
export { api, state, showToast, showLoading, hideLoading, serializeForm, setFormErrors, clearFormErrors, formatNumber, formatCurrency, formatDate, formatRelativeTime, escapeHtml, copyToClipboard, debounce, throttle };