/**
 * transcription.js — Dashboard CRUD operations
 *
 * Features:
 *  - Load and paginate transcription history
 *  - Search with debounce
 *  - View individual transcription
 *  - Edit (update) transcription
 *  - Delete with confirmation
 *  - Toast notifications
 *  - Stat cards
 */

'use strict';

// ============================================================
// Config
// ============================================================
const API_BASE = '/api';
const DEFAULT_LIMIT = 10;

// ============================================================
// State
// ============================================================
let currentPage = 1;
let totalPages  = 1;
let searchQuery = '';
let editingId   = null;
let deletingId  = null;
let viewingId   = null;
let debounceTimer = null;

// ============================================================
// DOM references
// ============================================================
const tableBody    = document.getElementById('tableBody');
const searchInput  = document.getElementById('searchInput');
const paginationEl = document.getElementById('pagination');
const refreshBtn   = document.getElementById('refreshBtn');
const saveEditBtn  = document.getElementById('saveEditBtn');
const confirmDeleteBtn = document.getElementById('confirmDeleteBtn');
const viewEditBtn  = document.getElementById('viewEditBtn');
const menuToggle   = document.getElementById('menuToggle');
const sidebar      = document.getElementById('sidebar');

// Stat cards
const totalCountEl = document.getElementById('totalCount');
const pageCountEl  = document.getElementById('pageCount');
const totalPagesEl = document.getElementById('totalPages');
const dbStatusEl   = document.getElementById('dbStatus');

// ============================================================
// API helpers
// ============================================================
async function apiFetch(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  });

  if (!res.ok) {
    let errMsg = `HTTP ${res.status}`;
    try {
      const json = await res.json();
      errMsg = json.error || json.detail || errMsg;
    } catch {}
    throw new Error(errMsg);
  }

  if (res.status === 204) return null;
  return res.json();
}

// ============================================================
// Load transcriptions
// ============================================================
async function loadTranscriptions(page = 1, search = '') {
  currentPage = page;
  searchQuery = search;

  tableBody.innerHTML = `
    <tr>
      <td colspan="5" style="text-align:center; padding:40px; color:var(--text-muted);">
        <div class="spinner"></div>
        <div style="margin-top:12px;">Loading...</div>
      </td>
    </tr>`;

  try {
    const params = new URLSearchParams({ page, limit: DEFAULT_LIMIT });
    if (search.trim()) params.set('search', search.trim());

    const data = await apiFetch(`/transcriptions?${params}`);

    // Update stats
    totalCountEl.textContent = data.total;
    pageCountEl.textContent  = data.items.length;
    totalPagesEl.textContent = data.pages;
    totalPages = data.pages;
    dbStatusEl.textContent   = 'Connected';

    // Render table
    if (data.items.length === 0) {
      tableBody.innerHTML = `
        <tr>
          <td colspan="5">
            <div class="empty-state">
              <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                <path stroke-linecap="round" stroke-linejoin="round" d="M19.5 14.25v-2.625a3.375 3.375 0 0 0-3.375-3.375h-1.5A1.125 1.125 0 0 1 13.5 7.125v-1.5a3.375 3.375 0 0 0-3.375-3.375H8.25m0 12.75h7.5m-7.5 3H12M10.5 2.25H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 0 0-9-9Z"/>
              </svg>
              <h3>${search ? 'No results found' : 'No transcriptions yet'}</h3>
              <p>${search ? `No transcriptions match "${search}"` : 'Start a recording to see your transcriptions here.'}</p>
            </div>
          </td>
        </tr>`;
    } else {
      tableBody.innerHTML = data.items.map(item => renderRow(item)).join('');
      attachRowEvents();
    }

    renderPagination(data.page, data.pages, data.total);

  } catch (err) {
    tableBody.innerHTML = `
      <tr>
        <td colspan="5" style="text-align:center; padding:40px; color:var(--danger);">
          <i class="bi bi-exclamation-triangle-fill" style="font-size:24px;"></i>
          <div style="margin-top:12px;">Failed to load: ${err.message}</div>
        </td>
      </tr>`;
    dbStatusEl.textContent = 'Error';
    dbStatusEl.style.color = 'var(--danger)';
    showToast(`Load error: ${err.message}`, 'error');
  }
}

// ============================================================
// Row rendering
// ============================================================
function renderRow(item) {
  const created = formatDate(item.created_at);
  const preview = truncate(item.transcript, 120);
  const lang    = item.language || 'Unknown';

  return `
    <tr data-id="${item.id}">
      <td class="td-id">#${item.id}</td>
      <td class="td-text">
        <div class="td-text-inner" title="${escapeHtml(item.transcript)}">${escapeHtml(preview)}</div>
      </td>
      <td class="td-lang"><span class="lang-badge">${escapeHtml(lang)}</span></td>
      <td class="td-date">${created}</td>
      <td class="td-actions">
        <button class="btn-icon view-btn" data-id="${item.id}" title="View">
          <i class="bi bi-eye"></i>
        </button>
        <button class="btn-icon edit-btn" data-id="${item.id}" title="Edit">
          <i class="bi bi-pencil"></i>
        </button>
        <button class="btn-icon danger delete-btn" data-id="${item.id}" title="Delete">
          <i class="bi bi-trash"></i>
        </button>
      </td>
    </tr>`;
}

function attachRowEvents() {
  document.querySelectorAll('.view-btn').forEach(btn => {
    btn.addEventListener('click', () => openViewModal(parseInt(btn.dataset.id)));
  });
  document.querySelectorAll('.edit-btn').forEach(btn => {
    btn.addEventListener('click', () => openEditModal(parseInt(btn.dataset.id)));
  });
  document.querySelectorAll('.delete-btn').forEach(btn => {
    btn.addEventListener('click', () => openDeleteModal(parseInt(btn.dataset.id)));
  });
}

// ============================================================
// Pagination
// ============================================================
function renderPagination(page, pages, total) {
  if (pages <= 1) { paginationEl.innerHTML = ''; return; }

  let html = `<span class="page-info">Page ${page} of ${pages} (${total} total)</span>`;
  html += `<button class="page-btn" onclick="loadTranscriptions(1,'${searchQuery}')" ${page === 1 ? 'disabled' : ''} title="First">«</button>`;
  html += `<button class="page-btn" onclick="loadTranscriptions(${page-1},'${searchQuery}')" ${page === 1 ? 'disabled' : ''} title="Previous">‹</button>`;

  const start = Math.max(1, page - 2);
  const end   = Math.min(pages, page + 2);
  for (let p = start; p <= end; p++) {
    html += `<button class="page-btn ${p === page ? 'active' : ''}" onclick="loadTranscriptions(${p},'${searchQuery}')">${p}</button>`;
  }

  html += `<button class="page-btn" onclick="loadTranscriptions(${page+1},'${searchQuery}')" ${page === pages ? 'disabled' : ''} title="Next">›</button>`;
  html += `<button class="page-btn" onclick="loadTranscriptions(${pages},'${searchQuery}')" ${page === pages ? 'disabled' : ''} title="Last">»</button>`;
  paginationEl.innerHTML = html;
}

// ============================================================
// View modal
// ============================================================
async function openViewModal(id) {
  viewingId = id;
  try {
    const item = await apiFetch(`/transcriptions/${id}`);
    document.getElementById('viewModalId').textContent = `#${item.id}`;
    document.getElementById('viewLang').textContent = item.language || 'Unknown';
    document.getElementById('viewDate').textContent = formatDate(item.created_at);
    document.getElementById('viewText').textContent = item.transcript;
    openModal('viewModal');
  } catch (err) {
    showToast(`Failed to load transcription: ${err.message}`, 'error');
  }
}

// ============================================================
// Edit modal
// ============================================================
async function openEditModal(id) {
  editingId = id;
  try {
    const item = await apiFetch(`/transcriptions/${id}`);
    document.getElementById('editModalId').textContent = `#${item.id}`;
    document.getElementById('editTranscript').value = item.transcript;
    document.getElementById('editLanguage').value = item.language || '';
    openModal('editModal');
  } catch (err) {
    showToast(`Failed to load transcription: ${err.message}`, 'error');
  }
}

async function saveEdit() {
  if (!editingId) return;

  const transcript = document.getElementById('editTranscript').value.trim();
  const language   = document.getElementById('editLanguage').value.trim() || null;

  if (!transcript) {
    showToast('Transcript cannot be empty.', 'warning');
    return;
  }

  saveEditBtn.disabled = true;
  saveEditBtn.innerHTML = '<div class="spinner"></div> Saving...';

  try {
    await apiFetch(`/transcriptions/${editingId}`, {
      method: 'PUT',
      body: JSON.stringify({ transcript, language }),
    });
    closeModal('editModal');
    showToast('Transcription updated successfully.', 'success');
    loadTranscriptions(currentPage, searchQuery);
  } catch (err) {
    showToast(`Update failed: ${err.message}`, 'error');
  } finally {
    saveEditBtn.disabled = false;
    saveEditBtn.innerHTML = '<i class="bi bi-check-lg"></i> Save Changes';
  }
}

// ============================================================
// Delete modal
// ============================================================
function openDeleteModal(id) {
  deletingId = id;
  document.getElementById('deleteModalId').textContent = `#${id}`;
  openModal('deleteModal');
}

async function confirmDelete() {
  if (!deletingId) return;

  confirmDeleteBtn.disabled = true;
  confirmDeleteBtn.innerHTML = '<div class="spinner"></div> Deleting...';

  try {
    await apiFetch(`/transcriptions/${deletingId}`, { method: 'DELETE' });
    closeModal('deleteModal');
    showToast('Transcription deleted.', 'success');

    // Go to previous page if last item on page
    const newPage = currentPage > 1 && parseInt(pageCountEl.textContent) === 1
      ? currentPage - 1
      : currentPage;
    loadTranscriptions(newPage, searchQuery);
  } catch (err) {
    showToast(`Delete failed: ${err.message}`, 'error');
  } finally {
    confirmDeleteBtn.disabled = false;
    confirmDeleteBtn.innerHTML = '<i class="bi bi-trash"></i> Delete';
    deletingId = null;
  }
}

// ============================================================
// Modal helpers
// ============================================================
function openModal(id) {
  document.getElementById(id).classList.add('open');
}

function closeModal(id) {
  document.getElementById(id).classList.remove('open');
}

// Make closeModal global for inline onclick handlers
window.closeModal = closeModal;
window.loadTranscriptions = loadTranscriptions;

// ============================================================
// Toast
// ============================================================
function showToast(message, type = 'info') {
  const container = document.getElementById('toast-container');
  const icons = {
    success: '<i class="bi bi-check-circle-fill toast-icon"></i>',
    error:   '<i class="bi bi-x-circle-fill toast-icon"></i>',
    info:    '<i class="bi bi-info-circle-fill toast-icon"></i>',
    warning: '<i class="bi bi-exclamation-triangle-fill toast-icon"></i>',
  };
  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;
  toast.innerHTML = `${icons[type] || icons.info}<span>${message}</span>`;
  container.appendChild(toast);
  setTimeout(() => { toast.style.opacity = '0'; toast.style.transition = 'opacity 0.3s'; setTimeout(() => toast.remove(), 300); }, 4000);
}

// ============================================================
// Utility
// ============================================================
function formatDate(dateStr) {
  if (!dateStr) return '—';
  try {
    const d = new Date(dateStr);
    return d.toLocaleString('en-IN', {
      day: '2-digit', month: 'short', year: 'numeric',
      hour: '2-digit', minute: '2-digit',
    });
  } catch { return dateStr; }
}

function truncate(str, max) {
  if (!str) return '';
  return str.length > max ? str.slice(0, max) + '…' : str;
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

// ============================================================
// Health check
// ============================================================
async function checkHealth() {
  try {
    const h = await apiFetch('/health');
    if (h.database !== 'ok') {
      dbStatusEl.textContent = 'DB Error';
      dbStatusEl.style.color = 'var(--danger)';
      showToast(`Database issue: ${h.database}`, 'warning');
    }
  } catch {
    dbStatusEl.textContent = 'API offline';
    dbStatusEl.style.color = 'var(--danger)';
  }
}

// ============================================================
// Event listeners
// ============================================================
searchInput.addEventListener('input', () => {
  clearTimeout(debounceTimer);
  debounceTimer = setTimeout(() => {
    loadTranscriptions(1, searchInput.value);
  }, 400);
});

refreshBtn.addEventListener('click', () => {
  loadTranscriptions(currentPage, searchQuery);
});

saveEditBtn.addEventListener('click', saveEdit);
confirmDeleteBtn.addEventListener('click', confirmDelete);

viewEditBtn.addEventListener('click', () => {
  closeModal('viewModal');
  if (viewingId) openEditModal(viewingId);
});

menuToggle.addEventListener('click', () => {
  sidebar.classList.toggle('mobile-open');
});

// Close modals on overlay click
document.querySelectorAll('.modal-overlay').forEach(el => {
  el.addEventListener('click', e => {
    if (e.target === el) el.classList.remove('open');
  });
});

// Keyboard: Escape closes modals
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') {
    document.querySelectorAll('.modal-overlay.open').forEach(el => el.classList.remove('open'));
  }
});

// ============================================================
// Init
// ============================================================
checkHealth();
loadTranscriptions(1, '');
