// static/js/messages.js - REWRITTEN: Flask session auth + polling fallback

let currentUserId = null;
let currentChatUserId = null;
let conversations = [];
let messagesListener = null;
let lastMessageDate = null;
let pollInterval = null;
let renderedMessageIds = new Set();

const loadingOverlay = document.getElementById('loadingOverlay');
const conversationsList = document.getElementById('conversationsList');
const searchConversations = document.getElementById('searchConversations');
const emptyChatState = document.getElementById('emptyChatState');
const activeChat = document.getElementById('activeChat');
const messagesContainer = document.getElementById('messagesContainer');
const messageInput = document.getElementById('messageInput');
const sendMessageBtn = document.getElementById('sendMessageBtn');
const chatUserName = document.getElementById('chatUserName');
const chatUserAvatar = document.getElementById('chatUserAvatar');

function initMessaging() {
    showLoading();
    fetch('/api/user-data')
        .then(r => r.json())
        .then(data => {
            if (data.status === 'success' && data.data) {
                currentUserId = data.data.user_id || CURRENT_USER_ID;
                loadConversations();
                setupEventListeners();
                const urlParams = new URLSearchParams(window.location.search);
                const chatWith = urlParams.get('chat');
                if (chatWith && chatWith !== currentUserId) {
                    openChatFromUrl(chatWith);
                }
            } else {
                showNotification('Please login again', 'error');
                setTimeout(() => window.location.href = '/login', 2000);
            }
        })
        .catch(() => {
            if (CURRENT_USER_ID) {
                currentUserId = CURRENT_USER_ID;
                loadConversations();
                setupEventListeners();
            } else {
                showNotification('Error loading user data', 'error');
            }
        })
        .finally(() => hideLoading());
}

function showLoading() { if (loadingOverlay) loadingOverlay.classList.add('active'); }
function hideLoading() { if (loadingOverlay) loadingOverlay.classList.remove('active'); }

function showNotification(message, type) {
    document.querySelectorAll('.notification').forEach(n => n.remove());
    const n = document.createElement('div');
    n.className = 'notification ' + (type || 'info');
    n.innerHTML = '<i class="fas fa-' + (type === 'error' ? 'exclamation-circle' : type === 'success' ? 'check-circle' : 'info-circle') + '"></i><span>' + message + '</span>';
    document.body.appendChild(n);
    setTimeout(() => n.remove(), 3000);
}

async function loadConversations() {
    try {
        const r = await fetch('/api/conversations');
        const data = await r.json();
        if (data.status === 'success') {
            conversations = data.conversations;
            renderConversations(conversations);
            if (conversations.length === 0) {
                conversationsList.innerHTML = '<div class="no-conversations"><i class="fas fa-comments"></i><h3>No conversations yet</h3><p>Start a conversation by searching for users</p></div>';
            }
        } else {
            conversationsList.innerHTML = '<div class="no-conversations"><i class="fas fa-exclamation-circle"></i><h3>Error loading conversations</h3><p>' + (data.message || 'Please try again') + '</p></div>';
        }
    } catch (e) {
        conversationsList.innerHTML = '<div class="no-conversations"><i class="fas fa-exclamation-circle"></i><h3>Error loading conversations</h3><p>Please check your connection</p></div>';
    }
}

function renderConversations(list) {
    if (!list.length) {
        conversationsList.innerHTML = '<div class="no-conversations"><i class="fas fa-comments"></i><h3>No conversations yet</h3><p>Start a conversation by searching for users</p></div>';
        return;
    }
    conversationsList.innerHTML = '';
    list.forEach(conv => {
        const el = document.createElement('div');
        el.className = 'conversation-item' + (conv.user_id === currentChatUserId ? ' active' : '');
        el.dataset.userId = conv.user_id;
        let preview = conv.last_message || '';
        if (conv.is_sent_by_me) preview = 'You: ' + preview;
        if (preview.length > 40) preview = preview.substring(0, 37) + '...';
        const time = conv.timestamp_formatted || 'Recently';
        el.innerHTML = '<div class="conversation-avatar"><img src="' + (conv.user_photo || '/static/default-profile.png') + '" alt="" onerror="this.src=\'/static/default-profile.png\'"></div><div class="conversation-info"><div class="conversation-header"><div class="conversation-name">' + escapeHtml(conv.user_name) + '</div><div class="conversation-time">' + time + '</div></div><div class="conversation-preview"><div class="conversation-message">' + escapeHtml(preview) + '</div>' + (conv.unread_count > 0 ? '<div class="unread-badge">' + conv.unread_count + '</div>' : '') + '</div></div>';
        el.addEventListener('click', () => {
            openChat(conv.user_id, conv.user_name, conv.user_photo);
            document.querySelectorAll('.conversation-item').forEach(i => i.classList.remove('active'));
            el.classList.add('active');
        });
        conversationsList.appendChild(el);
    });
}

async function openChatFromUrl(userId) {
    try {
        const r = await fetch('/api/search-users?q=' + encodeURIComponent(userId));
        const data = await r.json();
        if (data.status === 'success' && data.results && data.results.length > 0) {
            const user = data.results.find(u => u.user_id === userId);
            if (user) { openChat(user.user_id, user.name, user.photo_url); return; }
        }
    } catch (e) {}
    openChat(userId, 'User', '/static/default-profile.png');
}

async function openChat(userId, userName, userPhoto) {
    if (currentChatUserId === userId) return;
    currentChatUserId = userId;
    renderedMessageIds.clear();
    showLoading();
    chatUserName.textContent = userName;
    chatUserAvatar.src = userPhoto || '/static/default-profile.png';
    chatUserAvatar.onerror = function() { this.src = '/static/default-profile.png'; };
    const vpBtn = document.getElementById('viewProfileBtn');
    if (vpBtn) vpBtn.onclick = () => window.open('/user/' + userId, '_blank');
    emptyChatState.style.display = 'none';
    activeChat.style.display = 'flex';
    if (messagesListener) { messagesListener(); messagesListener = null; }
    if (pollInterval) { clearInterval(pollInterval); pollInterval = null; }
    messagesContainer.innerHTML = '';
    try {
        await loadMessages(userId);
        setupPolling(userId);
        if (window.innerWidth <= 768) {
            const sb = document.querySelector('.conversations-sidebar');
            const ca = document.querySelector('.chat-area');
            if (sb) sb.classList.add('hidden');
            if (ca) ca.classList.add('active');
        }
    } catch (e) {
        showNotification('Error loading chat', 'error');
    } finally {
        hideLoading();
    }
}

async function loadMessages(userId) {
    try {
        const r = await fetch('/api/messages/' + userId);
        const data = await r.json();
        if (data.status === 'success') {
            renderedMessageIds.clear();
            renderMessages(data.messages);
        }
    } catch (e) {
        messagesContainer.innerHTML = '<div class="no-messages"><p>Error loading messages.</p></div>';
    }
}

function setupPolling(userId) {
    if (pollInterval) clearInterval(pollInterval);
    pollInterval = setInterval(async () => {
        if (!currentChatUserId || currentChatUserId !== userId) return;
        try {
            const r = await fetch('/api/messages/' + userId);
            const data = await r.json();
            if (data.status === 'success' && data.messages) {
                let hasNew = false;
                data.messages.forEach(m => {
                    const mid = m.id || (m.senderId + '_' + m.timestamp);
                    if (!renderedMessageIds.has(mid)) {
                        renderedMessageIds.add(mid);
                        renderMessage(m);
                        hasNew = true;
                        if (m.senderId === userId && m.receiverId === currentUserId && m.id) {
                            markMessageAsRead(m.id);
                        }
                    }
                });
                if (hasNew) {
                    scrollToBottom();
                    loadConversations();
                }
            }
        } catch (e) {}
    }, 3000);
}

function formatDateLikeWhatsApp(date) {
    const now = new Date();
    const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    const yesterday = new Date(today); yesterday.setDate(yesterday.getDate() - 1);
    const msgDate = new Date(date.getFullYear(), date.getMonth(), date.getDate());
    if (msgDate.getTime() === today.getTime()) return 'Today';
    if (msgDate.getTime() === yesterday.getTime()) return 'Yesterday';
    if (now - date < 7 * 86400000) return date.toLocaleDateString('en-US', { weekday: 'long' });
    return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
}

function formatTimeLikeWhatsApp(date) {
    return date.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit', hour12: true }).toLowerCase();
}

function addDateDivider(date) {
    const text = formatDateLikeWhatsApp(date);
    const last = messagesContainer.querySelector('.date-divider:last-child');
    if (!last || last.textContent !== text) {
        const d = document.createElement('div');
        d.className = 'date-divider';
        d.innerHTML = '<span>' + text + '</span>';
        messagesContainer.appendChild(d);
    }
}

function renderMessage(message) {
    if (!message || !message.content) return;
    const isSent = message.senderId === currentUserId;
    let date;
    if (message.datetime && typeof message.datetime === 'string') {
        date = new Date(message.datetime);
    } else if (message.timestamp) {
        if (typeof message.timestamp === 'string') date = new Date(message.timestamp);
        else if (message.timestamp.seconds) date = new Date(message.timestamp.seconds * 1000);
        else if (message.timestamp.toDate) date = message.timestamp.toDate();
        else date = new Date();
    } else date = new Date();
    if (isNaN(date.getTime())) date = new Date();
    if (!lastMessageDate || lastMessageDate.toDateString() !== date.toDateString()) {
        addDateDivider(date);
        lastMessageDate = date;
    }
    const bubble = document.createElement('div');
    bubble.className = 'message-bubble ' + (isSent ? 'sent' : 'received');
    const time = formatTimeLikeWhatsApp(date);
    let statusHTML = '';
    if (isSent) {
        statusHTML = message.read
            ? '<span class="message-status"><span class="blue-double-tick"><i class="fas fa-check-double"></i></span></span>'
            : '<span class="message-status"><span class="single-tick"><i class="fas fa-check"></i></span></span>';
    }
    bubble.innerHTML = '<div class="message-content ' + (isSent ? 'sent' : 'received') + '"><div class="message-text">' + escapeHtml(message.content) + '</div><div class="message-info"><span class="message-time">' + time + '</span>' + statusHTML + '</div></div>';
    messagesContainer.appendChild(bubble);
}

function renderMessages(messages) {
    messagesContainer.innerHTML = '';
    lastMessageDate = null;
    if (!messages || !messages.length) {
        messagesContainer.innerHTML = '<div class="no-messages"><p>No messages yet. Start the conversation!</p></div>';
        return;
    }
    messages.sort((a, b) => {
        const ta = a.datetime ? new Date(a.datetime) : (a.timestamp && a.timestamp.seconds ? new Date(a.timestamp.seconds * 1000) : new Date(0));
        const tb = b.datetime ? new Date(b.datetime) : (b.timestamp && b.timestamp.seconds ? new Date(b.timestamp.seconds * 1000) : new Date(0));
        return ta - tb;
    });
    messages.forEach(m => {
        const mid = m.id || (m.senderId + '_' + m.timestamp);
        renderedMessageIds.add(mid);
        renderMessage(m);
    });
    scrollToBottom();
}

function scrollToBottom() {
    setTimeout(() => { if (messagesContainer) messagesContainer.scrollTop = messagesContainer.scrollHeight; }, 100);
}

async function sendMessage() {
    const content = messageInput.value.trim();
    if (!content || !currentChatUserId) return;
    sendMessageBtn.disabled = true;
    try {
        const r = await fetch('/api/send-message', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ receiverId: currentChatUserId, content: content })
        });
        const data = await r.json();
        if (data.status === 'success') {
            messageInput.value = '';
            messageInput.style.height = 'auto';
            // Optimistic render
            const tempMsg = {
                id: data.messageId || ('temp_' + Date.now()),
                senderId: currentUserId,
                receiverId: currentChatUserId,
                content: content,
                datetime: new Date().toISOString(),
                read: false
            };
            renderedMessageIds.add(tempMsg.id);
            renderMessage(tempMsg);
            scrollToBottom();
            loadConversations();
        } else {
            showNotification(data.message || 'Error sending message', 'error');
        }
    } catch (e) {
        showNotification('Error sending message. Please try again.', 'error');
    } finally {
        sendMessageBtn.disabled = false;
    }
}

async function markMessageAsRead(messageId) {
    try { await fetch('/api/mark-read/' + messageId, { method: 'POST' }); } catch (e) {}
}

async function clearChat() {
    if (!currentChatUserId) return;
    if (!confirm('Are you sure you want to clear this chat? This cannot be undone.')) return;
    try {
        const r = await fetch('/api/clear-chat/' + currentChatUserId, { method: 'POST' });
        const data = await r.json();
        if (data.status === 'success') {
            messagesContainer.innerHTML = '<div class="no-messages"><p>Chat cleared</p></div>';
            renderedMessageIds.clear();
            loadConversations();
            showNotification('Chat cleared successfully', 'success');
        } else {
            showNotification(data.message || 'Error clearing chat', 'error');
        }
    } catch (e) {
        showNotification('Error clearing chat', 'error');
    }
}

function setupEventListeners() {
    const newChatBtn = document.getElementById('newChatBtn');
    if (newChatBtn) newChatBtn.addEventListener('click', () => searchConversations.focus());
    const startNewChatBtn = document.getElementById('startNewChatBtn');
    if (startNewChatBtn) startNewChatBtn.addEventListener('click', () => searchConversations.focus());

    if (searchConversations) {
        searchConversations.addEventListener('input', (e) => {
            const q = e.target.value.toLowerCase();
            if (!q) { renderConversations(conversations); return; }
            fetch('/api/search-users?q=' + encodeURIComponent(q))
                .then(r => r.json())
                .then(data => { if (data.status === 'success') displaySearchResults(data.results); })
                .catch(() => {});
        });
    }

    if (messageInput) {
        messageInput.addEventListener('input', function() {
            this.style.height = 'auto';
            this.style.height = Math.min(this.scrollHeight, 120) + 'px';
            if (sendMessageBtn) sendMessageBtn.disabled = !this.value.trim();
        });
        sendMessageBtn.disabled = !messageInput.value.trim();
        messageInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); if (messageInput.value.trim()) sendMessage(); }
        });
    }
    if (sendMessageBtn) sendMessageBtn.addEventListener('click', sendMessage);

    const clearChatBtn = document.getElementById('clearChatBtn');
    if (clearChatBtn) clearChatBtn.addEventListener('click', clearChat);
    const attachBtn = document.getElementById('attachBtn');
    if (attachBtn) attachBtn.addEventListener('click', () => showNotification('Attachment feature coming soon!', 'info'));

    document.addEventListener('click', (e) => {
        if (window.innerWidth <= 768 && activeChat && activeChat.style.display === 'flex' &&
            !e.target.closest('.active-chat') && !e.target.closest('.conversations-sidebar')) {
            const sb = document.querySelector('.conversations-sidebar');
            const ca = document.querySelector('.chat-area');
            if (sb) sb.classList.remove('hidden');
            if (ca) ca.classList.remove('active');
            currentChatUserId = null;
            if (pollInterval) { clearInterval(pollInterval); pollInterval = null; }
            emptyChatState.style.display = 'flex';
            activeChat.style.display = 'none';
        }
    });
}

function displaySearchResults(results) {
    if (!results || !results.length) {
        conversationsList.innerHTML = '<div class="no-conversations"><i class="fas fa-user-slash"></i><h3>No users found</h3><p>Try a different search term</p></div>';
        return;
    }
    conversationsList.innerHTML = '';
    results.forEach(user => {
        const el = document.createElement('div');
        el.className = 'conversation-item';
        el.dataset.userId = user.user_id;
        el.innerHTML = '<div class="conversation-avatar"><img src="' + (user.photo_url || '/static/default-profile.png') + '" alt="" onerror="this.src=\'/static/default-profile.png\'"></div><div class="conversation-info"><div class="conversation-header"><div class="conversation-name">' + escapeHtml(user.name) + '</div></div><div class="conversation-preview"><div class="conversation-message">' + (user.headline ? escapeHtml(user.headline.substring(0, 40)) : 'Click to start chatting') + '</div></div></div>';
        el.addEventListener('click', () => {
            openChat(user.user_id, user.name, user.photo_url);
            searchConversations.value = '';
            renderConversations(conversations);
        });
        conversationsList.appendChild(el);
    });
}

function escapeHtml(text) {
    if (!text) return '';
    const d = document.createElement('div');
    d.textContent = text;
    return d.innerHTML;
}

document.addEventListener('DOMContentLoaded', initMessaging);
