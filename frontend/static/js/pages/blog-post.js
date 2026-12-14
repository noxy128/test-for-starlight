// Blog Post Detail Page
import { api, showToast, formatRelativeTime, escapeHtml } from '../app.js';

let currentPost = null;

document.addEventListener('app:ready', async () => {
  // Extract slug from URL
  const path = window.location.pathname;
  const slugMatch = path.match(/\/blog\/([^/]+)\.html$/);
  
  if (!slugMatch) {
    window.location.href = '/blog.html';
    return;
  }
  
  const slug = slugMatch[1];
  await loadPost(slug);
  await loadRelatedPosts();
  
  // Setup share buttons
  setupShareButtons();
});

async function loadPost(slug) {
  const article = document.getElementById('post-article');
  if (!article) return;
  
  // Show skeleton
  article.innerHTML = postSkeleton();
  
  try {
    const post = await api.getPost(slug);
    currentPost = post;
    renderPost(post);
  } catch (error) {
    console.error('Failed to load post:', error);
    article.innerHTML = `
      <div class="container container--narrow" style="text-align: center; padding: var(--space-16) 0;">
        <h1 style="margin-bottom: var(--space-4);">Статья не найдена</h1>
        <p style="color: var(--color-text-secondary); margin-bottom: var(--space-6);">
          Возможно, статья была удалена или её не существует.
        </p>
        <a href="/blog.html" class="btn btn--primary">Вернуться в блог</a>
      </div>
    `;
  }
}

function renderPost(post) {
  const readTime = Math.max(1, Math.round((post.content?.length || 1000) / 200 / 5));
  
  // Update document title
  document.title = `${escapeHtml(post.title)} — AI Tokens Platform`;
  
  // Update breadcrumb
  document.getElementById('breadcrumb-title').textContent = post.title;
  
  // Update main elements
  document.getElementById('post-title-main').textContent = post.title;
  document.getElementById('post-category').textContent = post.category || 'Общее';
  document.getElementById('post-read-time').textContent = `${readTime} мин. чтения`;
  document.getElementById('post-author-name').textContent = post.author_name;
  document.getElementById('post-date').textContent = formatRelativeTime(post.published_at);
  document.getElementById('post-date').dateTime = post.published_at;
  
  // Author avatar
  const avatarEl = document.getElementById('post-author-avatar');
  if (post.author_avatar_url) {
    avatarEl.innerHTML = `<img src="${escapeHtml(post.author_avatar_url)}" alt="" style="width: 100%; height: 100%; border-radius: 50%; object-fit: cover;">`;
  } else {
    avatarEl.textContent = post.author_name?.charAt(0) || 'A';
  }
  
  // Cover image
  const coverEl = document.getElementById('post-cover');
  const coverImgEl = document.getElementById('post-cover-img');
  if (post.cover_image_url) {
    coverImgEl.src = post.cover_image_url;
    coverImgEl.alt = post.title;
    coverEl.hidden = false;
  }
  
  // Content
  document.getElementById('post-content').innerHTML = renderContent(post.content);
  
  // Tags
  renderTags(post.tags || []);
  
  // Add syntax highlighting for code blocks
  if (window.hljs) {
    document.querySelectorAll('pre code').forEach(block => {
      hljs.highlightElement(block);
    });
  }
}

function renderContent(html) {
  if (!html) return '<p>Контент недоступен</p>';
  
  // The content should already be HTML from the API
  // We just need to ensure it's safe and properly formatted
  return html;
}

function renderTags(tags) {
  const container = document.getElementById('post-tags');
  if (!container) return;
  
  if (tags.length === 0) {
    container.innerHTML = '<span style="font-size: var(--font-size-sm); color: var(--color-text-tertiary);">Теги не указаны</span>';
    return;
  }
  
  container.innerHTML = tags.map(tag => 
    `<a href="/blog.html?tag=${encodeURIComponent(tag)}" class="badge badge--neutral" style="font-size: var(--font-size-sm);">${escapeHtml(tag)}</a>`
  ).join('');
}

async function loadRelatedPosts() {
  if (!currentPost) return;
  
  try {
    const response = await api.getPosts({
      category: currentPost.category,
      page: 1,
      page_size: 3,
      exclude: currentPost.id
    });
    
    const posts = response.items || [];
    const container = document.getElementById('related-posts');
    
    if (!container || posts.length === 0) {
      if (container) {
        container.innerHTML = '<p style="text-align: center; color: var(--color-text-secondary); grid-column: 1 / -1;">Похожих статей пока нет</p>';
      }
      return;
    }
    
    container.innerHTML = posts.map(post => renderBlogCard(post)).join('');
  } catch (error) {
    console.error('Failed to load related posts:', error);
  }
}

function renderBlogCard(post) {
  const readTime = Math.max(1, Math.round((post.content?.length || 1000) / 200 / 5));
  
  return `
    <article class="blog-card" role="listitem">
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
    </article>
  `;
}

function setupShareButtons() {
  const url = window.location.href;
  const title = document.title;
  
  document.getElementById('share-twitter')?.addEventListener('click', () => {
    window.open(`https://twitter.com/intent/tweet?text=${encodeURIComponent(title)}&url=${encodeURIComponent(url)}`, '_blank', 'width=550,height=420');
  });
  
  document.getElementById('share-telegram')?.addEventListener('click', () => {
    window.open(`https://t.me/share/url?url=${encodeURIComponent(url)}&text=${encodeURIComponent(title)}`, '_blank', 'width=640,height=480');
  });
  
  document.getElementById('share-linkedin')?.addEventListener('click', () => {
    window.open(`https://www.linkedin.com/sharing/share-offsite/?url=${encodeURIComponent(url)}`, '_blank', 'width=600,height=400');
  });
  
  document.getElementById('share-copy')?.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(url);
      showToast('Ссылка скопирована в буфер обмена', 'success');
    } catch (error) {
      showToast('Не удалось скопировать ссылку', 'error');
    }
  });
}

function postSkeleton() {
  return `
    <div class="container container--narrow">
      <header style="margin-bottom: var(--space-10);">
        <div style="display: flex; flex-wrap: wrap; align-items: center; gap: var(--space-3); margin-bottom: var(--space-4);">
          <div class="skeleton skeleton-text" style="width: 80px; height: 12px;"></div>
          <div class="skeleton skeleton-text" style="width: 60px; height: 12px;"></div>
        </div>
        <div class="skeleton skeleton-text" style="width: 70%; height: 40px; margin-bottom: var(--space-4);"></div>
        <div class="skeleton skeleton-text" style="width: 40%; height: 16px;"></div>
      </header>
      <div class="skeleton skeleton-image" style="margin-bottom: var(--space-10); border-radius: var(--radius-xl);"></div>
      <div>
        ${Array(8).fill(0).map(() => '<div class="skeleton skeleton-text" style="width: 100%; height: 24px; margin-bottom: var(--space-3);"></div>').join('')}
      </div>
    </div>
  `;
}