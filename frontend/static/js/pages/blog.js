// Blog Pages Logic
import { api, showToast, formatRelativeTime, escapeHtml } from '../app.js';

let currentPage = 1;
let currentCategory = '';
let currentTag = '';
let isLoading = false;

document.addEventListener('app:ready', async () => {
  // Load initial data
  await Promise.all([
    loadCategories(),
    loadTags(),
    loadFeaturedPost(),
    loadPosts()
  ]);
  
  // Setup category filter
  setupCategoryFilter();
  
  // Setup infinite scroll or pagination
  setupPagination();
});

async function loadCategories() {
  try {
    const categories = await api.getCategories();
    const list = document.getElementById('categories-list');
    if (!list) return;
    
    // Keep "All" link
    const allLink = list.querySelector('[data-category=""]');
    list.innerHTML = '';
    if (allLink) list.appendChild(allLink);
    
    categories.forEach(cat => {
      const li = document.createElement('li');
      li.innerHTML = `<a href="#" class="sidebar-widget__link" data-category="${escapeHtml(cat)}">${escapeHtml(cat)}</a>`;
      list.appendChild(li);
    });
  } catch (error) {
    console.error('Failed to load categories:', error);
  }
}

async function loadTags() {
  try {
    const tags = await api.getTags();
    const container = document.getElementById('tags-list');
    if (!container) return;
    
    // Show top 15 tags
    tags.slice(0, 15).forEach(tag => {
      const btn = document.createElement('button');
      btn.className = 'badge badge--neutral sidebar-widget__tag';
      btn.dataset.tag = tag.tag;
      btn.textContent = `${tag.tag} (${tag.count})`;
      btn.addEventListener('click', () => filterByTag(tag.tag));
      container.appendChild(btn);
    });
  } catch (error) {
    console.error('Failed to load tags:', error);
  }
}

async function loadFeaturedPost() {
  try {
    const post = await api.getFeaturedPost();
    const container = document.getElementById('featured-post');
    if (!container) return;
    
    if (post) {
      container.innerHTML = renderFeaturedPost(post);
      container.hidden = false;
    }
  } catch (error) {
    console.error('Failed to load featured post:', error);
  }
}

async function loadPosts(append = false) {
  if (isLoading) return;
  isLoading = true;
  
  const grid = document.getElementById('posts-grid');
  const emptyState = document.getElementById('empty-state');
  const pagination = document.getElementById('pagination');
  
  if (!grid) return;
  
  if (!append) {
    grid.innerHTML = Array(6).fill(0).map(() => blogCardSkeleton()).join('');
    if (emptyState) emptyState.hidden = true;
    if (pagination) pagination.hidden = true;
  }
  
  try {
    const params = {
      page: currentPage,
      page_size: 9,
    };
    
    if (currentCategory) params.category = currentCategory;
    if (currentTag) params.tag = currentTag;
    
    const response = await api.getPosts(params);
    const posts = response.items || [];
    
    if (!append) {
      grid.innerHTML = '';
    }
    
    if (posts.length === 0 && currentPage === 1) {
      grid.innerHTML = '';
      if (emptyState) emptyState.hidden = false;
      return;
    }
    
    posts.forEach(post => {
      const article = document.createElement('article');
      article.className = 'blog-card';
      article.setAttribute('role', 'listitem');
      article.innerHTML = renderBlogCard(post);
      grid.appendChild(article);
    });
    
    // Update pagination
    if (pagination) {
      renderPagination(response, pagination);
      pagination.hidden = false;
    }
    
  } catch (error) {
    console.error('Failed to load posts:', error);
    if (currentPage === 1) {
      grid.innerHTML = `
        <div class="alert alert--error" style="grid-column: 1 / -1; text-align: center;">
          <p>Не удалось загрузить статьи. <button class="btn btn--ghost" onclick="loadPosts()">Повторить</button></p>
        </div>
      `;
    }
  } finally {
    isLoading = false;
  }
}

function renderPagination(response, container) {
  const { page, total_pages } = response;
  
  if (total_pages <= 1) {
    container.innerHTML = '';
    return;
  }
  
  let html = '';
  
  // Previous
  if (page > 1) {
    html += `<button class="pagination__link" data-page="${page - 1}" aria-label="Предыдущая страница">
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><polyline points="15 18 9 12 15 6"/></svg>
    </button>`;
  }
  
  // Page numbers
  const maxVisible = 5;
  let start = Math.max(1, page - Math.floor(maxVisible / 2));
  let end = Math.min(total_pages, start + maxVisible - 1);
  
  if (end - start + 1 < maxVisible) {
    start = Math.max(1, end - maxVisible + 1);
  }
  
  if (start > 1) {
    html += `<button class="pagination__link" data-page="1">1</button>`;
    if (start > 2) {
      html += `<span class="pagination__ellipsis" aria-hidden="true">…</span>`;
    }
  }
  
  for (let i = start; i <= end; i++) {
    html += `<button class="pagination__link${i === page ? ' pagination__link--current' : ''}" data-page="${i}"${i === page ? ' aria-current="page"' : ''}>${i}</button>`;
  }
  
  if (end < total_pages) {
    if (end < total_pages - 1) {
      html += `<span class="pagination__ellipsis" aria-hidden="true">…</span>`;
    }
    html += `<button class="pagination__link" data-page="${total_pages}">${total_pages}</button>`;
  }
  
  // Next
  if (page < total_pages) {
    html += `<button class="pagination__link" data-page="${page + 1}" aria-label="Следующая страница">
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><polyline points="9 18 15 12 9 6"/></svg>
    </button>`;
  }
  
  container.innerHTML = html;
  
  // Add click handlers
  container.querySelectorAll('.pagination__link[data-page]').forEach(btn => {
    btn.addEventListener('click', () => {
      currentPage = parseInt(btn.dataset.page);
      loadPosts();
      window.scrollTo({ top: 0, behavior: 'smooth' });
    });
  });
}

function setupCategoryFilter() {
  const list = document.getElementById('categories-list');
  if (!list) return;
  
  list.addEventListener('click', (e) => {
    const link = e.target.closest('[data-category]');
    if (!link) return;
    
    e.preventDefault();
    
    // Update active state
    list.querySelectorAll('[data-category]').forEach(l => l.classList.remove('sidebar-widget__link--active'));
    link.classList.add('sidebar-widget__link--active');
    
    // Update filter
    currentCategory = link.dataset.category;
    currentPage = 1;
    loadPosts();
  });
}

function filterByTag(tag) {
  currentTag = tag;
  currentPage = 1;
  loadPosts();
  
  // Update tag buttons
  document.querySelectorAll('.sidebar-widget__tag').forEach(btn => {
    btn.classList.toggle('badge--primary', btn.dataset.tag === tag);
    btn.classList.toggle('badge--neutral', btn.dataset.tag !== tag);
  });
  
  // Clear category
  currentCategory = '';
  document.querySelectorAll('[data-category]').forEach(l => l.classList.remove('sidebar-widget__link--active'));
  document.querySelector('[data-category=""]')?.classList.add('sidebar-widget__link--active');
}

function setupPagination() {
  // Could add infinite scroll here instead of pagination
  // For now, using pagination buttons
}

function renderFeaturedPost(post) {
  const readTime = Math.max(1, Math.round((post.content?.length || 1000) / 200 / 5));
  
  return `
    <div class="blog-card__image-wrapper">
      ${post.cover_image_url ? `
        <img 
          class="blog-card__image" 
          src="${escapeHtml(post.cover_image_url)}" 
          alt=""
          loading="eager"
        >
      ` : `
        <div class="blog-card__image" style="background: linear-gradient(135deg, var(--color-brand-100), var(--color-accent-100)); display: flex; align-items: center; justify-content: center;">
          <svg width="80" height="80" viewBox="0 0 24 24" fill="none" stroke="var(--color-brand-300)" stroke-width="1" aria-hidden="true">
            <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/>
            <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>
          </svg>
        </div>
      `}
      <span class="blog-card__badge">Рекомендуем</span>
    </div>
    <div class="blog-card__content">
      <div class="blog-card__meta">
        ${post.category ? `<span class="blog-card__category">${escapeHtml(post.category)}</span>` : ''}
        <span class="blog-card__read-time">${readTime} мин. чтения</span>
      </div>
      <h2 class="blog-card__title">
        <a href="/blog/${escapeHtml(post.slug)}.html" class="blog-card__link">${escapeHtml(post.title)}</a>
      </h2>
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
  `;
}

function renderBlogCard(post) {
  const readTime = Math.max(1, Math.round((post.content?.length || 1000) / 200 / 5));
  
  return `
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
  `;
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

// Make loadPosts globally accessible for retry button
window.loadPosts = () => loadPosts(false);