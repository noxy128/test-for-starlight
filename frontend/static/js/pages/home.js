// Home Page Specific Logic
import { api, formatNumber } from '../app.js';

document.addEventListener('app:ready', async () => {
  // Load plans
  await loadPlans();
  
  // Load blog posts
  await loadBlogPosts();
  
  // Initialize plan toggle
  initPlanToggle();
});

async function loadPlans() {
  const grid = document.querySelector('.plans__grid');
  if (!grid) return;

  try {
    // Show skeletons
    grid.innerHTML = Array(3).fill(0).map(() => planSkeleton()).join('');

    const plans = await api.getPlans();
    
    grid.innerHTML = plans.map(plan => renderPlanCard(plan)).join('');
    
    // Add click handlers for subscribe buttons
    grid.querySelectorAll('[data-plan-id]').forEach(btn => {
      btn.addEventListener('click', handleSubscribe);
    });
  } catch (error) {
    console.error('Failed to load plans:', error);
    grid.innerHTML = `
      <div class="alert alert--error" style="grid-column: 1 / -1; text-align: center;">
        <p>Не удалось загрузить тарифы. <a href="#" onclick="loadPlans(); return false;">Попробовать снова</a></p>
      </div>
    `;
  }
}

function planSkeleton() {
  return `
    <article class="plan-card skeleton-card" aria-hidden="true">
      <div class="skeleton skeleton-text" style="width: 60%; height: 24px; margin-bottom: 8px;"></div>
      <div class="skeleton skeleton-text" style="width: 80%; height: 16px; margin-bottom: 24px;"></div>
      <div class="skeleton skeleton-text" style="width: 100px; height: 48px; margin-bottom: 24px;"></div>
      <div class="skeleton skeleton-text" style="width: 100%; height: 16px; margin-bottom: 12px;"></div>
      <div class="skeleton skeleton-text" style="width: 100%; height: 16px; margin-bottom: 12px;"></div>
      <div class="skeleton skeleton-text" style="width: 100%; height: 16px; margin-bottom: 12px;"></div>
      <div class="skeleton skeleton-text" style="width: 100%; height: 16px; margin-bottom: 24px;"></div>
      <div class="skeleton" style="width: 100%; height: 48px; border-radius: 8px;"></div>
    </article>
  `;
}

function renderPlanCard(plan) {
  const isPopular = plan.is_popular;
  const monthlyPrice = plan.price_monthly / 100; // Assuming stored in kopecks
  const yearlyPrice = plan.price_yearly / 100;
  
  const features = plan.features || [];
  const featureList = [
    `${plan.tokens_per_month.toLocaleString()} токенов/мес`,
    `${plan.images_per_month} генераций изображений`,
    plan.video_minutes_per_month > 0 ? `${plan.video_minutes_per_month} мин видео` : null,
    plan.audio_minutes_per_month > 0 ? `${plan.audio_minutes_per_month} мин аудио` : null,
    `API: ${plan.api_requests_per_day} запросов/день`,
    plan.priority > 0 ? 'Приоритетная поддержка' : null,
    ...features.custom || []
  ].filter(Boolean);

  return `
    <article class="plan-card ${isPopular ? 'plan-card--popular' : ''}" data-plan-id="${plan.id}">
      ${isPopular ? '<span class="plan-card__badge">Популярный</span>' : ''}
      <h3 class="plan-card__name">${escapeHtml(plan.name)}</h3>
      <p class="plan-card__description">${escapeHtml(plan.description || '')}</p>
      <div class="plan-card__price">
        <span class="plan-card__price-amount" data-monthly="${monthlyPrice}" data-yearly="${yearlyPrice}">${monthlyPrice}</span>
        <span class="plan-card__price-period">₽/мес</span>
      </div>
      <ul class="plan-card__features">
        ${featureList.map(f => `
          <li class="plan-card__feature">
            <svg class="plan-card__feature-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><polyline points="20 6 9 17 4 12"/></svg>
            ${escapeHtml(f)}
          </li>
        `).join('')}
      </ul>
      <button 
        class="btn btn--primary btn--block" 
        data-plan-id="${plan.id}"
        data-plan-name="${escapeHtml(plan.name)}"
      >
        ${isPopular ? 'Выбрать' : 'Начать'}
      </button>
    </article>
  `;
}

function initPlanToggle() {
  const toggle = document.querySelector('.plans__toggle');
  if (!toggle) return;

  const buttons = toggle.querySelectorAll('.plans__toggle-btn');
  const priceElements = document.querySelectorAll('.plan-card__price-amount');
  const periodElements = document.querySelectorAll('.plan-card__price-period');

  buttons.forEach(btn => {
    btn.addEventListener('click', () => {
      const period = btn.dataset.period;
      const isYearly = period === 'yearly';

      // Update buttons
      buttons.forEach(b => {
        b.setAttribute('aria-selected', b === btn);
      });

      // Update prices
      priceElements.forEach(el => {
        const price = isYearly ? el.dataset.yearly : el.dataset.monthly;
        el.textContent = price;
      });

      // Update period text
      periodElements.forEach(el => {
        el.textContent = isYearly ? '₽/год' : '₽/мес';
      });
    });
  });
}

async function handleSubscribe(e) {
  const btn = e.currentTarget;
  const planId = parseInt(btn.dataset.planId);
  const planName = btn.dataset.planName;

  // Check if authenticated
  const user = await checkAuth();
  if (!user) {
    // Redirect to login with return URL
    window.location.href = `/login.html?redirect=/register.html&plan=${planId}`;
    return;
  }

  // Show loading
  btn.classList.add('btn--loading');
  btn.disabled = true;

  try {
    const result = await api.subscribe(planId, 'monthly');
    
    if (result.client_token) {
      // Redirect to payment widget
      window.location.href = `/pay.html?token=${result.client_token}`;
    } else {
      showToast(`Вы успешно подписались на ${planName}!`, 'success');
      // Refresh user data
      window.location.reload();
    }
  } catch (error) {
    showToast(error.message || 'Ошибка при оформлении подписки', 'error');
  } finally {
    btn.classList.remove('btn--loading');
    btn.disabled = false;
  }
}

async function loadBlogPosts() {
  const grid = document.querySelector('.blog-preview__grid');
  if (!grid) return;

  try {
    grid.innerHTML = Array(3).fill(0).map(() => blogCardSkeleton()).join('');

    const response = await api.getPosts({ page_size: 3 });
    const posts = response.items || [];

    if (posts.length === 0) {
      grid.innerHTML = '<p style="grid-column: 1 / -1; text-align: center; color: var(--color-text-tertiary);">Статей пока нет</p>';
      return;
    }

    grid.innerHTML = posts.map(post => renderBlogCard(post)).join('');
  } catch (error) {
    console.error('Failed to load blog posts:', error);
    grid.innerHTML = `
      <div class="alert alert--error" style="grid-column: 1 / -1; text-align: center;">
        <p>Не удалось загрузить статьи.</p>
      </div>
    `;
  }
}

function blogCardSkeleton() {
  return `
    <article class="blog-card skeleton-card" aria-hidden="true">
      <div class="skeleton skeleton-image"></div>
      <div style="padding: 20px;">
        <div class="skeleton skeleton-text" style="width: 80px; height: 12px; margin-bottom: 8px;"></div>
        <div class="skeleton skeleton-text" style="width: 100%; height: 24px; margin-bottom: 12px;"></div>
        <div class="skeleton skeleton-text" style="width: 100%; height: 16px; margin-bottom: 8px;"></div>
        <div class="skeleton skeleton-text" style="width: 70%; height: 16px; margin-bottom: 8px;"></div>
        <div class="skeleton skeleton-text" style="width: 50%; height: 16px;"></div>
      </div>
    </article>
  `;
}

function renderBlogCard(post) {
  const readTime = Math.max(1, Math.round((post.content?.length || 1000) / 200 / 5));
  
  return `
    <article class="blog-card">
      ${post.cover_image_url ? `
        <img 
          class="blog-card__image" 
          src="${escapeHtml(post.cover_image_url)}" 
          alt=""
          loading="lazy"
        >
      ` : `
        <div class="blog-card__image" style="background: linear-gradient(135deg, var(--color-brand-100), var(--color-accent-100)); display: flex; align-items: center; justify-content: center;">
          <svg width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="var(--color-brand-300)" stroke-width="1" aria-hidden="true">
            <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/>
            <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>
            <path d="M12 14h.01"/>
          </svg>
        </div>
      `}
      <div class="blog-card__content">
        <div class="blog-card__meta">
          ${post.category ? `<span class="blog-card__category">${escapeHtml(post.category)}</span>` : ''}
          <span class="blog-card__read-time">${readTime} мин. чтения</span>
        </div>
        <h3 class="blog-card__title">
          <a href="/blog/${escapeHtml(post.slug)}.html" class="blog-card__link">${escapeHtml(post.title)}</a>
        </h3>
        <p class="blog-card__excerpt">${escapeHtml(post.excerpt)}</p>
        <div class="blog-card__footer">
          <div class="blog-card__author">
            ${post.author_avatar_url ? `
              <img class="blog-card__author-avatar" src="${escapeHtml(post.author_avatar_url)}" alt="" loading="lazy">
            ` : `
              <div class="blog-card__author-avatar avatar avatar--sm">${escapeHtml(post.author_name?.charAt(0) || 'A')}</div>
            `}
            <span class="blog-card__author-name">${escapeHtml(post.author_name)}</span>
          </div>
          ${post.published_at ? `<time class="blog-card__read-time" datetime="${post.published_at}">${formatRelativeTime(post.published_at)}</time>` : ''}
        </div>
      </div>
    </article>
  `;
}

function checkAuth() {
  return new Promise((resolve) => {
    // Check if we have user in state (set by app.js)
    const event = new CustomEvent('auth:check', { detail: { resolve } });
    document.dispatchEvent(event);
    
    // Fallback timeout
    setTimeout(() => resolve(null), 100);
  });
}

// Listen for auth check from other modules
document.addEventListener('auth:check', (e) => {
  // This will be handled by app.js which has the state
  // For now, resolve with null (will redirect to login)
  e.detail.resolve(null);
});

// Actually, let's just use a global check
window.checkAuth = checkAuth;

function escapeHtml(text) {
  if (!text) return '';
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}

function formatRelativeTime(dateString) {
  const now = new Date();
  const then = new Date(dateString);
  const diffMs = now - then;
  const diffSec = Math.floor(diffMs / 1000);
  const diffMin = Math.floor(diffSec / 60);
  const diffHour = Math.floor(diffMin / 60);
  const diffDay = Math.floor(diffHour / 24);

  if (diffSec < 60) return 'только что';
  if (diffMin < 60) return `${diffMin} мин. назад`;
  if (diffHour < 24) return `${diffHour} ч. назад`;
  if (diffDay < 7) return `${diffDay} дн. назад`;
  
  return new Intl.DateTimeFormat('ru-RU', {
    day: 'numeric',
    month: 'long',
    year: 'numeric'
  }).format(then);
}

// Toast function (from app.js)
function showToast(message, type = 'info') {
  const event = new CustomEvent('toast:show', { detail: { message, type } });
  document.dispatchEvent(event);
}