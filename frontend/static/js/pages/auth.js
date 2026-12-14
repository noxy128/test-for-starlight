// Auth Page Logic (Login & Register)
import { api, showToast, showLoading, hideLoading, serializeForm, setFormErrors, clearFormErrors } from '../app.js';

document.addEventListener('app:ready', () => {
  const isLogin = window.location.pathname.includes('login');
  const isRegister = window.location.pathname.includes('register');
  
  if (isLogin) {
    initLoginForm();
  } else if (isRegister) {
    initRegisterForm();
  }
  
  // Common: password toggle
  initPasswordToggle();
  
  // Common: OAuth buttons
  initOAuthButtons();
});

function initLoginForm() {
  const form = document.getElementById('login-form');
  if (!form) return;

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    clearFormErrors(form);
    
    const submitBtn = form.querySelector('button[type="submit"]');
    showLoading(submitBtn);
    
    try {
      const data = serializeForm(form);
      await api.login(data.email, data.password, data.remember_me === 'on');
      
      showToast('Вы успешно вошли!', 'success');
      
      // Redirect to dashboard or return URL
      const params = new URLSearchParams(window.location.search);
      const redirect = params.get('redirect') || '/dashboard.html';
      window.location.href = redirect;
    } catch (error) {
      if (error.message.includes('Validation error') || error.message.includes('422')) {
        // Handle validation errors
        const errorData = error.errors || {};
        setFormErrors(form, errorData);
      } else {
        showToast(error.message || 'Неверный email или пароль', 'error');
      }
    } finally {
      hideLoading(submitBtn);
    }
  });
}

function initRegisterForm() {
  const form = document.getElementById('register-form');
  if (!form) return;

  // Password strength indicator
  const passwordInput = form.querySelector('#password');
  const passwordHint = document.getElementById('password-hint');
  
  if (passwordInput && passwordHint) {
    passwordInput.addEventListener('input', () => {
      const strength = checkPasswordStrength(passwordInput.value);
      passwordHint.textContent = strength.message;
      passwordHint.style.color = strength.color;
    });
  }

  // Password confirmation validation
  const confirmInput = form.querySelector('#password_confirm');
  if (confirmInput && passwordInput) {
    confirmInput.addEventListener('input', () => {
      if (confirmInput.value && confirmInput.value !== passwordInput.value) {
        confirmInput.setCustomValidity('Пароли не совпадают');
      } else {
        confirmInput.setCustomValidity('');
      }
    });
  }

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    clearFormErrors(form);
    
    // Validate passwords match
    if (passwordInput.value !== confirmInput.value) {
      setFormErrors(form, { password_confirm: 'Пароли не совпадают' });
      return;
    }
    
    const submitBtn = form.querySelector('button[type="submit"]');
    showLoading(submitBtn);
    
    try {
      const data = serializeForm(form);
      // Map terms to terms_accepted (required by backend)
      data.terms_accepted = data.terms === 'on' || data.terms === true;
      // Keep password_confirm (required by backend)
      // Remove only marketing_consent
      delete data.terms;
      delete data.marketing_consent;
      
      await api.register(data);
      
      showToast('Аккаунт создан! 1000 токенов начислено на баланс.', 'success');
      
      // Redirect to dashboard
      window.location.href = '/dashboard.html';
    } catch (error) {
      if (error.message.includes('Validation error') || error.message.includes('422')) {
        const errorData = error.errors || {};
        setFormErrors(form, errorData);
      } else if (error.message.includes('409') || error.message.includes('already registered')) {
        setFormErrors(form, { email: 'Этот email уже зарегистрирован' });
      } else {
        showToast(error.message || 'Ошибка при регистрации', 'error');
      }
    } finally {
      hideLoading(submitBtn);
    }
  });
}

function checkPasswordStrength(password) {
  let score = 0;
  const checks = {
    length: password.length >= 8,
    lowercase: /[a-z]/.test(password),
    uppercase: /[A-Z]/.test(password),
    number: /\d/.test(password),
    special: /[^a-zA-Z0-9]/.test(password)
  };
  
  score = Object.values(checks).filter(Boolean).length;
  
  if (score <= 2) {
    return { 
      message: 'Слабый пароль. Добавьте заглавные буквы, цифры и спецсимволы', 
      color: 'var(--color-text-error)' 
    };
  } else if (score === 3) {
    return { 
      message: 'Средний пароль. Можно добавить спецсимволы для надежности', 
      color: 'var(--color-text-warning)' 
    };
  } else if (score === 4) {
    return { 
      message: 'Хороший пароль', 
      color: 'var(--color-text-success)' 
    };
  } else {
    return { 
      message: 'Отличный пароль!', 
      color: 'var(--color-text-success)' 
    };
  }
}

function initPasswordToggle() {
  document.querySelectorAll('#toggle-password').forEach(btn => {
    btn.addEventListener('click', () => {
      const input = btn.closest('.input-group').querySelector('input[type="password"], input[type="text"]');
      const eyeOpen = btn.querySelector('#password-eye-open');
      const eyeClosed = btn.querySelector('#password-eye-closed');
      
      if (input.type === 'password') {
        input.type = 'text';
        eyeOpen.style.display = 'none';
        eyeClosed.style.display = 'block';
        btn.setAttribute('aria-label', 'Скрыть пароль');
      } else {
        input.type = 'password';
        eyeOpen.style.display = 'block';
        eyeClosed.style.display = 'none';
        btn.setAttribute('aria-label', 'Показать пароль');
      }
    });
  });
}

function initOAuthButtons() {
  document.querySelectorAll('#btn-google, #btn-github').forEach(btn => {
    btn.addEventListener('click', () => {
      const provider = btn.id === 'btn-google' ? 'google' : 'github';
      // In production, redirect to OAuth endpoint
      showToast(`${provider.charAt(0).toUpperCase() + provider.slice(1)} OAuth будет доступен в продакшене`, 'info');
    });
  });
}

// Handle auth:check event from other pages
document.addEventListener('auth:check', (e) => {
  // Check if we have a valid session by trying to get user
  api.getMe()
    .then(user => {
      e.detail.resolve(user);
    })
    .catch(() => {
      e.detail.resolve(null);
    });
});