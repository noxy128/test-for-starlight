// Dashboard Page Logic
import { api, showToast, formatRelativeTime, formatNumber, formatCurrency, escapeHtml, copyToClipboard } from '../app.js';

let currentTab = 'overview';
let usageChartTokens = null;
let usageChartRequests = null;
let currentUser = null;

document.addEventListener('app:ready', async () => {
  // Check authentication
  const isAuth = await api.checkAuth();
  if (!isAuth) {
    window.location.href = '/login.html?redirect=' + encodeURIComponent(window.location.pathname + window.location.search);
    return;
  }
  
  // Load user data
  await loadUser();
  
  // Initialize tabs
  initTabs();
  
  // Load initial tab data
  await loadTabData(currentTab);
});

async function loadUser() {
  try {
    currentUser = await api.getCurrentUser();
    updateUserUI(currentUser);
  } catch (error) {
    console.error('Failed to load user:', error);
  }
}

function updateUserUI(user) {
  // Update header/user menu
  const userNameEls = document.querySelectorAll('[data-user-name]');
  userNameEls.forEach(el => el.textContent = user.name || user.email);
  
  const userAvatarEls = document.querySelectorAll('[data-user-avatar]');
  userAvatarEls.forEach(el => {
    if (user.avatar_url) {
      el.innerHTML = `<img src="${escapeHtml(user.avatar_url)}" alt="" style="width: 100%; height: 100%; border-radius: 50%; object-fit: cover;">`;
    } else {
      el.textContent = (user.name || user.email || 'U').charAt(0).toUpperCase();
    }
  });
  
  // Update plan badge
  const planEl = document.querySelector('[data-user-plan]');
  if (planEl) {
    planEl.textContent = user.plan_name || 'Free';
    planEl.className = 'user-mini__plan badge ' + getPlanBadgeClass(user.plan_id);
  }
}

function getPlanBadgeClass(planId) {
  switch (planId) {
    case 'pro': return 'badge--success';
    case 'enterprise': return 'badge--primary';
    default: return 'badge--neutral';
  }
}

function initTabs() {
  // Sidebar navigation
  const navLinks = document.querySelectorAll('.dashboard-nav__link[data-tab]');
  navLinks.forEach(link => {
    link.addEventListener('click', (e) => {
      e.preventDefault();
      switchTab(link.dataset.tab);
    });
  });
  
  // Quick action cards
  const quickActions = document.querySelectorAll('.quick-action[data-tab]');
  quickActions.forEach(action => {
    action.addEventListener('click', (e) => {
      e.preventDefault();
      switchTab(action.dataset.tab);
    });
  });
  
  // Section links
  const sectionLinks = document.querySelectorAll('.dashboard-section__link[data-tab]');
  sectionLinks.forEach(link => {
    link.addEventListener('click', (e) => {
      e.preventDefault();
      switchTab(link.dataset.tab);
    });
  });
  
  // Handle hash on load
  const hash = window.location.hash.slice(1);
  if (hash && document.querySelector(`[data-tab="${hash}"]`)) {
    switchTab(hash);
  }
  
  // Listen for hash changes
  window.addEventListener('hashchange', () => {
    const hash = window.location.hash.slice(1);
    if (hash && document.querySelector(`[data-tab="${hash}"]`)) {
      switchTab(hash);
    }
  });
}

async function switchTab(tabId) {
  if (tabId === currentTab) return;
  
  // Update URL hash
  window.location.hash = tabId;
  
  // Update sidebar active state
  document.querySelectorAll('.dashboard-nav__link').forEach(link => {
    link.classList.toggle('dashboard-nav__link--active', link.dataset.tab === tabId);
  });
  
  // Update tab panels
  document.querySelectorAll('.dashboard-tab').forEach(tab => {
    tab.hidden = tab.id !== `tab-${tabId}`;
  });
  
  // Update header
  updateTabHeader(tabId);
  
  currentTab = tabId;
  
  // Load tab data
  await loadTabData(tabId);
}

function updateTabHeader(tabId) {
  const titles = {
    overview: 'Обзор',
    usage: 'Использование',
    'api-keys': 'API ключи',
    subscription: 'Подписка',
    settings: 'Настройки'
  };
  
  const subtitles = {
    overview: 'Добро пожаловать в ваш личный кабинет',
    usage: 'Статистика потребления токенов и запросов',
    'api-keys': 'Управление ключами доступа к API',
    subscription: 'Управление вашим тарифным планом и балансом',
    settings: 'Профиль, безопасность и уведомления'
  };
  
  document.getElementById('dashboard-title').textContent = titles[tabId] || 'Дашборд';
  document.getElementById('dashboard-subtitle').textContent = subtitles[tabId] || '';
}

async function loadTabData(tabId) {
  switch (tabId) {
    case 'overview':
      await Promise.all([
        loadOverviewStats(),
        loadRecentActivity()
      ]);
      break;
    case 'usage':
      await Promise.all([
        loadUsageModels(),
        loadUsageData()
      ]);
      break;
    case 'api-keys':
      await loadApiKeys();
      break;
    case 'subscription':
      await Promise.all([
        loadCurrentPlan(),
        loadAvailablePlans(),
        loadBillingHistory()
      ]);
      break;
    case 'settings':
      await loadSettings();
      break;
  }
}

// ========================================
// OVERVIEW TAB
// ========================================
async function loadOverviewStats() {
  try {
    const stats = await api.getUsageStats('month');
    
    document.getElementById('stat-tokens').textContent = formatNumber(stats.tokens_remaining || 0);
    document.getElementById('stat-requests-today').textContent = formatNumber(stats.requests_today || 0);
    document.getElementById('stat-latency').textContent = stats.avg_latency_ms ? `${stats.avg_latency_ms}мс` : '—';
    document.getElementById('stat-api-keys').textContent = stats.active_api_keys || 0;
  } catch (error) {
    console.error('Failed to load overview stats:', error);
  }
}

async function loadRecentActivity() {
  try {
    const activity = await api.getRecentActivity(10);
    const container = document.getElementById('activity-list');
    
    if (!container) return;
    
    if (!activity || activity.length === 0) {
      container.innerHTML = `
        <div class="empty-state" style="padding: var(--space-8); text-align: center;">
          <svg class="empty-state__icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="M9 5H7a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-2M9 5a2 2 0 0 0 2 2h2a2 2 0 0 0 2-2M9 5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2m-6 9l2 2 4-4"/></svg>
          <p class="empty-state__title" style="font-size: var(--font-size-base); margin-bottom: var(--space-1);">Активности пока нет</p>
          <p class="empty-state__description" style="font-size: var(--font-size-sm);">Ваши недавние действия появятся здесь</p>
        </div>
      `;
      return;
    }
    
    container.innerHTML = activity.map(item => renderActivityItem(item)).join('');
  } catch (error) {
    console.error('Failed to load recent activity:', error);
  }
}

function renderActivityItem(item) {
  const icons = {
    request: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>',
    api_key_created: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>',
    subscription_changed: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="2" y="4" width="20" height="16" rx="2"/><path d="M6 12h12"/></svg>',
    payment: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><line x1="12" y1="1" x2="12" y2="23"/><path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/></svg>',
    login: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4"/><polyline points="10 17 15 12 10 7"/><line x1="15" y1="12" x2="3" y2="12"/></svg>'
  };
  
  const icon = icons[item.type] || icons.request;
  
  return `
    <div class="activity-item">
      <div class="activity-item__icon">${icon}</div>
      <div class="activity-item__content">
        <div class="activity-item__title">${escapeHtml(item.title)}</div>
        <div class="activity-item__meta">
          ${item.description ? `<span class="activity-item__description">${escapeHtml(item.description)}</span>` : ''}
          <time class="activity-item__time" datetime="${item.created_at}">${formatRelativeTime(item.created_at)}</time>
        </div>
      </div>
      ${item.metadata?.tokens ? `<span class="activity-item__tokens">${formatNumber(item.metadata.tokens)} токенов</span>` : ''}
    </div>
  `;
}

// ========================================
// USAGE TAB
// ========================================
async function loadUsageModels() {
  try {
    const models = await api.getAvailableModels();
    const select = document.getElementById('usage-model');
    
    if (!select) return;
    
    models.forEach(model => {
      const option = document.createElement('option');
      option.value = model.id;
      option.textContent = model.name;
      select.appendChild(option);
    });
  } catch (error) {
    console.error('Failed to load models:', error);
  }
}

async function loadUsageData() {
  const period = document.getElementById('usage-period')?.value || 'week';
  const model = document.getElementById('usage-model')?.value || '';
  
  try {
    const [summary, details] = await Promise.all([
      api.getUsageSummary(period, model),
      api.getUsageDetails(period, model, 1, 50)
    ]);
    
    renderUsageCharts(summary);
    renderUsageTable(details.items || []);
  } catch (error) {
    console.error('Failed to load usage data:', error);
  }
}

function renderUsageCharts(summary) {
  // Tokens chart
  const tokensCtx = document.getElementById('tokens-chart')?.getContext('2d');
  if (tokensCtx) {
    if (usageChartTokens) usageChartTokens.destroy();
    
    usageChartTokens = new Chart(tokensCtx, {
      type: 'line',
      data: {
        labels: summary.daily.map(d => d.date),
        datasets: [
          {
            label: 'Входящие',
            data: summary.daily.map(d => d.input_tokens),
            borderColor: 'var(--color-brand-500)',
            backgroundColor: 'rgba(99, 102, 241, 0.1)',
            fill: true,
            tension: 0.3
          },
          {
            label: 'Исходящие',
            data: summary.daily.map(d => d.output_tokens),
            borderColor: 'var(--color-accent-500)',
            backgroundColor: 'rgba(249, 115, 22, 0.1)',
            fill: true,
            tension: 0.3
          }
        ]
      },
      options: getChartOptions('Токены')
    });
  }
  
  // Requests chart
  const requestsCtx = document.getElementById('requests-chart')?.getContext('2d');
  if (requestsCtx) {
    if (usageChartRequests) usageChartRequests.destroy();
    
    usageChartRequests = new Chart(requestsCtx, {
      type: 'bar',
      data: {
        labels: summary.daily.map(d => d.date),
        datasets: [{
          label: 'Запросов',
          data: summary.daily.map(d => d.requests),
          backgroundColor: 'var(--color-brand-500)',
          borderRadius: 4
        }]
      },
      options: getChartOptions('Запросы')
    });
  }
}

function getChartOptions(title) {
  return {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: {
        display: title === 'Токены',
        position: 'top',
        labels: {
          usePointStyle: true,
          padding: 16,
          font: { family: 'Inter', size: 12 }
        }
      },
      title: {
        display: false
      }
    },
    scales: {
      x: {
        grid: { display: false },
        ticks: { font: { family: 'Inter', size: 11 }, color: 'var(--color-text-tertiary)' }
      },
      y: {
        beginAtZero: true,
        grid: { color: 'var(--color-border-light)' },
        ticks: { font: { family: 'Inter', size: 11 }, color: 'var(--color-text-tertiary)' }
      }
    },
    interaction: { intersect: false, mode: 'index' }
  };
}

function renderUsageTable(items) {
  const tbody = document.getElementById('usage-table-body');
  if (!tbody) return;
  
  if (!items || items.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="6" style="text-align: center; padding: var(--space-8); color: var(--color-text-secondary);">
          Данных за выбранный период нет
        </td>
      </tr>
    `;
    return;
  }
  
  tbody.innerHTML = items.map(item => `
    <tr>
      <td>${formatRelativeTime(item.date)}</td>
      <td><code style="font-size: var(--font-size-sm);">${escapeHtml(item.model_name)}</code></td>
      <td>${formatNumber(item.requests)}</td>
      <td>${formatNumber(item.input_tokens)}</td>
      <td>${formatNumber(item.output_tokens)}</td>
      <td>${formatCurrency(item.cost)}</td>
    </tr>
  `).join('');
}

// Event listeners for usage filters
document.addEventListener('change', async (e) => {
  if (e.target.id === 'usage-period' || e.target.id === 'usage-model') {
    await loadUsageData();
  }
});

// Export CSV
document.getElementById('btn-export-usage')?.addEventListener('click', async () => {
  const period = document.getElementById('usage-period')?.value || 'week';
  const model = document.getElementById('usage-model')?.value || '';
  
  try {
    const csv = await api.exportUsageCSV(period, model);
    downloadFile(csv, `usage-${period}-${Date.now()}.csv`, 'text/csv');
    showToast('Файл загружен', 'success');
  } catch (error) {
    showToast('Ошибка при экспорте', 'error');
  }
});

// ========================================
// API KEYS TAB
// ========================================
async function loadApiKeys() {
  try {
    const keys = await api.getApiKeys();
    const container = document.getElementById('api-keys-list');
    
    if (!container) return;
    
    if (!keys || keys.length === 0) {
      container.innerHTML = `
        <div class="empty-state">
          <svg class="empty-state__icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>
          <h3 class="empty-state__title">API ключей нет</h3>
          <p class="empty-state__description">Создайте первый ключ для работы с API</p>
          <button class="btn btn--primary" style="margin-top: var(--space-4);" id="btn-create-first-key">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
            Создать ключ
          </button>
        </div>
      `;
      document.getElementById('btn-create-first-key')?.addEventListener('click', () => openCreateKeyModal());
      return;
    }
    
    container.innerHTML = keys.map(key => renderApiKey(key)).join('');
    
    // Add event listeners
    container.querySelectorAll('.btn-copy-key').forEach(btn => {
      btn.addEventListener('click', () => copyApiKey(btn.dataset.key));
    });
    
    container.querySelectorAll('.btn-revoke-key').forEach(btn => {
      btn.addEventListener('click', () => revokeApiKey(btn.dataset.id, btn.dataset.name));
    });
    
  } catch (error) {
    console.error('Failed to load API keys:', error);
  }
}

function renderApiKey(key) {
  const statusClass = key.is_active ? 'badge--success' : 'badge--neutral';
  const statusText = key.is_active ? 'Активен' : 'Отозван';
  const maskedKey = key.prefix + '••••••••••••' + key.suffix;
  
  return `
    <article class="api-key-card">
      <header class="api-key-card__header">
        <div class="api-key-card__info">
          <h3 class="api-key-card__name">${escapeHtml(key.name)}</h3>
          <div class="api-key-card__meta">
            <span class="badge ${statusClass}">${statusText}</span>
            ${key.expires_at ? `<time class="api-key-card__expires" datetime="${key.expires_at}">Истекает ${formatRelativeTime(key.expires_at)}</time>` : '<span class="api-key-card__expires">Бессрочно</span>'}
          </div>
        </div>
        <div class="api-key-card__actions">
          ${key.is_active ? `
            <button class="btn btn--ghost btn--sm btn-copy-key" data-key="${escapeHtml(key.full_key || maskedKey)}" ${!key.full_key ? 'title="Полный ключ не доступен"' : ''}>
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
              Копировать
            </button>
          ` : ''}
          <button class="btn btn--ghost btn--sm btn--danger btn-revoke-key" data-id="${key.id}" data-name="${escapeHtml(key.name)}" ${!key.is_active ? 'disabled' : ''}>
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>
            ${key.is_active ? 'Отозвать' : 'Удален'}
          </button>
        </div>
      </header>
      <div class="api-key-card__key">
        <code class="api-key-value">${escapeHtml(maskedKey)}</code>
      </div>
      <footer class="api-key-card__footer">
        <span class="api-key-card__created">Создан ${formatRelativeTime(key.created_at)}</span>
        ${key.last_used_at ? `<span class="api-key-card__last-used">Последнее использование: ${formatRelativeTime(key.last_used_at)}</span>` : ''}
      </footer>
    </article>
  `;
}

function openCreateKeyModal() {
  const modal = document.getElementById('modal-create-key');
  const form = document.getElementById('form-create-key');
  
  if (modal) {
    modal.hidden = false;
    form.reset();
    document.getElementById('key-name').focus();
    
    // Trap focus
    trapFocus(modal);
  }
}

function closeCreateKeyModal() {
  const modal = document.getElementById('modal-create-key');
  if (modal) modal.hidden = true;
}

document.getElementById('btn-create-api-key')?.addEventListener('click', openCreateKeyModal);
document.getElementById('modal-create-key-close')?.addEventListener('click', closeCreateKeyModal);
document.getElementById('btn-cancel-create-key')?.addEventListener('click', closeCreateKeyModal);
document.getElementById('modal-create-key')?.addEventListener('click', (e) => {
  if (e.target === e.currentTarget) closeCreateKeyModal();
});

document.getElementById('form-create-key')?.addEventListener('submit', async (e) => {
  e.preventDefault();

  const form = e.target;
  const submitBtn = form.querySelector('button[type="submit"]');
  const formData = new FormData(form);

  submitBtn.disabled = true;
  submitBtn.textContent = 'Создание...';

  try {
    const expiresInDays = parseInt(formData.get('expires_in_days')) || 0;
    const rateLimited = formData.has('rate_limited');

    const data = {
      name: formData.get('name'),
      expires_at: expiresInDays > 0 ? new Date(Date.now() + expiresInDays * 24 * 60 * 60 * 1000).toISOString() : null,
      rate_limit_rpm: rateLimited ? 60 : null,
      rate_limit_rpd: rateLimited ? 86400 : null
    };

    const result = await api.createApiKey(data);
    
    closeCreateKeyModal();
    showModalShowKey(result.key);
    
    // Reload keys list
    await loadApiKeys();
    
  } catch (error) {
    showToast(error.message || 'Ошибка при создании ключа', 'error');
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = 'Создать ключ';
  }
});

function showModalShowKey(key) {
  const modal = document.getElementById('modal-show-key');
  const keyEl = document.getElementById('new-api-key');
  
  if (modal && keyEl) {
    keyEl.textContent = key;
    modal.hidden = false;
    trapFocus(modal);
  }
}

function closeShowKeyModal() {
  const modal = document.getElementById('modal-show-key');
  if (modal) modal.hidden = true;
}

document.getElementById('btn-copy-key')?.addEventListener('click', async () => {
  const keyEl = document.getElementById('new-api-key');
  if (keyEl) {
    await copyToClipboard(keyEl.textContent);
    showToast('Ключ скопирован', 'success');
  }
});

document.getElementById('btn-done-key')?.addEventListener('click', closeShowKeyModal);
document.getElementById('modal-show-key')?.addEventListener('click', (e) => {
  if (e.target === e.currentTarget) closeShowKeyModal();
});

async function copyApiKey(key) {
  if (key.includes('•')) {
    showToast('Полный ключ недоступен. Создайте новый ключ.', 'warning');
    return;
  }
  
  await copyToClipboard(key);
  showToast('Ключ скопирован в буфер обмена', 'success');
}

async function revokeApiKey(id, name) {
  if (!confirm(`Отозвать ключ "${name}"? Это действие нельзя отменить.`)) return;
  
  try {
    await api.revokeApiKey(id);
    showToast('Ключ отозван', 'success');
    await loadApiKeys();
  } catch (error) {
    showToast('Ошибка при отзыве ключа', 'error');
  }
}

// ========================================
// SUBSCRIPTION TAB
// ========================================
async function loadCurrentPlan() {
  try {
    const plan = await api.getCurrentPlan();
    const container = document.getElementById('current-plan-card');
    
    if (!container) return;
    
    if (!plan) {
      container.innerHTML = `
        <div class="alert alert--info">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>
          У вас нет активной подписки. Выберите тариф ниже.
        </div>
      `;
      return;
    }
    
    const isActive = plan.status === 'active';
    const statusClass = isActive ? 'badge--success' : 'badge--warning';
    const statusText = isActive ? 'Активна' : 'Истекает скоро';
    
    container.innerHTML = `
      <div class="current-plan-card__header">
        <div class="current-plan-card__info">
          <div class="current-plan-card__badge badge ${getPlanBadgeClass(plan.plan_id)}">${escapeHtml(plan.plan_name)}</div>
          <h2 class="current-plan-card__title">${escapeHtml(plan.plan_name)}</h2>
          <p class="current-plan-card__description">${escapeHtml(plan.description)}</p>
        </div>
        <div class="current-plan-card__status">
          <span class="badge ${statusClass}">${statusText}</span>
          ${plan.tokens_included ? `<span class="current-plan-card__tokens">${formatNumber(plan.tokens_included)} токенов/мес</span>` : ''}
        </div>
      </div>
      <div class="current-plan-card__details">
        <div class="current-plan-detail">
          <span class="current-plan-detail__label">Стоимость</span>
          <span class="current-plan-detail__value">${plan.price_monthly > 0 ? formatCurrency(plan.price_monthly) + '/мес' : 'Бесплатно'}</span>
        </div>
        <div class="current-plan-detail">
          <span class="current-plan-detail__label">Токенов в месяц</span>
          <span class="current-plan-detail__value">${plan.tokens_included ? formatNumber(plan.tokens_included) : 'Не ограничено'}</span>
        </div>
        <div class="current-plan-detail">
          <span class="current-plan-detail__label">Модели</span>
          <span class="current-plan-detail__value">${plan.models_access?.join(', ') || 'Базовые'}</span>
        </div>
        <div class="current-plan-detail">
          <span class="current-plan-detail__label">${isActive ? 'Следующее списание' : 'Истекает'}</span>
          <span class="current-plan-detail__value">${plan.current_period_end ? formatRelativeTime(plan.current_period_end) : '—'}</span>
        </div>
      </div>
      <div class="current-plan-card__actions">
        ${isActive ? `
          <button class="btn btn--secondary" id="btn-manage-subscription">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>
            Управлять подпиской
          </button>
          <button class="btn btn--ghost btn--danger" id="btn-cancel-subscription">
            Отменить подписку
          </button>
        ` : `
          <button class="btn btn--primary" id="btn-renew-subscription">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/><path d="M21 21v-5h-5"/></svg>
            Продлить
          </button>
        `}
      </div>
    `;
    
    document.getElementById('btn-manage-subscription')?.addEventListener('click', () => {
      showToast('Перенаправление в биллинг...', 'info');
      // window.location.href = '/billing';
    });
    
    document.getElementById('btn-cancel-subscription')?.addEventListener('click', async () => {
      if (confirm('Отменить подписку? Доступ сохранится до конца оплаченного периода.')) {
        try {
          await api.cancelSubscription();
          showToast('Подписка отменена', 'success');
          await loadCurrentPlan();
        } catch (error) {
          showToast('Ошибка при отмене', 'error');
        }
      }
    });
    
    document.getElementById('btn-renew-subscription')?.addEventListener('click', () => {
      document.getElementById('tab-subscription')?.scrollIntoView({ behavior: 'smooth' });
    });
    
  } catch (error) {
    console.error('Failed to load current plan:', error);
  }
}

async function loadAvailablePlans() {
  try {
    const plans = await api.getAvailablePlans();
    const container = document.getElementById('plans-grid');
    
    if (!container) return;
    
    container.innerHTML = plans.map(plan => renderPlanCard(plan)).join('');
    
    // Add event listeners
    container.querySelectorAll('.btn-select-plan').forEach(btn => {
      btn.addEventListener('click', () => selectPlan(btn.dataset.planId));
    });
    
  } catch (error) {
    console.error('Failed to load plans:', error);
  }
}

function renderPlanCard(plan) {
  const isCurrent = plan.is_current;
  const isPopular = plan.is_popular;
  
  return `
    <article class="plan-card ${isCurrent ? 'plan-card--current' : ''} ${isPopular ? 'plan-card--popular' : ''}">
      ${isPopular ? '<span class="plan-card__popular">Популярный</span>' : ''}
      ${isCurrent ? '<span class="plan-card__current">Текущий</span>' : ''}
      
      <header class="plan-card__header">
        <h3 class="plan-card__name">${escapeHtml(plan.name)}</h3>
        <p class="plan-card__description">${escapeHtml(plan.description)}</p>
      </header>
      
      <div class="plan-card__price">
        <span class="plan-card__amount">${plan.price_monthly > 0 ? formatCurrency(plan.price_monthly) : 'Бесплатно'}</span>
        <span class="plan-card__period">/мес</span>
      </div>
      
      <ul class="plan-card__features">
        <li><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true"><polyline points="20 6 9 17 4 12"/></svg> ${plan.tokens_included ? formatNumber(plan.tokens_included) + ' токенов в месяц' : 'Неограниченные токены'}</li>
        <li><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true"><polyline points="20 6 9 17 4 12"/></svg> Доступ к ${plan.models_count || 'всем'} моделям</li>
        <li><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true"><polyline points="20 6 9 17 4 12"/></svg> Приоритетная поддержка</li>
        ${plan.features?.map(f => `<li><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true"><polyline points="20 6 9 17 4 12"/></svg> ${escapeHtml(f)}</li>`).join('') || ''}
      </ul>
      
      <button class="btn btn--primary btn--block btn-select-plan" data-plan-id="${plan.id}" ${isCurrent ? 'disabled' : ''}>
        ${isCurrent ? 'Текущий тариф' : plan.price_monthly > 0 ? 'Выбрать тариф' : 'Начать бесплатно'}
      </button>
    </article>
  `;
}

async function selectPlan(planId) {
  try {
    const checkoutUrl = await api.createCheckoutSession(planId);
    if (checkoutUrl) {
      window.location.href = checkoutUrl;
    }
  } catch (error) {
    showToast('Ошибка при оформлении подписки', 'error');
  }
}

async function loadBillingHistory() {
  try {
    const history = await api.getBillingHistory(20);
    const tbody = document.getElementById('billing-table-body');
    
    if (!tbody) return;
    
    if (!history || history.length === 0) {
      tbody.innerHTML = `
        <tr>
          <td colspan="5" style="text-align: center; padding: var(--space-8); color: var(--color-text-secondary);">
            История платежей пуста
          </td>
        </tr>
      `;
      return;
    }
    
    tbody.innerHTML = history.map(item => `
      <tr>
        <td>${formatRelativeTime(item.created_at)}</td>
        <td>${escapeHtml(item.description)}</td>
        <td>${formatCurrency(item.amount)} ${item.currency}</td>
        <td><span class="badge ${getBillingStatusBadge(item.status)}">${getBillingStatusText(item.status)}</span></td>
        <td>
          ${item.receipt_url ? `<a href="${escapeHtml(item.receipt_url)}" class="btn btn--ghost btn--sm" target="_blank">Чек</a>` : ''}
        </td>
      </tr>
    `).join('');
    
  } catch (error) {
    console.error('Failed to load billing history:', error);
  }
}

function getBillingStatusBadge(status) {
  switch (status) {
    case 'succeeded': return 'badge--success';
    case 'pending': return 'badge--warning';
    case 'failed': return 'badge--danger';
    case 'refunded': return 'badge--info';
    default: return 'badge--neutral';
  }
}

function getBillingStatusText(status) {
  switch (status) {
    case 'succeeded': return 'Успешно';
    case 'pending': return 'Ожидает';
    case 'failed': return 'Ошибка';
    case 'refunded': return 'Возврат';
    default: return status;
  }
}

// ========================================
// SETTINGS TAB
// ========================================
async function loadSettings() {
  try {
    const user = await api.getCurrentUser();
    
    // Profile form
    document.getElementById('profile-name').value = user.name || '';
    document.getElementById('profile-email').value = user.email || '';
    
    const avatarPreview = document.getElementById('avatar-preview');
    if (user.avatar_url && avatarPreview) {
      avatarPreview.innerHTML = `<img src="${escapeHtml(user.avatar_url)}" alt="" style="width: 100%; height: 100%; border-radius: 50%; object-fit: cover;">`;
    }
    
    // Avatar upload
    document.getElementById('profile-avatar')?.addEventListener('change', (e) => {
      const file = e.target.files[0];
      if (file) {
        const reader = new FileReader();
        reader.onload = (event) => {
          if (avatarPreview) {
            avatarPreview.innerHTML = `<img src="${event.target.result}" alt="" style="width: 100%; height: 100%; border-radius: 50%; object-fit: cover;">`;
          }
        };
        reader.readAsDataURL(file);
      }
    });
    
  } catch (error) {
    console.error('Failed to load settings:', error);
  }
}

// Profile form
document.getElementById('form-profile')?.addEventListener('submit', async (e) => {
  e.preventDefault();
  
  const form = e.target;
  const formData = new FormData(form);
  const submitBtn = form.querySelector('button[type="submit"]');
  
  submitBtn.disabled = true;
  submitBtn.textContent = 'Сохранение...';
  
  try {
    const data = {
      name: formData.get('name'),
      email: formData.get('email')
    };
    
    const avatarFile = formData.get('avatar');
    if (avatarFile && avatarFile.size > 0) {
      // Upload avatar first
      const avatarUrl = await api.uploadAvatar(avatarFile);
      data.avatar_url = avatarUrl;
    }
    
    await api.updateProfile(data);
    showToast('Профиль обновлен', 'success');
    
    // Update UI
    const user = await api.getCurrentUser();
    updateUserUI(user);
    
  } catch (error) {
    showToast(error.message || 'Ошибка при сохранении', 'error');
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = 'Сохранить изменения';
  }
});

// Security form
document.getElementById('form-security')?.addEventListener('submit', async (e) => {
  e.preventDefault();
  
  const form = e.target;
  const formData = new FormData(form);
  const submitBtn = form.querySelector('button[type="submit"]');
  
  const newPassword = formData.get('new_password');
  const confirmPassword = formData.get('confirm_password');
  
  if (newPassword !== confirmPassword) {
    showToast('Пароли не совпадают', 'error');
    return;
  }
  
  submitBtn.disabled = true;
  submitBtn.textContent = 'Обновление...';
  
  try {
    await api.changePassword({
      current_password: formData.get('current_password'),
      new_password: newPassword
    });
    
    showToast('Пароль изменен', 'success');
    form.reset();
    
  } catch (error) {
    showToast(error.message || 'Ошибка при смене пароля', 'error');
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = 'Обновить пароль';
  }
});

// Notifications form
document.getElementById('form-notifications')?.addEventListener('submit', async (e) => {
  e.preventDefault();
  
  const form = e.target;
  const formData = new FormData(form);
  const submitBtn = form.querySelector('button[type="submit"]');
  
  submitBtn.disabled = true;
  submitBtn.textContent = 'Сохранение...';
  
  try {
    await api.updateNotificationPreferences({
      newsletter: formData.has('newsletter'),
      usage_alerts: formData.has('usage_alerts'),
      receipts: formData.has('receipts')
    });
    
    showToast('Настройки сохранены', 'success');
    
  } catch (error) {
    showToast('Ошибка при сохранении', 'error');
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = 'Сохранить настройки';
  }
});

// Delete account
document.getElementById('btn-delete-account')?.addEventListener('click', async () => {
  const email = prompt('Для подтверждения введите ваш email:');
  if (!email) return;
  
  const confirmText = 'Я понимаю, что это действие необратимо. Все мои данные будут удалены навсегда.';
  const confirmed = confirm(confirmText);
  if (!confirmed) return;
  
  try {
    await api.deleteAccount(email);
    showToast('Аккаунт удален', 'success');
    await api.logout();
    window.location.href = '/';
  } catch (error) {
    showToast(error.message || 'Ошибка при удалении', 'error');
  }
});

// ========================================
// UTILITIES
// ========================================
function trapFocus(element) {
  const focusableElements = element.querySelectorAll(
    'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
  );
  
  const firstElement = focusableElements[0];
  const lastElement = focusableElements[focusableElements.length - 1];
  
  firstElement?.focus();
  
  element.addEventListener('keydown', function handleTab(e) {
    if (e.key !== 'Tab') return;
    
    if (e.shiftKey) {
      if (document.activeElement === firstElement) {
        e.preventDefault();
        lastElement?.focus();
      }
    } else {
      if (document.activeElement === lastElement) {
        e.preventDefault();
        firstElement?.focus();
      }
    }
  });
  
  // Clean up on close
  const closeHandler = () => {
    element.removeEventListener('keydown', handleTab);
  };
  
  element.addEventListener('transitionend', closeHandler, { once: true });
}

function downloadFile(content, filename, contentType) {
  const blob = new Blob([content], { type: contentType });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}