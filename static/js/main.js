/**
 * OUTFIT – Smart Clothes Manager
 * Main JavaScript Application File
 */

'use strict';

// ============================================================
// APP INITIALIZATION
// ============================================================
document.addEventListener('DOMContentLoaded', function () {
    initTheme();
    initSidebar();
    initToasts();
    initImagePreviews();
    initScrollTop();
    initActiveNavLink();
    initSubcategoryLoader();
    initMarkdownRenderer();
    initOutfitItemSelector();
    initCapsuleItemSelector();
    initDeleteConfirmations();
    animateNumbers();
});

// ============================================================
// THEME TOGGLE
// ============================================================
function initTheme() {
    const savedTheme = document.documentElement.getAttribute('data-theme') || 'light';
    applyTheme(savedTheme);

    document.querySelectorAll('[data-theme-toggle]').forEach(btn => {
        btn.addEventListener('click', function () {
            const current = document.documentElement.getAttribute('data-theme');
            const next = current === 'dark' ? 'light' : 'dark';
            applyTheme(next);
            // Save via AJAX
            fetch('/settings/', {
                method: 'POST',
                headers: { 'X-CSRFToken': getCsrfToken(), 'Content-Type': 'application/x-www-form-urlencoded' },
                body: `theme=${next}`
            }).catch(() => {});
        });
    });
}

function applyTheme(theme) {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('outfit-theme', theme);
    // Update toggle icons
    document.querySelectorAll('[data-theme-toggle]').forEach(btn => {
        const icon = btn.querySelector('i');
        if (icon) {
            icon.className = theme === 'dark' ? 'bi bi-sun-fill' : 'bi bi-moon-fill';
        }
    });
}

// ============================================================
// SIDEBAR
// ============================================================
function initSidebar() {
    const sidebar = document.getElementById('sidebar');
    const overlay = document.getElementById('sidebarOverlay');
    const toggleBtn = document.getElementById('sidebarToggle');
    const desktopCollapseBtn = document.getElementById('desktopSidebarCollapse');

    if (!sidebar) return;

    if (localStorage.getItem('outfit-sidebar-collapsed') === '1' && window.innerWidth > 1024) {
        document.body.classList.add('sidebar-collapsed');
    }

    function openSidebar() {
        sidebar.classList.add('open');
        if (overlay) overlay.classList.add('show');
        document.body.style.overflow = 'hidden';
    }

    function closeSidebar() {
        sidebar.classList.remove('open');
        if (overlay) overlay.classList.remove('show');
        document.body.style.overflow = '';
    }

    if (toggleBtn) toggleBtn.addEventListener('click', openSidebar);
    if (overlay) overlay.addEventListener('click', closeSidebar);
    if (desktopCollapseBtn) {
        desktopCollapseBtn.addEventListener('click', function () {
            document.body.classList.toggle('sidebar-collapsed');
            localStorage.setItem(
                'outfit-sidebar-collapsed',
                document.body.classList.contains('sidebar-collapsed') ? '1' : '0'
            );
        });
    }

    // Close on escape
    document.addEventListener('keydown', e => {
        if (e.key === 'Escape') closeSidebar();
    });
}

// ============================================================
// ACTIVE NAV LINK
// ============================================================
function initActiveNavLink() {
    const path = window.location.pathname;
    document.querySelectorAll('.sidebar-nav .nav-link').forEach(link => {
        const href = link.getAttribute('href');
        if (href && path.startsWith(href) && href !== '/') {
            link.classList.add('active');
        }
    });
}

// ============================================================
// TOAST NOTIFICATIONS
// ============================================================
function initToasts() {
    const container = document.getElementById('toastContainer');
    if (!container) return;

    // Auto-dismiss after 4s
    container.querySelectorAll('.toast-outfit').forEach(toast => {
        setTimeout(() => dismissToast(toast), 4000);
    });
}

function showToast(message, type = 'success') {
    const container = document.getElementById('toastContainer');
    if (!container) return;

    const icons = { success: '✅', error: '❌', info: 'ℹ️', warning: '⚠️' };
    const toast = document.createElement('div');
    toast.className = `toast-outfit toast-${type}`;
    toast.innerHTML = `
        <div class="toast-icon">${icons[type] || '✅'}</div>
        <div style="flex:1; font-size:14px; color:var(--color-text);">${message}</div>
        <button onclick="this.closest('.toast-outfit').remove()" style="border:none;background:none;cursor:pointer;color:var(--color-text-muted);font-size:18px;">×</button>
    `;
    container.appendChild(toast);
    setTimeout(() => dismissToast(toast), 4000);
}

function dismissToast(toast) {
    toast.style.animation = 'toastOut 0.3s ease forwards';
    setTimeout(() => toast.remove(), 300);
}

// ============================================================
// IMAGE PREVIEW ON UPLOAD
// ============================================================
function initImagePreviews() {
    document.querySelectorAll('input[type="file"][accept*="image"]').forEach(input => {
        input.addEventListener('change', function () {
            const file = this.files[0];
            if (!file) return;

            const previewId = this.dataset.preview || this.id.replace('id_', '') + '_preview';
            const preview = document.getElementById(previewId) ||
                            this.closest('.form-group, .mb-3')?.querySelector('.img-preview-wrapper img, .generic-preview');
            if (preview) {
                const reader = new FileReader();
                reader.onload = e => {
                    preview.src = e.target.result;
                    preview.style.display = 'block';
                    const wrapper = preview.closest('.img-preview-wrapper');
                    if (wrapper) wrapper.querySelector('.preview-placeholder')?.remove();
                };
                reader.readAsDataURL(file);
            }

            const infoEl = document.getElementById('imageFileInfo');
            if (infoEl) {
                const kb = Math.max(1, Math.round(file.size / 1024));
                infoEl.textContent = `Selected: ${file.name} (${kb} KB)`;
            }
        });
    });
}

// ============================================================
// SCROLL TO TOP
// ============================================================
function initScrollTop() {
    const btn = document.getElementById('scrollTopBtn');
    if (!btn) return;

    window.addEventListener('scroll', () => {
        btn.classList.toggle('visible', window.scrollY > 300);
    });
    btn.addEventListener('click', () => window.scrollTo({ top: 0, behavior: 'smooth' }));
}

// ============================================================
// SUBCATEGORY DYNAMIC LOADER
// ============================================================
function initSubcategoryLoader() {
    const catSelect = document.getElementById('id_category');
    const subcatSelect = document.getElementById('id_subcategory');
    if (!catSelect || !subcatSelect) return;

    catSelect.addEventListener('change', function () {
        const categoryId = this.value;
        if (!categoryId) {
            subcatSelect.innerHTML = '<option value="">Select subcategory</option>';
            return;
        }
        fetch(`/ajax/subcategories/?category_id=${categoryId}`)
            .then(r => r.json())
            .then(data => {
                subcatSelect.innerHTML = '<option value="">Select subcategory (optional)</option>';
                data.subcategories.forEach(sub => {
                    const opt = document.createElement('option');
                    opt.value = sub.id;
                    opt.textContent = sub.name;
                    subcatSelect.appendChild(opt);
                });
            })
            .catch(() => {});
    });
}

// ============================================================
// MARKDOWN RENDERER FOR AI CHAT
// ============================================================
function initMarkdownRenderer() {
    // Simple markdown-to-HTML
}

function renderMarkdown(text) {
    return text
        .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
        .replace(/\*(.*?)\*/g, '<em>$1</em>')
        .replace(/^# (.*$)/gim, '<h4>$1</h4>')
        .replace(/^## (.*$)/gim, '<h5>$1</h5>')
        .replace(/^- (.*$)/gim, '<div style="display:flex;gap:6px;margin:2px 0"><span>•</span><span>$1</span></div>')
        .replace(/\n\n/g, '<br><br>')
        .replace(/\n/g, '<br>');
}

// ============================================================
// AI CHAT
// ============================================================
let chatHistory = [];

function sendChatMessage() {
    const input = document.getElementById('ai_chat_input');
    if (!input) return;
    const message = input.value.trim();
    if (!message) return;

    // Append user message
    appendChatMessage(message, 'user');
    input.value = '';
    input.focus();

    // Show loading
    const loadingId = 'loading-' + Date.now();
    appendLoadingMessage(loadingId);

    fetch('/ai-assistant/chat/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCsrfToken()
        },
        body: JSON.stringify({ message })
    })
    .then(r => r.json())
    .then(data => {
        removeLoadingMessage(loadingId);
        appendChatMessage(data.response || 'Sorry, I had trouble responding.', 'ai');
    })
    .catch(() => {
        removeLoadingMessage(loadingId);
        appendChatMessage('Sorry, something went wrong. Please try again!', 'ai');
    });
}

function appendChatMessage(text, role) {
    const container = document.getElementById('chatMessages');
    if (!container) return;

    const isAI = role === 'ai';
    const div = document.createElement('div');
    div.className = `chat-message ${isAI ? '' : 'user'}`;
    div.innerHTML = `
        <div class="chat-avatar ${isAI ? 'ai' : 'user'}">${isAI ? '👗' : '👤'}</div>
        <div class="chat-bubble ${isAI ? 'ai' : 'user'}">${isAI ? renderMarkdown(text) : escapeHTML(text)}</div>
    `;
    container.appendChild(div);
    container.scrollTop = container.scrollHeight;
}

function appendLoadingMessage(id) {
    const container = document.getElementById('chatMessages');
    if (!container) return;
    const div = document.createElement('div');
    div.className = 'chat-message';
    div.id = id;
    div.innerHTML = `
        <div class="chat-avatar ai">👗</div>
        <div class="chat-bubble ai" style="display:flex;gap:6px;align-items:center;">
            <div class="typing-dot"></div>
            <div class="typing-dot" style="animation-delay:0.2s"></div>
            <div class="typing-dot" style="animation-delay:0.4s"></div>
        </div>
    `;
    container.appendChild(div);
    container.scrollTop = container.scrollHeight;
}

function removeLoadingMessage(id) {
    document.getElementById(id)?.remove();
}

function sendQuickReply(text) {
    const input = document.getElementById('ai_chat_input');
    if (input) { input.value = text; sendChatMessage(); }
}

// ============================================================
// OUTFIT ITEM SELECTOR (Create/Edit Outfit)
// ============================================================
function initOutfitItemSelector() {
    const selector = document.getElementById('outfitItemSelector');
    if (!selector) return;

    // Filter items by category
    const catBtns = document.querySelectorAll('[data-filter-cat]');
    catBtns.forEach(btn => {
        btn.addEventListener('click', function () {
            catBtns.forEach(b => b.classList.remove('active'));
            this.classList.add('active');
            const cat = this.dataset.filterCat;
            filterItems(cat);
        });
    });

    function filterItems(cat) {
        document.querySelectorAll('.item-selector-card').forEach(card => {
            if (!cat || cat === 'all' || card.dataset.catSlug === cat || card.dataset.catName?.toLowerCase().includes(cat.toLowerCase())) {
                card.style.display = '';
            } else {
                card.style.display = 'none';
            }
        });
    }

    // Item selection + live studio preview
    document.querySelectorAll('.item-selector-card').forEach(card => {
        card.addEventListener('click', function () {
            const itemId = this.dataset.itemId;
            const isSelected = this.classList.contains('selected');

            if (isSelected) {
                this.classList.remove('selected');
                document.getElementById(`item-hidden-${itemId}`)?.remove();
            } else {
                this.classList.add('selected');
                const hidden = document.createElement('input');
                hidden.type = 'hidden';
                hidden.name = 'items';
                hidden.value = itemId;
                hidden.id = `item-hidden-${itemId}`;
                document.getElementById('outfitForm')?.appendChild(hidden);
            }

            updateSelectedCount();
            renderStudioPreview();
        });
    });

    function updateSelectedCount() {
        const count = document.querySelectorAll('.item-selector-card.selected').length;
        const counter = document.getElementById('selectedCount');
        if (counter) counter.textContent = `${count} item${count !== 1 ? 's' : ''} selected`;
    }

    window.renderStudioPreview = function () {
        const previewBoard = document.getElementById('studioPreviewBoard');
        if (!previewBoard) return;
        const selectedCards = Array.from(document.querySelectorAll('.item-selector-card.selected'));
        if (!selectedCards.length) {
            previewBoard.innerHTML = '<div class="text-center text-muted small py-4">Click tops, bottoms, shoes, or accessories on the right to preview your live outfit combination.</div>';
            return;
        }
        previewBoard.innerHTML = selectedCards.map(card => {
            const id = card.dataset.itemId;
            const name = escapeHTML(card.dataset.itemName || 'Clothing Item');
            const slot = escapeHTML(card.dataset.slotLabel || card.dataset.catName || 'Piece');
            const color = escapeHTML(card.dataset.itemColor || '');
            const img = card.dataset.itemImg || '/static/images/no_image.png';
            return `
              <div class="studio-preview-chip">
                <img src="${img}" alt="${name}" onerror="this.src='/static/images/no_image.png'">
                <div class="flex-fill" style="min-width:0;">
                  <div class="fw-semibold text-truncate" style="font-size:13px;">${name}</div>
                  <div class="text-muted" style="font-size:11px;">${slot}${color ? ' • ' + color : ''}</div>
                </div>
                <button type="button" class="btn btn-sm btn-secondary py-0 px-2" onclick="deselectStudioItem('${id}')" title="Remove">&times;</button>
              </div>
            `;
        }).join('');
    };

    window.deselectStudioItem = function (itemId) {
        const card = document.querySelector(`.item-selector-card[data-item-id="${itemId}"]`);
        if (card && card.classList.contains('selected')) {
            card.click();
        }
    };

    renderStudioPreview();
}

// ============================================================
// CLOTHING QUICK-VIEW MODAL & SHARE LINK COPY
// ============================================================
function openClothingQuickView(jsonUrl) {
    const modalEl = document.getElementById('clothingQuickViewModal');
    const bodyEl = document.getElementById('clothingQuickViewBody');
    if (!modalEl || !bodyEl) return;

    bodyEl.innerHTML = '<div class="p-4"><div class="skeleton-shimmer mb-3" style="height:220px;"></div><div class="skeleton-shimmer mb-2" style="height:20px; width:60%;"></div><div class="skeleton-shimmer" style="height:16px; width:40%;"></div></div>';
    const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
    modal.show();

    fetch(jsonUrl)
        .then(r => r.json())
        .then(item => {
            bodyEl.innerHTML = `
              <div class="row g-3 align-items-center">
                <div class="col-md-5">
                  <img src="${item.image_url}" alt="${escapeHTML(item.name)}" class="w-100 rounded" style="max-height:280px; object-fit:cover;" onerror="this.src='/static/images/no_image.png'">
                </div>
                <div class="col-md-7">
                  <div class="d-flex justify-content-between align-items-start gap-2 mb-2">
                    <h4 class="font-display fw-bold mb-0">${escapeHTML(item.name)}</h4>
                    <span class="badge-status status-${escapeHTML(item.status_code)}">${escapeHTML(item.status)}</span>
                  </div>
                  <div class="text-muted small mb-3">${escapeHTML(item.category)} • ${escapeHTML(item.brand)}</div>
                  <div class="row g-2 small mb-3">
                    <div class="col-6"><span class="text-muted">Color:</span> <strong>${escapeHTML(item.color)}</strong></div>
                    <div class="col-6"><span class="text-muted">Season:</span> <strong>${escapeHTML(item.season)}</strong></div>
                    <div class="col-6"><span class="text-muted">Occasion:</span> <strong>${escapeHTML(item.occasion)}</strong></div>
                    <div class="col-6"><span class="text-muted">Times Worn:</span> <strong>${item.times_worn}x</strong></div>
                    <div class="col-6"><span class="text-muted">Price:</span> <strong>${item.purchase_price || '-'}</strong></div>
                    <div class="col-6"><span class="text-muted">Cost/Wear:</span> <strong>${item.cost_per_wear ?? '-'}</strong></div>
                  </div>
                  ${item.description ? `<p class="small text-muted mb-3">${escapeHTML(item.description)}</p>` : ''}
                  <div class="d-flex gap-2 flex-wrap">
                    <a href="${item.detail_url}" class="btn btn-primary btn-sm">Full Details</a>
                    <a href="${item.edit_url}" class="btn btn-outline-primary btn-sm">Edit</a>
                    <a href="${item.delete_url}" class="btn btn-danger btn-sm">Delete</a>
                  </div>
                </div>
              </div>
            `;
        })
        .catch(() => {
            bodyEl.innerHTML = '<div class="p-4 text-danger">Unable to load clothing details.</div>';
        });
}

function copyShareLink(urlText) {
    const fullUrl = urlText.startsWith('http') ? urlText : window.location.origin + urlText;
    if (navigator.clipboard) {
        navigator.clipboard.writeText(fullUrl)
            .then(() => showToast('Share link copied to clipboard!'))
            .catch(() => showToast(fullUrl, 'info'));
    } else {
        showToast(fullUrl, 'info');
    }
}

// ============================================================
// CAPSULE ITEM SELECTOR
// ============================================================
function initCapsuleItemSelector() {
    document.querySelectorAll('.capsule-item-card').forEach(card => {
        card.addEventListener('click', function () {
            const itemId = this.dataset.itemId;
            const isSelected = this.classList.contains('selected');

            if (isSelected) {
                this.classList.remove('selected');
                document.getElementById(`capsule-hidden-${itemId}`)?.remove();
            } else {
                this.classList.add('selected');
                const hidden = document.createElement('input');
                hidden.type = 'hidden';
                hidden.name = 'items';
                hidden.value = itemId;
                hidden.id = `capsule-hidden-${itemId}`;
                document.getElementById('capsuleForm')?.appendChild(hidden);
            }
        });
    });
}

// ============================================================
// DELETE CONFIRMATIONS
// ============================================================
function initDeleteConfirmations() {
    document.querySelectorAll('[data-confirm]').forEach(elem => {
        elem.addEventListener('click', function (e) {
            const msg = this.dataset.confirm || 'Are you sure?';
            if (!confirm(msg)) e.preventDefault();
        });
    });
}

// ============================================================
// FAVORITE TOGGLE (AJAX)
// ============================================================
function toggleFavorite(url, button) {
    fetch(url, {
        method: 'GET',
        headers: { 'X-Requested-With': 'XMLHttpRequest' }
    })
    .then(r => r.json())
    .then(data => {
        const icon = button.querySelector('i');
        if (data.is_favorite !== undefined) {
            if (data.is_favorite) {
                icon?.classList.replace('bi-heart', 'bi-heart-fill');
                button.style.color = 'var(--color-danger)';
                showToast('Added to favorites! ❤️');
            } else {
                icon?.classList.replace('bi-heart-fill', 'bi-heart');
                button.style.color = '';
                showToast('Removed from favorites.');
            }
        }
    })
    .catch(() => showToast('Something went wrong', 'error'));
}

// ============================================================
// MARK NOTIFICATION READ
// ============================================================
function markNotificationRead(id) {
    fetch(`/notifications/${id}/read/`, {
        method: 'GET',
        headers: { 'X-CSRFToken': getCsrfToken() }
    }).catch(() => {});
}

// ============================================================
// ANIMATE NUMBERS (DASHBOARD STATS)
// ============================================================
function animateNumbers() {
    document.querySelectorAll('[data-count]').forEach(el => {
        const target = parseInt(el.dataset.count, 10);
        const duration = 1200;
        const step = target / (duration / 16);
        let current = 0;
        const interval = setInterval(() => {
            current = Math.min(current + step, target);
            el.textContent = Math.floor(current).toLocaleString();
            if (current >= target) clearInterval(interval);
        }, 16);
    });
}

// ============================================================
// ANALYTICS CHARTS
// ============================================================
function initChart(canvasId, type, labels, data, options = {}) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return null;

    const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
    const textColor = isDark ? 'rgba(240,232,220,0.7)' : 'rgba(107,87,68,0.8)';
    const gridColor = isDark ? 'rgba(255,255,255,0.05)' : 'rgba(0,0,0,0.04)';

    const defaultOptions = {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
            legend: {
                labels: { color: textColor, font: { family: 'Outfit' } }
            },
            tooltip: {
                backgroundColor: isDark ? '#221a10' : '#fff',
                titleColor: isDark ? '#f0e8dc' : '#2c2015',
                bodyColor: isDark ? '#c8b09a' : '#6b5744',
                borderColor: isDark ? '#3d2e1e' : '#e8e0d4',
                borderWidth: 1,
            }
        },
        scales: type !== 'pie' && type !== 'doughnut' ? {
            x: { ticks: { color: textColor }, grid: { color: gridColor } },
            y: { ticks: { color: textColor }, grid: { color: gridColor } }
        } : {}
    };

    return new Chart(canvas, {
        type,
        data: { labels, datasets: Array.isArray(data) ? data : [data] },
        options: deepMerge(defaultOptions, options)
    });
}

// Colors palette for charts
const CHART_COLORS = [
    '#c17f4a', '#7c5cbf', '#4caf78', '#e55555', '#f0a040',
    '#4ba9d4', '#e8a87c', '#a06535', '#9b8b7a', '#6b5744'
];

// ============================================================
// UTILITY FUNCTIONS
// ============================================================
function getCsrfToken() {
    return document.querySelector('[name=csrfmiddlewaretoken]')?.value ||
           document.cookie.split('; ').find(r => r.startsWith('csrftoken='))?.split('=')[1] || '';
}

function escapeHTML(str) {
    return str.replace(/[&<>"']/g, m => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    })[m]);
}

function deepMerge(target, source) {
    const result = { ...target };
    for (const key of Object.keys(source)) {
        if (source[key] && typeof source[key] === 'object' && !Array.isArray(source[key])) {
            result[key] = deepMerge(target[key] || {}, source[key]);
        } else {
            result[key] = source[key];
        }
    }
    return result;
}

// Add typing dot CSS
const style = document.createElement('style');
style.textContent = `
.typing-dot {
    width: 8px; height: 8px;
    border-radius: 50%;
    background: var(--color-text-muted);
    animation: typingBounce 1s infinite;
}
@keyframes typingBounce {
    0%, 80%, 100% { transform: translateY(0); }
    40% { transform: translateY(-8px); }
}
.item-selector-card {
    cursor: pointer;
    border: 2px solid transparent;
    transition: all 0.2s ease;
    border-radius: 12px;
    overflow: hidden;
}
.item-selector-card:hover { border-color: var(--color-primary-light); }
.item-selector-card.selected {
    border-color: var(--color-primary);
    box-shadow: 0 0 0 4px rgba(193,127,74,0.15);
}
.item-selector-card.selected::after {
    content: '✓';
    position: absolute;
    top: 8px; right: 8px;
    width: 24px; height: 24px;
    background: var(--color-primary);
    color: white;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 12px;
    font-weight: bold;
}
.capsule-item-card {
    cursor: pointer;
    border: 2px solid transparent;
    transition: all 0.2s ease;
    border-radius: 12px;
    overflow: hidden;
}
.capsule-item-card.selected { border-color: var(--color-secondary); }
`;
document.head.appendChild(style);

// Initialize chat on AI page
const chatInput = document.getElementById('ai_chat_input');
if (chatInput) {
    chatInput.addEventListener('keydown', e => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendChatMessage();
        }
    });
    // Send button
    document.getElementById('chatSendBtn')?.addEventListener('click', sendChatMessage);
}

// Initialize theme from localStorage immediately (before DOMContentLoaded)
(function () {
    const saved = localStorage.getItem('outfit-theme');
    if (saved) document.documentElement.setAttribute('data-theme', saved);
})();
