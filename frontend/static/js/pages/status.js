/**
 * Status Page - Service status dashboard
 */

import { api } from '../app.js';

const SERVICES = [
    { id: 'api', name: 'API', description: 'REST API для работы с моделями', group: 'Core' },
    { id: 'auth', name: 'Authentication', description: 'Вход, регистрация, токены', group: 'Core' },
    { id: 'billing', name: 'Billing', description: 'Подписки, платежи, счета', group: 'Core' },
    { id: 'dashboard', name: 'Dashboard', description: 'Личный кабинет пользователя', group: 'Frontend' },
    { id: 'docs', name: 'Documentation', description: 'Документация и гайды', group: 'Frontend' },
    { id: 'blog', name: 'Blog', description: 'Блог и статьи', group: 'Frontend' },
    { id: 'models-gpt', name: 'GPT Models', description: 'GPT-4o, GPT-4, GPT-3.5', group: 'Models' },
    { id: 'models-claude', name: 'Claude Models', description: 'Claude 3.5 Sonnet, Opus, Haiku', group: 'Models' },
    { id: 'models-other', name: 'Other Models', description: 'Mistral, Llama, Gemma', group: 'Models' },
];

const INCIDENTS = [
    { date: '2024-01-15', title: 'Деградация API GPT-4o', status: 'resolved', duration: '45 мин', description: 'Повышенная задержка ответов на 15% запросов' },
    { date: '2024-01-08', title: 'Плановое обслуживание БД', status: 'resolved', duration: '2 ч', description: 'Обновление PostgreSQL до 16.2' },
    { date: '2023-12-28', title: 'Проблемы с оплатой Stripe', status: 'resolved', duration: '30 мин', description: 'Временная недоступность создания подписок' },
];

async function init() {
    await loadOverallStatus();
    renderServices();
    renderIncidents();
    setupSubscribeForm();
    
    // Auto-refresh every 60 seconds
    setInterval(loadOverallStatus, 60000);
}

async function loadOverallStatus() {
    try {
        const response = await fetch('/api/health/detailed');
        const data = await response.json();
        
        const badge = document.getElementById('overall-badge');
        const dot = badge?.querySelector('.status-badge__dot');
        const text = badge?.querySelector('.status-badge__text');
        
        if (data.status === 'healthy') {
            badge.className = 'status-badge status-badge--operational';
            if (text) text.textContent = 'Все системы работают';
        } else if (data.status === 'degraded') {
            badge.className = 'status-badge status-badge--degraded';
            if (text) text.textContent = 'Частичная деградация';
        } else {
            badge.className = 'status-badge status-badge--outage';
            if (text) text.textContent = 'Крупный инцидент';
        }
        
        const lastUpdated = document.getElementById('last-updated');
        if (lastUpdated) {
            lastUpdated.textContent = new Date().toLocaleString('ru-RU');
        }
        
        // Update individual services based on health check
        updateServicesFromHealth(data);
        
    } catch (error) {
        console.error('Failed to load status:', error);
        const badge = document.getElementById('overall-badge');
        if (badge) {
            badge.className = 'status-badge status-badge--outage';
            const text = badge.querySelector('.status-badge__text');
            if (text) text.textContent = 'Не удалось загрузить статус';
        }
    }
}

function updateServicesFromHealth(health) {
    const servicesGrid = document.getElementById('services-grid');
    if (!servicesGrid) return;
    
    const checks = health.checks || {};
    
    SERVICES.forEach(service => {
        const card = servicesGrid.querySelector(`[data-service="${service.id}"]`);
        if (!card) return;
        
        let status = 'operational';
        let description = service.description;
        
        if (service.id === 'api') {
            status = checks.database && checks.redis ? 'operational' : 'degraded';
        } else if (service.id === 'auth') {
            status = checks.database && checks.redis ? 'operational' : 'degraded';
        } else if (service.id === 'billing') {
            status = checks.database ? 'operational' : 'degraded';
        }
        
        if (service.id.startsWith('models-')) {
            status = 'operational';
        }
        
        const badge = card.querySelector('.status-badge');
        if (badge) {
            badge.className = `status-badge status-badge--${status}`;
            badge.querySelector('.status-badge__text').textContent = 
                status === 'operational' ? 'Работает' : 
                status === 'degraded' ? 'Деградация' : 'Недоступен';
        }
    });
}

function renderServices() {
    const grid = document.getElementById('services-grid');
    if (!grid) return;
    
    // Group services
    const groups = {};
    SERVICES.forEach(s => {
        if (!groups[s.group]) groups[s.group] = [];
        groups[s.group].push(s);
    });
    
    grid.innerHTML = Object.entries(groups).map(([groupName, services]) => `
        <div class="status-group">
            <h3 class="status-group__title">${groupName}</h3>
            <div class="status-cards">
                ${services.map(s => `
                    <article class="status-card" data-service="${s.id}">
                        <div class="status-card__header">
                            <div class="status-card__info">
                                <h4 class="status-card__name">${s.name}</h4>
                                <p class="status-card__desc">${s.description}</p>
                            </div>
                            <div class="status-badge status-badge--operational">
                                <span class="status-badge__dot"></span>
                                <span class="status-badge__text">Работает</span>
                            </div>
                        </div>
                    </article>
                `).join('')}
            </div>
        </div>
    `).join('');
}

function renderIncidents() {
    const list = document.getElementById('incidents-list');
    if (!list) return;
    
    list.innerHTML = INCIDENTS.map(incident => `
        <article class="incident">
            <div class="incident__header">
                <time class="incident__date" datetime="${incident.date}">${formatDate(incident.date)}</time>
                <span class="incident__status incident__status--${incident.status}">${getStatusLabel(incident.status)}</span>
            </div>
            <h3 class="incident__title">${incident.title}</h3>
            <p class="incident__desc">${incident.description}</p>
            <span class="incident__duration">${incident.duration}</span>
        </article>
    `).join('');
}

function formatDate(dateStr) {
    const date = new Date(dateStr);
    return date.toLocaleDateString('ru-RU', { day: 'numeric', month: 'long', year: 'numeric' });
}

function getStatusLabel(status) {
    const labels = {
        resolved: 'Решено',
        investigating: 'Расследуется',
        identified: 'Причина выявлена',
        monitoring: 'Наблюдение'
    };
    return labels[status] || status;
}

function setupSubscribeForm() {
    const form = document.getElementById('status-subscribe-form');
    if (!form) return;
    
    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const btn = form.querySelector('button[type="submit"]');
        const email = form.querySelector('#subscribe-email').value;
        
        btn.disabled = true;
        btn.textContent = 'Подписка...';
        
        try {
            // TODO: Implement backend endpoint
            await new Promise(r => setTimeout(r, 1000));
            
            showToast('Вы успешно подписались на уведомления!', 'success');
            form.reset();
        } catch (error) {
            showToast('Ошибка при подписке. Попробуйте позже.', 'error');
        } finally {
            btn.disabled = false;
            btn.textContent = 'Подписаться';
        }
    });
}

function showToast(message, type = 'info') {
    const toast = document.createElement('div');
    toast.className = `toast toast--${type}`;
    toast.textContent = message;
    toast.setAttribute('role', 'alert');
    toast.setAttribute('aria-live', 'polite');
    
    document.body.appendChild(toast);
    
    requestAnimationFrame(() => toast.classList.add('toast--show'));
    
    setTimeout(() => {
        toast.classList.remove('toast--show');
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}

// Initialize when DOM is ready
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
} else {
    init();
}