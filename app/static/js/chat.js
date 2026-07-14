// static/js/chat.js - REWRITTEN: Flask session auth + polling

function initChat() {
    showLoading();
    fetch('/api/user-data')
        .then(r => r.json())
        .then(data => {
            if (data.status === 'success' && data.data) {
                currentUserId = data.data.user_id || CURRENT_USER_ID;
                loadMessages();
                setupEventListeners();
            } else {
                if (CURRENT_USER_ID) {
                    currentUserId = CURRENT_USER_ID;
                    loadMessages();
                    setupEventListeners();
                } else {
                    showNotification('Please login again', 'error');
                    setTimeout(() => window.location.href = '/login', 2000);
                }
            }
        })
        .catch(() => {
            currentUserId = CURRENT_USER_ID;
            loadMessages();
            setupEventListeners();
        })
        .finally(() => hideLoading());
}

function showLoading() {
    const el = document.getElementById('loadingOverlay');
    if (el) el.style.display = 'flex';
}

function hideLoading() {
    const el = document.getElementById('loadingOverlay');
    if (el) el.style.display = 'none';
}

function showNotification(message, type) {
    document.querySelectorAll('.notification').forEach(n => n.remove());
    const n = document.createElement('div');
    n.className = 'notification notification-' + (type || 'info');
    const icon = type === 'error' ? 'exclamation-circle' : type === 'success' ? 'check-circle' : 'info-circle';
    n.innerHTML = '<div class="notification-content"><i class="fas fa-' + icon + '"></i><span>' + message + '</span></div>';
    n.style.cssText = 'position:fixed;top:100px;right:20px;padding:15px 20px;border-radius:10px;box-shadow:0 5px 20px rgba(0,0,0,.1);z-index:10000;display:flex;align-items:center;gap:12px;font-weight:500;' +
        (type === 'error' ? 'background:#f8d7da;color:#721c24;border:1px solid #f5c6cb;' :
         type === 'success' ? 'background:#d4edda;color:#155724;border:1px solid #c3e6cb;' :
         'background:#d1ecf1;color:#0c5460;border:1px solid #bee5eb;');
    document.body.appendChild(n);
    setTimeout(() => { n.style.opacity = '0'; setTimeout(() => n.remove(), 300); }, 3000);
}

let pollTimer = null;
const renderedIds = new Set();

async function loadMessages() {
    try {
        const r = await fetch('/api/messages/' + targetUserId);
        const data = await r.json();
        if (data.status === 'success') {
            const loadingEl = document.getElementById('loadingMessages');
            if (loadingEl) loadingEl.style.display = 'none';
            renderedIds.clear();
            renderMessages(data.messages);
            updateChatHeader(data.user_info);
        } else {
            const loadingEl = document.getElementById('loadingMessages');
            if (loadingEl) loadingEl.innerHTML = '<i class="fas fa-exclamation-circle"></i><p>Error loading messages</p>';
        }
    } catch (e) {
        const loadingEl = document.getElementById('loadingMessages');
        if (loadingEl) loadingEl.innerHTML = '<i class="fas fa-exclamation-circle"></i><p>Error loading messages</p>';
    } finally {
        hideLoading();
        startPolling();
    }
}

function startPolling() {
    if (pollTimer) clearInterval(pollTimer);
    pollTimer = setInterval(async () => {
        try {
            const r = await fetch('/api/messages/' + targetUserId);
            const data = await r.json();
            if (data.status === 'success' && data.messages) {
                let hasNew = false;
                data.messages.forEach(m => {
                    const mid = m.id || (m.senderId + '_' + m.timestamp);
                    if (!renderedIds.has(mid)) {
                        renderedIds.add(mid);
                        renderMessage(m);
                        hasNew = true;
                        if (m.senderId === targetUserId && m.receiverId === currentUserId && m.id) {
                            markMessageAsRead(m.id);
                        }
                    }
                });
                if (hasNew) scrollToBottom();
            }
        } catch (e) {}
    }, 3000);
}

function updateChatHeader(userInfo) {
    if (!userInfo || !userInfo.name) return;
    const nameEl = document.getElementById('chatUserName');
    const avatarEl = document.getElementById('chatUserAvatar');
    if (nameEl) nameEl.textContent = userInfo.name;
    if (avatarEl) {
        avatarEl.src = userInfo.photo_url || '/static/default-profile.png';
        avatarEl.onerror = function() { this.src = '/static/default-profile.png'; };
    }
}

function renderMessage(message) {
    if (!message || !message.content) return;
    const container = document.getElementById('messagesContainer');
    if (!container) return;
    const isSent = message.senderId === currentUserId;
    const wrap = document.createElement('div');
    wrap.className = 'message-wrapper ' + (isSent ? 'sent' : 'received');
    let date;
    if (message.datetime && typeof message.datetime === 'string') date = new Date(message.datetime);
    else if (message.timestamp) {
        if (typeof message.timestamp === 'string') date = new Date(message.timestamp);
        else if (message.timestamp.seconds) date = new Date(message.timestamp.seconds * 1000);
        else if (message.timestamp.toDate) date = message.timestamp.toDate();
        else date = new Date();
    } else date = new Date();
    if (isNaN(date.getTime())) date = new Date();
    const time = date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    const status = isSent ? (message.read ? '&check;&check;' : '&check;') : '';
    wrap.innerHTML = '<div class="message ' + (isSent ? 'sent' : 'received') + '"><div class="message-content">' + escapeHtml(message.content) + '</div><div class="message-info"><span class="message-time">' + time + '</span>' + (status ? '<span class="message-status">' + status + '</span>' : '') + '</div></div>';
    container.appendChild(wrap);
}

function renderMessages(messages) {
    const container = document.getElementById('messagesContainer');
    const noMessages = document.getElementById('noMessages');
    if (!container) return;
    container.innerHTML = '';
    if (!messages || !messages.length) {
        if (noMessages) { noMessages.style.display = 'block'; container.appendChild(noMessages); }
        return;
    }
    if (noMessages) noMessages.style.display = 'none';
    let currentDate = null;
    messages.forEach(m => {
        let d;
        if (m.datetime) d = new Date(m.datetime);
        else if (m.timestamp) {
            if (typeof m.timestamp === 'string') d = new Date(m.timestamp);
            else if (m.timestamp.seconds) d = new Date(m.timestamp.seconds * 1000);
            else d = new Date();
        } else d = new Date();
        if (currentDate !== d.toDateString()) {
            currentDate = d.toDateString();
            addDateDivider(d);
        }
        const mid = m.id || (m.senderId + '_' + m.timestamp);
        renderedIds.add(mid);
        renderMessage(m);
    });
    scrollToBottom();
}

function addDateDivider(date) {
    const container = document.getElementById('messagesContainer');
    if (!container || !date) return;
    const today = new Date();
    const yesterday = new Date(today); yesterday.setDate(yesterday.getDate() - 1);
    const msgDate = date.toDateString();
    let text;
    if (msgDate === today.toDateString()) text = 'Today';
    else if (msgDate === yesterday.toDateString()) text = 'Yesterday';
    else text = date.toLocaleDateString([], { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' });
    const lastDiv = container.querySelector('.message-date-divider:last-child');
    if (lastDiv && lastDiv.dataset.date === msgDate) return;
    const div = document.createElement('div');
    div.className = 'message-date-divider';
    div.dataset.date = msgDate;
    div.innerHTML = '<span>' + text + '</span>';
    container.appendChild(div);
}

async function sendMessage() {
    const input = document.getElementById('messageInput');
    const btn = document.getElementById('sendMessageBtn');
    if (!input || !btn) return;
    const content = input.value.trim();
    if (!content || !targetUserId) return;
    btn.disabled = true;
    try {
        const r = await fetch('/api/send-message', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ receiverId: targetUserId, content: content })
        });
        const data = await r.json();
        if (data.status === 'success') {
            input.value = '';
            input.style.height = 'auto';
            const tempMsg = {
                id: data.messageId || ('temp_' + Date.now()),
                senderId: currentUserId,
                receiverId: targetUserId,
                content: content,
                datetime: new Date().toISOString(),
                read: false
            };
            renderedIds.add(tempMsg.id);
            renderMessage(tempMsg);
            scrollToBottom();
            const noMessages = document.getElementById('noMessages');
            if (noMessages && noMessages.style.display !== 'none') noMessages.style.display = 'none';
        } else {
            showNotification(data.message || 'Error sending message', 'error');
        }
    } catch (e) {
        showNotification('Error sending message. Please try again.', 'error');
    } finally {
        btn.disabled = false;
    }
}

async function markMessageAsRead(messageId) {
    try { await fetch('/api/mark-read/' + messageId, { method: 'POST' }); } catch (e) {}
}

async function deleteMessage(messageId, element) {
    if (!confirm('Are you sure you want to delete this message?')) return;
    try {
        const r = await fetch('/api/delete-message/' + messageId, { method: 'DELETE' });
        const data = await r.json();
        if (data.status === 'success') {
            element.style.animation = 'slideOutRight 0.3s ease';
            setTimeout(() => { if (element.parentNode) element.parentNode.removeChild(element); }, 300);
            showNotification('Message deleted', 'success');
        } else {
            showNotification(data.message || 'Error deleting message', 'error');
        }
    } catch (e) {
        showNotification('Error deleting message', 'error');
    }
}

async function clearChat() {
    if (!targetUserId) return;
    if (!confirm('Are you sure you want to clear this chat? This cannot be undone.')) return;
    try {
        const r = await fetch('/api/clear-chat/' + targetUserId, { method: 'POST' });
        const data = await r.json();
        if (data.status === 'success') {
            const container = document.getElementById('messagesContainer');
            if (container) container.innerHTML = '';
            const noMessages = document.getElementById('noMessages');
            if (noMessages) {
                noMessages.style.display = 'block';
                noMessages.textContent = 'Chat cleared';
                if (container) container.appendChild(noMessages);
            }
            renderedIds.clear();
            showNotification('Chat cleared successfully', 'success');
        } else {
            showNotification(data.message || 'Error clearing chat', 'error');
        }
    } catch (e) {
        showNotification('Error clearing chat', 'error');
    }
}

function setupEventListeners() {
    const input = document.getElementById('messageInput');
    const btn = document.getElementById('sendMessageBtn');
    const clearBtn = document.getElementById('clearChatBtn');
    if (input) {
        input.addEventListener('input', function() {
            this.style.height = 'auto';
            this.style.height = Math.min(this.scrollHeight, 150) + 'px';
            if (btn) btn.disabled = !this.value.trim();
        });
        input.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); if (input.value.trim()) sendMessage(); }
        });
    }
    if (btn) btn.addEventListener('click', sendMessage);
    if (clearBtn) clearBtn.addEventListener('click', clearChat);
    const attachBtn = document.getElementById('attachBtn');
    if (attachBtn) attachBtn.addEventListener('click', () => showNotification('Attachment feature coming soon!', 'info'));
    const mobileMenuBtn = document.getElementById('mobileMenuBtn');
    const mobileMenu = document.getElementById('mobileMenu');
    if (mobileMenuBtn && mobileMenu) mobileMenuBtn.addEventListener('click', () => mobileMenu.classList.toggle('active'));
    document.addEventListener('click', (e) => {
        if (mobileMenu && mobileMenuBtn && !mobileMenu.contains(e.target) && !mobileMenuBtn.contains(e.target)) mobileMenu.classList.remove('active');
    });
}

function scrollToBottom() {
    const container = document.getElementById('messagesContainer');
    if (container) setTimeout(() => { container.scrollTop = container.scrollHeight; }, 100);
}

function escapeHtml(text) {
    if (!text) return '';
    const d = document.createElement('div');
    d.textContent = text;
    return d.innerHTML;
}

document.addEventListener('DOMContentLoaded', initChat);
