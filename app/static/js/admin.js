let pendingBanUserId = null;

document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.admin-tab').forEach(tab => {
    tab.addEventListener('click', () => switchTab(tab.dataset.tab));
  });

  const annForm = document.getElementById('announcementForm');
  if (annForm) {
    annForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const title = document.getElementById('annTitle').value.trim();
      const message = document.getElementById('annMessage').value.trim();
      const type = document.getElementById('annType').value;
      const broadcast = document.getElementById('annBroadcast').checked;

      if (!title || !message) return showToast('Title and message are required', 'error');

      try {
        const res = await fetch('/api/admin/announcements', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ title, message, type, broadcast }),
        });
        const data = await res.json();
        if (data.status === 'success') {
          showToast('Announcement published!', 'success');
          setTimeout(() => location.reload(), 1000);
        } else {
          showToast(data.message || 'Failed to publish', 'error');
        }
      } catch {
        showToast('Network error', 'error');
      }
    });
  }
});

function switchTab(tabName) {
  document.querySelectorAll('.admin-tab').forEach(t => {
    t.classList.toggle('active', t.dataset.tab === tabName);
  });
  document.querySelectorAll('.tab-panel').forEach(p => {
    p.classList.toggle('active', p.id === `tab-${tabName}`);
  });
}

function showToast(message, type = 'info') {
  const toast = document.getElementById('toast');
  toast.textContent = message;
  toast.className = `toast ${type}`;
  setTimeout(() => toast.classList.add('hidden'), 3500);
}

function openBanModal(userId, userName) {
  pendingBanUserId = userId;
  document.getElementById('banUserLabel').textContent = `Ban ${userName}?`;
  document.getElementById('banReason').value = '';
  document.getElementById('banModal').classList.remove('hidden');
}

function closeBanModal() {
  pendingBanUserId = null;
  document.getElementById('banModal').classList.add('hidden');
}

async function confirmBan() {
  if (!pendingBanUserId) return;
  const reason = document.getElementById('banReason').value.trim() || 'Violated platform policies';
  await adminAction('ban', pendingBanUserId, '', reason);
  closeBanModal();
}

async function adminAction(action, userId, userName, extra) {
  const confirmMessages = {
    delete: `Permanently delete ${userName}? This cannot be undone.`,
    unban: `Unban ${userName}?`,
    visibility: `Toggle visibility for ${userName}?`,
  };

  if (confirmMessages[action] && !confirm(confirmMessages[action])) return;

  let url, method, body;

  switch (action) {
    case 'ban':
      url = `/api/admin/users/${userId}/ban`;
      method = 'POST';
      body = { reason: extra };
      break;
    case 'unban':
      url = `/api/admin/users/${userId}/unban`;
      method = 'POST';
      break;
    case 'visibility':
      url = `/api/admin/users/${userId}/visibility`;
      method = 'POST';
      body = { visibility: extra === 'Public' ? 'Private' : 'Public' };
      break;
    case 'delete':
      url = `/api/admin/users/${userId}/delete`;
      method = 'DELETE';
      break;
    default:
      return;
  }

  try {
    const res = await fetch(url, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : {},
      body: body ? JSON.stringify(body) : undefined,
    });
    const data = await res.json();
    if (data.status === 'success') {
      showToast(data.message, 'success');
      setTimeout(() => location.reload(), 800);
    } else {
      showToast(data.message || 'Action failed', 'error');
    }
  } catch {
    showToast('Network error', 'error');
  }
}

async function updateSwapStatus(swapId, status) {
  if (!status) return;
  if (!confirm(`Change swap ${swapId} to "${status}"?`)) return;

  try {
    const res = await fetch(`/api/admin/swaps/${swapId}/status`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status }),
    });
    const data = await res.json();
    if (data.status === 'success') {
      showToast(data.message, 'success');
      setTimeout(() => location.reload(), 800);
    } else {
      showToast(data.message || 'Update failed', 'error');
    }
  } catch {
    showToast('Network error', 'error');
  }
}

async function deleteSwap(swapId) {
  if (!confirm(`Delete swap ${swapId}?`)) return;

  try {
    const res = await fetch(`/api/admin/swaps/${swapId}/delete`, { method: 'DELETE' });
    const data = await res.json();
    if (data.status === 'success') {
      showToast('Swap deleted', 'success');
      setTimeout(() => location.reload(), 800);
    } else {
      showToast(data.message || 'Delete failed', 'error');
    }
  } catch {
    showToast('Network error', 'error');
  }
}

async function toggleAnnouncement(annId) {
  try {
    const res = await fetch(`/api/admin/announcements/${annId}/toggle`, { method: 'POST' });
    const data = await res.json();
    if (data.status === 'success') {
      showToast('Announcement updated', 'success');
      setTimeout(() => location.reload(), 800);
    } else {
      showToast(data.message || 'Failed', 'error');
    }
  } catch {
    showToast('Network error', 'error');
  }
}

async function deleteAnnouncement(annId) {
  if (!confirm('Delete this announcement?')) return;

  try {
    const res = await fetch(`/api/admin/announcements/${annId}/delete`, { method: 'DELETE' });
    const data = await res.json();
    if (data.status === 'success') {
      showToast('Announcement deleted', 'success');
      setTimeout(() => location.reload(), 800);
    } else {
      showToast(data.message || 'Delete failed', 'error');
    }
  } catch {
    showToast('Network error', 'error');
  }
}
