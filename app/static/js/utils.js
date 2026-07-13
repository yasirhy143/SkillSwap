// utils.js - Common utility functions for UI interactions

// ============================================================
// TOAST NOTIFICATIONS
// ============================================================

class Toast {
  static show(message, type = 'success', duration = 3000) {
    const container = document.getElementById('toastContainer');
    if (!container) return;

    const toast = document.createElement('div');
    toast.className = `toast ${type} animate-slideInRight`;
    
    const icon = this.getIcon(type);
    toast.innerHTML = `
      <i class="fas fa-${icon}"></i>
      <span>${message}</span>
      <button class="btn-close" onclick="this.parentElement.remove()" style="background: none; border: none; cursor: pointer; opacity: 0.7;">
        <i class="fas fa-times"></i>
      </button>
    `;
    
    container.appendChild(toast);
    
    if (duration > 0) {
      setTimeout(() => {
        toast.style.animation = 'fadeOut 0.3s ease-out';
        setTimeout(() => toast.remove(), 300);
      }, duration);
    }
  }

  static success(message, duration = 3000) {
    this.show(message, 'success', duration);
  }

  static error(message, duration = 5000) {
    this.show(message, 'error', duration);
  }

  static warning(message, duration = 4000) {
    this.show(message, 'warning', duration);
  }

  static info(message, duration = 3000) {
    this.show(message, 'info', duration);
  }

  static getIcon(type) {
    const icons = {
      success: 'check-circle',
      error: 'exclamation-circle',
      warning: 'exclamation-triangle',
      info: 'info-circle'
    };
    return icons[type] || 'circle';
  }
}

// ============================================================
// MODAL DIALOGS
// ============================================================

class Modal {
  static show(content, options = {}) {
    const container = document.getElementById('modalContainer');
    if (!container) return;

    const defaults = {
      title: '',
      closable: true,
      showFooter: true,
      primaryBtn: 'Confirm',
      secondaryBtn: 'Cancel',
      onPrimary: () => {},
      onSecondary: () => {},
    };

    const config = { ...defaults, ...options };

    const modal = document.createElement('div');
    modal.className = 'modal';

    let html = '';
    
    if (config.title) {
      html += `
        <div class="modal-header">
          <h3>${config.title}</h3>
          ${config.closable ? '<button class="btn-close" onclick="this.closest(\'.modal-overlay\').classList.remove(\'active\')"><i class="fas fa-times"></i></button>' : ''}
        </div>
      `;
    }

    html += `<div class="modal-body">${content}</div>`;

    if (config.showFooter) {
      html += `
        <div class="modal-footer">
          <button class="btn btn-secondary" onclick="this.closest(\'.modal-overlay\').classList.remove(\'active\')">
            ${config.secondaryBtn}
          </button>
          <button class="btn btn-primary" id="modalPrimaryBtn">
            ${config.primaryBtn}
          </button>
        </div>
      `;
    }

    modal.innerHTML = html;

    container.innerHTML = '';
    container.appendChild(modal);
    container.classList.add('active');

    if (config.showFooter) {
      document.getElementById('modalPrimaryBtn').addEventListener('click', () => {
        config.onPrimary();
        container.classList.remove('active');
      });
    }

    container.addEventListener('click', (e) => {
      if (e.target === container && config.closable) {
        container.classList.remove('active');
      }
    });
  }

  static confirm(message, onConfirm, onCancel = () => {}) {
    this.show(message, {
      title: 'Confirm',
      primaryBtn: 'Yes',
      secondaryBtn: 'No',
      onPrimary: onConfirm,
      onSecondary: onCancel,
    });
  }

  static alert(message, title = 'Alert') {
    this.show(message, {
      title: title,
      showFooter: false,
    });
  }

  static close() {
    const container = document.getElementById('modalContainer');
    if (container) {
      container.classList.remove('active');
    }
  }
}

// ============================================================
// LOADING STATES
// ============================================================

class Loading {
  static show(message = 'Loading...') {
    const content = `
      <div class="page-loading">
        <div style="text-align: center;">
          <div class="spinner"></div>
          <p style="margin-top: var(--space-lg); color: var(--color-text-secondary-light);">${message}</p>
        </div>
      </div>
    `;
    Modal.show(content, {
      closable: false,
      showFooter: false,
    });
  }

  static hide() {
    Modal.close();
  }
}

// ============================================================
// FORM VALIDATION
// ============================================================

class FormValidator {
  static validateEmail(email) {
    const pattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return pattern.test(email);
  }

  static validatePassword(password) {
    // At least 8 chars, 1 uppercase, 1 lowercase, 1 number
    return {
      isValid: password.length >= 8 && 
               /[A-Z]/.test(password) && 
               /[a-z]/.test(password) && 
               /\d/.test(password),
      requirements: {
        length: password.length >= 8,
        uppercase: /[A-Z]/.test(password),
        lowercase: /[a-z]/.test(password),
        number: /\d/.test(password),
      }
    };
  }

  static validateUsername(username) {
    return {
      isValid: username.length >= 3 && /^[a-zA-Z0-9_]+$/.test(username),
      minLength: username.length >= 3,
      validChars: /^[a-zA-Z0-9_]+$/.test(username),
    };
  }

  static validateUrl(url) {
    try {
      new URL(url);
      return true;
    } catch {
      return false;
    }
  }

  static sanitizeInput(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  }
}

// ============================================================
// API HELPERS
// ============================================================

class API {
  static async request(method, url, data = null, headers = {}) {
    try {
      const options = {
        method,
        headers: {
          'Content-Type': 'application/json',
          ...headers,
        },
      };

      if (data && (method === 'POST' || method === 'PUT' || method === 'PATCH')) {
        options.body = JSON.stringify(data);
      }

      const response = await fetch(url, options);
      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.message || 'Request failed');
      }

      return result;
    } catch (error) {
      console.error('API Error:', error);
      throw error;
    }
  }

  static get(url, headers = {}) {
    return this.request('GET', url, null, headers);
  }

  static post(url, data, headers = {}) {
    return this.request('POST', url, data, headers);
  }

  static put(url, data, headers = {}) {
    return this.request('PUT', url, data, headers);
  }

  static patch(url, data, headers = {}) {
    return this.request('PATCH', url, data, headers);
  }

  static delete(url, headers = {}) {
    return this.request('DELETE', url, null, headers);
  }
}

// ============================================================
// DOM HELPERS
// ============================================================

class DOM {
  static $(selector) {
    return document.querySelector(selector);
  }

  static $$(selector) {
    return document.querySelectorAll(selector);
  }

  static addClass(element, className) {
    element.classList.add(className);
  }

  static removeClass(element, className) {
    element.classList.remove(className);
  }

  static toggleClass(element, className) {
    element.classList.toggle(className);
  }

  static hasClass(element, className) {
    return element.classList.contains(className);
  }

  static setText(element, text) {
    element.textContent = text;
  }

  static getText(element) {
    return element.textContent;
  }

  static setHTML(element, html) {
    element.innerHTML = html;
  }

  static getHTML(element) {
    return element.innerHTML;
  }

  static show(element) {
    element.style.display = '';
  }

  static hide(element) {
    element.style.display = 'none';
  }

  static isVisible(element) {
    return element.style.display !== 'none' && window.getComputedStyle(element).display !== 'none';
  }

  static on(element, event, handler) {
    if (Array.isArray(element)) {
      element.forEach(el => el.addEventListener(event, handler));
    } else {
      element.addEventListener(event, handler);
    }
  }

  static off(element, event, handler) {
    if (Array.isArray(element)) {
      element.forEach(el => el.removeEventListener(event, handler));
    } else {
      element.removeEventListener(event, handler);
    }
  }

  static trigger(element, event) {
    element.dispatchEvent(new Event(event));
  }
}

// ============================================================
// STORAGE HELPERS
// ============================================================

class Storage {
  static setItem(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch (e) {
      console.error('Storage Error:', e);
    }
  }

  static getItem(key, defaultValue = null) {
    try {
      const value = localStorage.getItem(key);
      return value ? JSON.parse(value) : defaultValue;
    } catch (e) {
      console.error('Storage Error:', e);
      return defaultValue;
    }
  }

  static removeItem(key) {
    try {
      localStorage.removeItem(key);
    } catch (e) {
      console.error('Storage Error:', e);
    }
  }

  static clear() {
    try {
      localStorage.clear();
    } catch (e) {
      console.error('Storage Error:', e);
    }
  }
}

// ============================================================
// DEBOUNCE & THROTTLE
// ============================================================

function debounce(func, delay) {
  let timeoutId;
  return function (...args) {
    clearTimeout(timeoutId);
    timeoutId = setTimeout(() => func.apply(this, args), delay);
  };
}

function throttle(func, delay) {
  let lastCall = 0;
  return function (...args) {
    const now = Date.now();
    if (now - lastCall >= delay) {
      lastCall = now;
      func.apply(this, args);
    }
  };
}

// ============================================================
// TIME HELPERS
// ============================================================

class TimeHelper {
  static formatDate(date) {
    return new Date(date).toLocaleDateString();
  }

  static formatTime(date) {
    return new Date(date).toLocaleTimeString();
  }

  static formatDateTime(date) {
    return new Date(date).toLocaleString();
  }

  static timeAgo(date) {
    const seconds = Math.floor((new Date() - new Date(date)) / 1000);
    
    if (seconds < 60) return `${seconds}s ago`;
    if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
    if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
    if (seconds < 604800) return `${Math.floor(seconds / 86400)}d ago`;
    
    return new Date(date).toLocaleDateString();
  }
}

// ============================================================
// FADE OUT ANIMATION
// ============================================================

const style = document.createElement('style');
style.textContent = `
  @keyframes fadeOut {
    from { opacity: 1; }
    to { opacity: 0; }
  }
`;
document.head.appendChild(style);

// ============================================================
// EXPORT FOR MODULE SYSTEMS
// ============================================================

if (typeof module !== 'undefined' && module.exports) {
  module.exports = {
    Toast,
    Modal,
    Loading,
    FormValidator,
    API,
    DOM,
    Storage,
    debounce,
    throttle,
    TimeHelper,
  };
}
