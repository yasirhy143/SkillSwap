let currentPanel = 'chat';
let roomData = null;
let myData = null;
let partnerData = null;
let messages = [];
let files = [];
let sessions = [];
let progressItems = [];
let typingTimeout = null;
let notesSaveTimeout = null;
let lastTypingState = false;
let pollInterval = null;
let typingInterval = null;

const MONTHS = ['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'];

document.addEventListener('DOMContentLoaded', () => { init(); });

async function init() {
  try {
    const res = await fetch(`/api/skillroom/${ROOM_ID}`);
    const data = await res.json();
    if (data.status !== 'success') throw new Error(data.message || 'Failed to load room');
    roomData = data.room;
    myData = data.currentUser;
    partnerData = data.partner;
  } catch (err) {
    showToast(err.message, 'error');
    setTimeout(() => { window.location.href = '/skill-rooms'; }, 3000);
    return;
  }

  populateHeader();
  populateUserCards();
  setupSidebarNav();
  setupChatInput();
  setupFileUpload();
  setupNotesEditor();
  setupSessionModal();
  setupMeetingForm();
  setupCompleteRoom();
  setupMobileSidebar();
  switchPanel('chat');
  startPolling();
}

function populateHeader() {
  const title = document.getElementById('roomTitle');
  const subtitle = document.getElementById('roomSubtitle');
  const badges = document.getElementById('skillBadges');
  if (title) title.textContent = 'Skill Room';
  if (subtitle && partnerData) subtitle.textContent = partnerData.name || 'Partner';
  if (badges && roomData) {
    badges.innerHTML = '';
    const skills = [roomData.offeredSkill, roomData.requestedSkill].filter(Boolean);
    skills.forEach(skill => {
      const el = document.createElement('span');
      el.className = 'sr-skill-badge';
      el.textContent = skill;
      badges.appendChild(el);
    });
  }
}

function populateUserCards() {
  if (myData) {
    const a = document.getElementById('myAvatar');
    const n = document.getElementById('myName');
    if (a) { a.src = myData.photo_url || '/static/default-profile.png'; a.onerror = function(){ this.src='/static/default-profile.png'; }; }
    if (n) n.textContent = myData.name || 'You';
  }
  if (partnerData) {
    const a = document.getElementById('partnerAvatar');
    const n = document.getElementById('partnerName');
    const s = document.getElementById('partnerStatus');
    if (a) { a.src = partnerData.photo_url || '/static/default-profile.png'; a.onerror = function(){ this.src='/static/default-profile.png'; }; }
    if (n) n.textContent = partnerData.name || 'Partner';
    if (s) { s.textContent = 'Online'; s.className = 'sr-user-status online'; }
  }
}

function setupSidebarNav() {
  document.querySelectorAll('.sr-nav-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      const panel = btn.getAttribute('data-panel');
      if (panel) switchPanel(panel);
    });
  });
}

function setupMobileSidebar() {
  const toggleBtn = document.getElementById('toggleSidebarBtn');
  const sidebar = document.getElementById('srSidebar');
  if (toggleBtn && sidebar) {
    toggleBtn.addEventListener('click', () => {
      sidebar.classList.toggle('open');
    });
  }
}

function switchPanel(panel) {
  currentPanel = panel;
  document.querySelectorAll('.sr-panel').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.sr-nav-btn').forEach(b => b.classList.remove('active'));

  const panelEl = document.getElementById(`panel-${panel}`);
  const btnEl = document.querySelector(`.sr-nav-btn[data-panel="${panel}"]`);
  if (panelEl) panelEl.classList.add('active');
  if (btnEl) btnEl.classList.add('active');

  if (panel === 'chat') loadMessages();
  else if (panel === 'files') loadFiles();
  else if (panel === 'notes') loadNotes();
  else if (panel === 'sessions') loadSessions();
  else if (panel === 'progress') loadProgress();
  else if (panel === 'meeting') loadMeeting();

  // Close sidebar on mobile
  const sidebar = document.getElementById('srSidebar');
  if (sidebar && window.innerWidth < 768) sidebar.classList.remove('open');
}

/* ===================== CHAT ===================== */

async function loadMessages() {
  try {
    const res = await fetch(`/api/skillroom/${ROOM_ID}/messages`);
    const data = await res.json();
    if (data.status !== 'success') throw new Error(data.message);
    messages = data.messages || [];
    renderAllMessages();
  } catch (err) {
    console.error('loadMessages error:', err);
  }
}

function renderAllMessages() {
  const container = document.getElementById('chatMessages');
  const loading = document.getElementById('chatLoading');
  if (!container) return;
  if (loading) loading.style.display = 'none';
  container.innerHTML = '';
  if (messages.length === 0) {
    container.innerHTML = '<div class="sr-empty-state" style="margin:auto;"><i class="fas fa-comments"></i><p>No messages yet. Start the conversation!</p></div>';
    return;
  }
  messages.forEach(msg => container.appendChild(renderMessage(msg)));
  scrollChatToBottom();
}

function renderMessage(msg) {
  const div = document.createElement('div');
  if (msg.type === 'system') {
    div.className = 'sr-msg-bubble system';
    div.textContent = msg.content;
    return div;
  }

  const isSent = msg.senderId === (myData && myData.id);
  div.className = `sr-msg-wrapper ${isSent ? 'sent' : 'received'}`;

  const bubble = document.createElement('div');
  bubble.className = `sr-msg-bubble ${isSent ? 'sent' : 'received'}`;

  if (!isSent && msg.senderName) {
    const senderEl = document.createElement('div');
    senderEl.className = 'sr-msg-sender';
    senderEl.textContent = msg.senderName;
    bubble.appendChild(senderEl);
  }

  const contentEl = document.createElement('div');
  contentEl.className = 'sr-msg-text';
  contentEl.textContent = msg.content || '';
  bubble.appendChild(contentEl);

  const meta = document.createElement('div');
  meta.className = 'sr-msg-meta';
  const time = document.createElement('span');
  time.className = 'sr-msg-time';
  time.textContent = formatTime(msg.createdAt);
  meta.appendChild(time);
  if (isSent) {
    const receipt = document.createElement('span');
    receipt.className = 'sr-msg-receipt';
    receipt.textContent = msg.read ? '\u2713\u2713' : '\u2713';
    meta.appendChild(receipt);
  }
  bubble.appendChild(meta);
  div.appendChild(bubble);
  return div;
}

function scrollChatToBottom() {
  const c = document.getElementById('chatMessages');
  if (c) setTimeout(() => { c.scrollTop = c.scrollHeight; }, 50);
}

function setupChatInput() {
  const input = document.getElementById('messageInput');
  const sendBtn = document.getElementById('sendBtn');
  if (!input || !sendBtn) return;

  input.addEventListener('input', () => {
    sendBtn.disabled = input.value.trim().length === 0;
    autoResizeInput(input);
    handleTypingInput();
  });

  input.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      if (input.value.trim()) sendMessage();
    }
  });

  sendBtn.addEventListener('click', sendMessage);
}

function autoResizeInput(input) {
  input.style.height = 'auto';
  input.style.height = Math.min(input.scrollHeight, 120) + 'px';
}

async function sendMessage() {
  const input = document.getElementById('messageInput');
  const sendBtn = document.getElementById('sendBtn');
  if (!input) return;
  const content = input.value.trim();
  if (!content) return;

  sendBtn.disabled = true;
  input.value = '';
  autoResizeInput(input);

  try {
    const res = await fetch(`/api/skillroom/${ROOM_ID}/messages`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ content })
    });
    const data = await res.json();
    if (data.status !== 'success') throw new Error(data.message);
    sendTypingState(false);
    await loadMessages();
  } catch (err) {
    showToast('Failed to send message', 'error');
    input.value = content;
    sendBtn.disabled = false;
  }
}

function handleTypingInput() {
  if (!lastTypingState) sendTypingState(true);
  clearTimeout(typingTimeout);
  typingTimeout = setTimeout(() => sendTypingState(false), 2000);
}

async function sendTypingState(typing) {
  if (typing === lastTypingState) return;
  lastTypingState = typing;
  try {
    await fetch(`/api/skillroom/${ROOM_ID}/typing`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ typing })
    });
  } catch (_) {}
}

async function pollTyping() {
  if (currentPanel !== 'chat') return;
  try {
    const res = await fetch(`/api/skillroom/${ROOM_ID}/typing-status`);
    const data = await res.json();
    const indicator = document.getElementById('typingIndicator');
    if (!indicator) return;
    if (data.status === 'success' && data.typing) {
      indicator.style.display = 'flex';
    } else {
      indicator.style.display = 'none';
    }
  } catch (_) {}
}

function pollMessages() {
  if (currentPanel !== 'chat') return;
  loadMessages();
}

/* ===================== FILES ===================== */

async function loadFiles() {
  try {
    const res = await fetch(`/api/skillroom/${ROOM_ID}/files`);
    const data = await res.json();
    if (data.status !== 'success') throw new Error(data.message);
    files = data.files || [];
    renderAllFiles();
  } catch (err) {
    console.error('loadFiles error:', err);
  }
}

function renderAllFiles() {
  const container = document.getElementById('filesList');
  if (!container) return;
  container.innerHTML = '';
  if (files.length === 0) {
    container.innerHTML = '<div class="sr-empty-state"><i class="fas fa-cloud-upload-alt"></i><p>No files shared yet. Upload learning materials here.</p></div>';
    return;
  }
  files.forEach(f => container.appendChild(renderFile(f)));
}

function renderFile(file) {
  const filename = file.originalName || file.name || 'file';
  const { icon, color } = getFileIcon(filename);
  const item = document.createElement('div');
  item.className = 'sr-file-item';

  const iconEl = document.createElement('div');
  iconEl.className = 'sr-file-icon';
  iconEl.style.background = color;
  iconEl.innerHTML = `<i class="fas ${icon}"></i>`;

  const info = document.createElement('div');
  info.className = 'sr-file-info';
  info.innerHTML = `<div class="sr-file-name">${escapeHtml(filename)}</div><div class="sr-file-meta">${formatFileSize(file.size)} \u00b7 ${escapeHtml(file.uploaderName || 'Unknown')} \u00b7 ${formatDate(file.createdAt)}</div>`;

  const actions = document.createElement('div');
  actions.className = 'sr-file-actions';

  const dlBtn = document.createElement('button');
  dlBtn.className = 'sr-file-action-btn';
  dlBtn.title = 'Download';
  dlBtn.innerHTML = '<i class="fas fa-download"></i>';
  dlBtn.addEventListener('click', () => downloadFile(file.fileId || file.id));

  const delBtn = document.createElement('button');
  delBtn.className = 'sr-file-action-btn';
  delBtn.title = 'Delete';
  delBtn.innerHTML = '<i class="fas fa-trash"></i>';
  delBtn.style.color = '#ef4444';
  delBtn.addEventListener('click', () => deleteFile(file.fileId || file.id));

  actions.appendChild(dlBtn);
  actions.appendChild(delBtn);
  item.appendChild(iconEl);
  item.appendChild(info);
  item.appendChild(actions);
  return item;
}

async function downloadFile(fileId) {
  try {
    const res = await fetch(`/api/skillroom/${ROOM_ID}/files/${fileId}/download`);
    const data = await res.json();
    if (data.status === 'success' && data.url) {
      window.open(data.url, '_blank');
    } else {
      showToast('Download failed', 'error');
    }
  } catch (_) {
    showToast('Download failed', 'error');
  }
}

async function deleteFile(fileId) {
  if (!confirm('Delete this file?')) return;
  try {
    const res = await fetch(`/api/skillroom/${ROOM_ID}/files/${fileId}`, { method: 'DELETE' });
    const data = await res.json();
    if (data.status === 'success') {
      showToast('File deleted', 'success');
      loadFiles();
    }
  } catch (_) {
    showToast('Failed to delete file', 'error');
  }
}

function setupFileUpload() {
  const input = document.getElementById('fileInput');
  const uploadLabel = document.querySelector('.sr-upload-btn');
  if (!input) return;

  input.addEventListener('change', async () => {
    const file = input.files[0];
    if (!file) return;
    const formData = new FormData();
    formData.append('file', file);

    try {
      const res = await fetch(`/api/skillroom/${ROOM_ID}/files/upload`, {
        method: 'POST',
        body: formData
      });
      const data = await res.json();
      if (data.status === 'success') {
        showToast('File uploaded successfully', 'success');
        input.value = '';
        loadFiles();
      } else {
        showToast(data.message || 'Upload failed', 'error');
      }
    } catch (err) {
      showToast('Upload failed', 'error');
    }
  });
}

/* ===================== NOTES ===================== */

async function loadNotes() {
  try {
    const res = await fetch(`/api/skillroom/${ROOM_ID}/notes`);
    const data = await res.json();
    if (data.status !== 'success') throw new Error(data.message);
    const textarea = document.getElementById('notesEditor');
    if (textarea) textarea.value = (data.notes && data.notes.content) || '';
    updateNotesStatus('Auto-saved');
  } catch (err) {
    console.error('loadNotes error:', err);
  }
}

function setupNotesEditor() {
  const textarea = document.getElementById('notesEditor');
  if (!textarea) return;
  textarea.addEventListener('input', () => {
    updateNotesStatus('Saving...');
    clearTimeout(notesSaveTimeout);
    notesSaveTimeout = setTimeout(() => saveNotes(textarea.value), 1500);
  });
}

async function saveNotes(content) {
  try {
    const res = await fetch(`/api/skillroom/${ROOM_ID}/notes`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ content })
    });
    const data = await res.json();
    if (data.status === 'success') updateNotesStatus('Auto-saved');
    else updateNotesStatus('Failed to save');
  } catch (err) {
    updateNotesStatus('Failed to save');
  }
}

function updateNotesStatus(text) {
  const el = document.getElementById('notesStatus');
  if (el) el.textContent = text;
}

/* ===================== SESSIONS ===================== */

async function loadSessions() {
  try {
    const res = await fetch(`/api/skillroom/${ROOM_ID}/sessions`);
    const data = await res.json();
    if (data.status !== 'success') throw new Error(data.message);
    sessions = data.sessions || [];
    renderAllSessions();
  } catch (err) {
    console.error('loadSessions error:', err);
  }
}

function renderAllSessions() {
  const container = document.getElementById('sessionsList');
  if (!container) return;
  container.innerHTML = '';
  if (sessions.length === 0) {
    container.innerHTML = '<div class="sr-empty-state"><i class="fas fa-calendar-plus"></i><p>No sessions scheduled yet. Plan your learning sessions together.</p></div>';
    return;
  }
  sessions.forEach(s => container.appendChild(renderSession(s)));
}

function renderSession(sess) {
  const card = document.createElement('div');
  card.className = 'sr-session-card';

  const dp = getSessionDateParts(sess.date);
  const dateBadge = document.createElement('div');
  dateBadge.className = 'sr-session-date-badge';
  dateBadge.innerHTML = `<span class="sr-sdb-day">${dp.day}</span><span class="sr-sdb-month">${dp.month}</span>`;

  const info = document.createElement('div');
  info.className = 'sr-session-info';
  info.innerHTML = `<div class="sr-session-title">${escapeHtml(sess.title || 'Untitled')}</div>
    <div class="sr-session-detail"><i class="fas fa-clock"></i> ${escapeHtml(sess.time || '')} \u00b7 ${sess.duration || 60} min</div>
    ${sess.notes ? `<div class="sr-session-detail"><i class="fas fa-sticky-note"></i> ${escapeHtml(sess.notes)}</div>` : ''}
    <span class="sr-session-status sr-ss-${sess.status || 'upcoming'}">${sess.status || 'upcoming'}</span>`;

  const actions = document.createElement('div');
  actions.className = 'sr-session-actions';
  if (sess.status !== 'cancelled' && sess.status !== 'completed') {
    const cancelBtn = document.createElement('button');
    cancelBtn.className = 'sr-action-btn danger';
    cancelBtn.innerHTML = '<i class="fas fa-times"></i> Cancel';
    cancelBtn.addEventListener('click', () => cancelSession(sess.id || sess.sessionId));
    actions.appendChild(cancelBtn);
  }

  card.appendChild(dateBadge);
  card.appendChild(info);
  card.appendChild(actions);
  return card;
}

async function cancelSession(sessionId) {
  if (!confirm('Cancel this session?')) return;
  try {
    await fetch(`/api/skillroom/${ROOM_ID}/sessions/${sessionId}/cancel`, { method: 'POST' });
    showToast('Session cancelled', 'success');
    loadSessions();
  } catch (_) {
    showToast('Failed to cancel', 'error');
  }
}

function setupSessionModal() {
  const modal = document.getElementById('sessionModal');
  const openBtn = document.getElementById('scheduleSessionBtn');
  const closeBtn = document.getElementById('closeSessionModal');
  const cancelBtn = document.getElementById('cancelSessionBtn');
  const confirmBtn = document.getElementById('confirmSessionBtn');

  if (openBtn && modal) {
    openBtn.addEventListener('click', () => {
      modal.style.display = 'flex';
      const dateInput = document.getElementById('sessionDate');
      if (dateInput) dateInput.min = new Date().toISOString().split('T')[0];
    });
  }
  if (closeBtn && modal) closeBtn.addEventListener('click', () => modal.style.display = 'none');
  if (cancelBtn && modal) cancelBtn.addEventListener('click', () => modal.style.display = 'none');
  if (modal) modal.addEventListener('click', (e) => { if (e.target === modal) modal.style.display = 'none'; });

  if (confirmBtn) {
    confirmBtn.addEventListener('click', async () => {
      const payload = {
        title: document.getElementById('sessionTitle')?.value || '',
        date: document.getElementById('sessionDate')?.value || '',
        time: document.getElementById('sessionTime')?.value || '',
        duration: document.getElementById('sessionDuration')?.value || 60,
        notes: document.getElementById('sessionNotes')?.value || ''
      };
      if (!payload.title || !payload.date || !payload.time) {
        showToast('Please fill in title, date, and time', 'error');
        return;
      }
      try {
        const res = await fetch(`/api/skillroom/${ROOM_ID}/sessions`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });
        const data = await res.json();
        if (data.status === 'success') {
          showToast('Session scheduled!', 'success');
          modal.style.display = 'none';
          document.getElementById('sessionTitle').value = '';
          document.getElementById('sessionNotes').value = '';
          loadSessions();
        } else {
          showToast(data.message || 'Failed', 'error');
        }
      } catch (_) {
        showToast('Failed to schedule session', 'error');
      }
    });
  }
}

/* ===================== PROGRESS ===================== */

async function loadProgress() {
  try {
    const res = await fetch(`/api/skillroom/${ROOM_ID}/progress`);
    const data = await res.json();
    if (data.status !== 'success') throw new Error(data.message);
    progressItems = data.progress || [];
    renderAllProgress();
  } catch (err) {
    console.error('loadProgress error:', err);
  }
}

function renderAllProgress() {
  const container = document.getElementById('progressList');
  if (!container) return;
  container.innerHTML = '';
  if (progressItems.length === 0) {
    container.innerHTML = '<div class="sr-empty-state"><i class="fas fa-chart-line"></i><p>No progress items yet.</p></div>';
    return;
  }
  progressItems.forEach(item => container.appendChild(renderProgressItem(item)));
}

function renderProgressItem(item) {
  const card = document.createElement('div');
  card.className = 'sr-progress-item';

  const pct = item.status === 'completed' ? 100 : 50;
  const barColor = item.status === 'completed' ? '#10b981' : '#f59e0b';
  const label = item.status === 'completed' ? 'Completed' : 'In Progress';

  card.innerHTML = `
    <div class="sr-progress-header">
      <span class="sr-progress-skill">${escapeHtml(item.skillName || 'Skill')}</span>
      <span class="sr-progress-label" style="color:${barColor};font-weight:600;font-size:13px;">${label}</span>
    </div>
    <div class="sr-progress-bar-bg">
      <div class="sr-progress-bar-fill" style="width:${pct}%;background:${barColor};"></div>
    </div>
  `;

  const toggleBtn = document.createElement('button');
  toggleBtn.className = 'sr-action-btn';
  toggleBtn.style.marginTop = '10px';
  toggleBtn.textContent = item.status === 'completed' ? 'Mark In Progress' : 'Mark Completed';
  toggleBtn.addEventListener('click', () => toggleProgress(item));
  card.appendChild(toggleBtn);

  return card;
}

async function toggleProgress(item) {
  const newStatus = item.status === 'completed' ? 'in_progress' : 'completed';
  try {
    const res = await fetch(`/api/skillroom/${ROOM_ID}/progress/${item.id || item.progressId}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status: newStatus })
    });
    const data = await res.json();
    if (data.status === 'success') {
      showToast('Progress updated', 'success');
      loadProgress();
    }
  } catch (_) {
    showToast('Failed to update progress', 'error');
  }
}

/* ===================== MEETING ===================== */

function loadMeeting() {
  const link = roomData && roomData.meetingLink;
  const platform = roomData && roomData.meetingPlatform;
  const activeEl = document.getElementById('meetingActive');
  const emptyEl = document.getElementById('meetingEmpty');
  const joinBtn = document.getElementById('meetingJoinBtn');
  const platformBadge = document.getElementById('meetingPlatformBadge');
  const linkInput = document.getElementById('meetingLinkInput');
  const platformSelect = document.getElementById('meetingPlatformInput');
  const clearBtn = document.getElementById('clearMeetingBtn');

  if (link) {
    if (activeEl) activeEl.style.display = 'block';
    if (emptyEl) emptyEl.style.display = 'none';
    if (platformBadge) platformBadge.textContent = platform || 'Meeting';
    if (joinBtn) { joinBtn.href = link; joinBtn.target = '_blank'; }
    if (linkInput) linkInput.value = link;
    if (platformSelect && platform) platformSelect.value = platform;
    if (clearBtn) clearBtn.style.display = 'inline-flex';
  } else {
    if (activeEl) activeEl.style.display = 'none';
    if (emptyEl) emptyEl.style.display = 'block';
    if (clearBtn) clearBtn.style.display = 'none';
  }
}

function setupMeetingForm() {
  const saveBtn = document.getElementById('saveMeetingBtn');
  const clearBtn = document.getElementById('clearMeetingBtn');

  if (saveBtn) {
    saveBtn.addEventListener('click', async () => {
      const link = document.getElementById('meetingLinkInput')?.value?.trim() || '';
      const platform = document.getElementById('meetingPlatformInput')?.value || 'Google Meet';
      if (!link) { showToast('Please enter a meeting link', 'error'); return; }
      try {
        const res = await fetch(`/api/skillroom/${ROOM_ID}/meeting`, {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ link, platform })
        });
        const data = await res.json();
        if (data.status === 'success') {
          showToast('Meeting link saved', 'success');
          if (roomData) { roomData.meetingLink = link; roomData.meetingPlatform = platform; }
          loadMeeting();
        }
      } catch (_) {
        showToast('Failed to save meeting link', 'error');
      }
    });
  }

  if (clearBtn) {
    clearBtn.addEventListener('click', async () => {
      try {
        await fetch(`/api/skillroom/${ROOM_ID}/meeting`, {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ link: '', platform: '' })
        });
        if (roomData) { roomData.meetingLink = ''; roomData.meetingPlatform = ''; }
        loadMeeting();
        showToast('Meeting link removed', 'success');
      } catch (_) {
        showToast('Failed to remove link', 'error');
      }
    });
  }
}

/* ===================== COMPLETE ROOM ===================== */

function setupCompleteRoom() {
  const modal = document.getElementById('completeModal');
  const confirmBtn = document.getElementById('confirmCompleteBtn');

  if (confirmBtn) {
    confirmBtn.addEventListener('click', async () => {
      try {
        const res = await fetch(`/api/skillroom/${ROOM_ID}/complete`, { method: 'POST' });
        const data = await res.json();
        if (data.status === 'success') {
          showToast('Room completed!', 'success');
          setTimeout(() => { window.location.href = '/skill-rooms'; }, 1500);
        }
      } catch (_) {
        showToast('Failed to complete room', 'error');
      }
    });
  }
}

/* ===================== POLLING ===================== */

function startPolling() {
  pollInterval = setInterval(pollMessages, 5000);
  typingInterval = setInterval(pollTyping, 3000);
}

function stopPolling() {
  if (pollInterval) { clearInterval(pollInterval); pollInterval = null; }
  if (typingInterval) { clearInterval(typingInterval); typingInterval = null; }
}

document.addEventListener('visibilitychange', () => {
  if (document.hidden) { stopPolling(); }
  else if (!pollInterval) { startPolling(); }
});

window.addEventListener('beforeunload', stopPolling);

/* ===================== UTILITIES ===================== */

function formatFileSize(bytes) {
  if (bytes == null || isNaN(bytes)) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB'];
  let i = 0, size = Number(bytes);
  while (size >= 1024 && i < units.length - 1) { size /= 1024; i++; }
  return (i === 0 ? size : size.toFixed(1)) + ' ' + units[i];
}

function formatDate(ts) {
  if (!ts) return '';
  let d;
  if (ts && ts.seconds) d = new Date(ts.seconds * 1000);
  else if (typeof ts === 'string') d = new Date(ts);
  else return '';
  if (isNaN(d.getTime())) return '';
  return `${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear()}`;
}

function formatTime(ts) {
  if (!ts) return '';
  let d;
  if (ts && ts.seconds) d = new Date(ts.seconds * 1000);
  else if (typeof ts === 'string') d = new Date(ts);
  else return '';
  if (isNaN(d.getTime())) return '';
  return `${String(d.getHours()).padStart(2,'0')}:${String(d.getMinutes()).padStart(2,'0')}`;
}

function getSessionDateParts(dateStr) {
  if (!dateStr) return { day: '--', month: '---' };
  const parts = dateStr.split('-');
  if (parts.length < 3) return { day: '--', month: '---' };
  return { day: parts[2].replace(/^0/, ''), month: MONTHS[parseInt(parts[1],10)-1] || '---' };
}

function showToast(message, type) {
  type = type || 'info';
  let container = document.getElementById('srToastContainer');
  if (!container) {
    container = document.createElement('div');
    container.id = 'srToastContainer';
    container.className = 'sr-toast-container';
    document.body.appendChild(container);
  }
  const toast = document.createElement('div');
  toast.className = `sr-toast sr-toast-${type}`;
  const icons = { success: 'check-circle', error: 'exclamation-circle', info: 'info-circle' };
  toast.innerHTML = `<i class="fas fa-${icons[type] || 'info-circle'}"></i> ${escapeHtml(message)}`;
  container.appendChild(toast);
  setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateX(100%)';
    toast.style.transition = 'all 0.3s ease';
    setTimeout(() => toast.remove(), 300);
  }, 3000);
}

function escapeHtml(text) {
  if (!text) return '';
  const d = document.createElement('div');
  d.appendChild(document.createTextNode(text));
  return d.innerHTML;
}

function getFileIcon(filename) {
  const ext = (filename || '').split('.').pop().toLowerCase();
  const map = {
    pdf: { icon: 'fa-file-pdf', color: '#ef4444' },
    doc: { icon: 'fa-file-word', color: '#3b82f6' }, docx: { icon: 'fa-file-word', color: '#3b82f6' },
    xls: { icon: 'fa-file-excel', color: '#22c55e' }, xlsx: { icon: 'fa-file-excel', color: '#22c55e' },
    ppt: { icon: 'fa-file-powerpoint', color: '#f97316' }, pptx: { icon: 'fa-file-powerpoint', color: '#f97316' },
    jpg: { icon: 'fa-file-image', color: '#22c55e' }, jpeg: { icon: 'fa-file-image', color: '#22c55e' },
    png: { icon: 'fa-file-image', color: '#22c55e' }, gif: { icon: 'fa-file-image', color: '#22c55e' },
    mp4: { icon: 'fa-file-video', color: '#f59e0b' }, webm: { icon: 'fa-file-video', color: '#f59e0b' },
    zip: { icon: 'fa-file-zipper', color: '#a855f7' }, rar: { icon: 'fa-file-zipper', color: '#a855f7' },
    txt: { icon: 'fa-file-lines', color: '#6b7280' }, md: { icon: 'fa-file-lines', color: '#6b7280' },
    js: { icon: 'fa-file-code', color: '#f59e0b' }, py: { icon: 'fa-file-code', color: '#3b82f6' },
    html: { icon: 'fa-file-code', color: '#f97316' }, css: { icon: 'fa-file-code', color: '#3b82f6' }
  };
  return map[ext] || { icon: 'fa-file', color: '#6b7280' };
}
