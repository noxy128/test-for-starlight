// Docs Page Logic
import { escapeHtml } from '../app.js';

document.addEventListener('app:ready', () => {
  // Initialize scroll spy for sidebar
  initScrollSpy();
  
  // Smooth scroll for anchor links
  initSmoothScroll();
  
  // Copy code blocks
  initCodeCopy();
});

function initScrollSpy() {
  const navLinks = document.querySelectorAll('.docs-nav__link');
  const sections = document.querySelectorAll('.docs-section[id]');
  
  if (!navLinks.length || !sections.length) return;
  
  const observer = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        const id = entry.target.id;
        navLinks.forEach(link => {
          link.classList.toggle('docs-nav__link--active', link.getAttribute('href') === `#${id}`);
        });
      }
    });
  }, {
    rootMargin: '-100px 0px -66%',
    threshold: 0
  });
  
  sections.forEach(section => observer.observe(section));
}

function initSmoothScroll() {
  document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener('click', function(e) {
      const targetId = this.getAttribute('href');
      if (targetId === '#') return;
      
      const target = document.querySelector(targetId);
      if (target) {
        e.preventDefault();
        const headerOffset = 80;
        const elementPosition = target.getBoundingClientRect().top;
        const offsetPosition = elementPosition + window.pageYOffset - headerOffset;
        
        window.scrollTo({
          top: offsetPosition,
          behavior: 'smooth'
        });
        
        // Update URL without scroll
        history.pushState(null, '', targetId);
      }
    });
  });
}

function initCodeCopy() {
  document.querySelectorAll('.code-block').forEach(block => {
    const pre = block.querySelector('pre');
    if (!pre) return;
    
    const button = document.createElement('button');
    button.className = 'code-copy-btn';
    button.innerHTML = `
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
        <rect x="9" y="9" width="13" height="13" rx="2" ry="2"/>
        <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>
      </svg>
      <span>Копировать</span>
    `;
    button.setAttribute('aria-label', 'Копировать код');
    
    button.addEventListener('click', async () => {
      const code = block.querySelector('code');
      if (!code) return;
      
      try {
        await navigator.clipboard.writeText(code.textContent);
        button.innerHTML = `
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
            <polyline points="20 6 9 17 4 12"/>
          </svg>
          <span>Скопировано!</span>
        `;
        button.classList.add('copied');
        
        setTimeout(() => {
          button.innerHTML = `
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
              <rect x="9" y="9" width="13" height="13" rx="2" ry="2"/>
              <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>
            </svg>
            <span>Копировать</span>
          `;
          button.classList.remove('copied');
        }, 2000);
      } catch (error) {
        button.innerHTML = `
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
            <circle cx="12" cy="12" r="10"/>
            <line x1="15" y1="9" x2="9" y2="15"/>
            <line x1="9" y1="9" x2="15" y2="15"/>
          </svg>
          <span>Ошибка</span>
        `;
        button.classList.add('error');
        
        setTimeout(() => {
          button.innerHTML = `
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
              <rect x="9" y="9" width="13" height="13" rx="2" ry="2"/>
              <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>
            </svg>
            <span>Копировать</span>
          `;
          button.classList.remove('error');
        }, 2000);
      }
    });
    
    block.style.position = 'relative';
    block.appendChild(button);
  });
}

// Add styles for copy button
const style = document.createElement('style');
style.textContent = `
  .code-block {
    position: relative;
  }
  
  .code-copy-btn {
    position: absolute;
    top: var(--space-3);
    right: var(--space-3);
    display: inline-flex;
    align-items: center;
    gap: var(--space-2);
    padding: var(--space-1) var(--space-3);
    font-size: var(--font-size-xs);
    font-weight: var(--font-weight-medium);
    color: var(--color-text-secondary);
    background-color: var(--color-bg-tertiary);
    border: 1px solid var(--color-border-light);
    border-radius: var(--radius-md);
    cursor: pointer;
    opacity: 0;
    transition: all var(--transition-fast);
    z-index: 1;
  }
  
  .code-block:hover .code-copy-btn {
    opacity: 1;
  }
  
  .code-copy-btn:hover {
    background-color: var(--color-bg-brand-light);
    color: var(--color-brand-700);
    border-color: var(--color-brand-300);
  }
  
  .code-copy-btn.copied {
    background-color: var(--color-bg-success-light);
    color: var(--color-success-700);
    border-color: var(--color-success-300);
  }
  
  .code-copy-btn.error {
    background-color: var(--color-bg-danger-light);
    color: var(--color-danger-700);
    border-color: var(--color-danger-300);
  }
  
  @media (prefers-color-scheme: dark) {
    .code-copy-btn {
      background-color: var(--color-neutral-800);
      border-color: var(--color-neutral-700);
    }
    
    .code-copy-btn:hover {
      background-color: var(--color-brand-950);
      color: var(--color-brand-300);
      border-color: var(--color-brand-700);
    }
    
    .code-copy-btn.copied {
      background-color: rgba(34, 197, 94, 0.15);
      color: var(--color-success-400);
      border-color: var(--color-success-700);
    }
    
    .code-copy-btn.error {
      background-color: rgba(239, 68, 68, 0.15);
      color: var(--color-danger-400);
      border-color: var(--color-danger-700);
    }
  }
  
  .docs-nav__link--active {
    color: var(--color-brand-700);
    font-weight: var(--font-weight-semibold);
  }
  
  @media (prefers-color-scheme: dark) {
    .docs-nav__link--active {
      color: var(--color-brand-300);
    }
  }
`;
document.head.appendChild(style);