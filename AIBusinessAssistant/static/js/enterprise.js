/* =====================================================================
   ENTERPRISE JS v1.0
   Shared utilities used across the entire app.
   Load this once, after jQuery/Chart.js and after body parse.
   ===================================================================== */
(function (window) {
    'use strict';

    /* ------------------------------------------------------------
       1. THEME (single source of truth)
       ------------------------------------------------------------ */
    const Theme = {
        STORAGE_KEY: 'appTheme',

        init() {
            const saved = localStorage.getItem(this.STORAGE_KEY) || 'light';
            this.apply(saved, /* setIcon */ true);
        },

        apply(theme, setIcon = true) {
            const html = document.documentElement;
            if (theme === 'dark') {
                html.classList.add('dark-mode');
            } else {
                html.classList.remove('dark-mode');
            }

            if (setIcon) {
                const icon = document.getElementById('themeIcon');
                if (icon) {
                    // Use text glyphs so the toggle remains visible even when an icon subset is loaded.
                    icon.textContent = theme === 'dark' ? '☀' : '☾';
                    icon.setAttribute('aria-label', theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode');
                }
            }
        },

        toggle() {
            const isDark = document.documentElement.classList.contains('dark-mode');
            const next = isDark ? 'light' : 'dark';
            localStorage.setItem(this.STORAGE_KEY, next);
            this.apply(next);
        }
    };

    /* ------------------------------------------------------------
       2. CSRF
       ------------------------------------------------------------ */
    function getCsrfToken() {
        const el = document.querySelector('[name=csrfmiddlewaretoken]');
        if (el && el.value) return el.value;
        // cookie fallback
        const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
        return match ? decodeURIComponent(match[1]) : '';
    }

    /* ------------------------------------------------------------
       3. FETCH WRAPPER
       ------------------------------------------------------------ */
    function apiFetch(url, options = {}) {
        const opts = Object.assign(
            {
                credentials: 'same-origin',
                headers: {
                    'X-Requested-With': 'XMLHttpRequest',
                    'X-CSRFToken': getCsrfToken()
                }
            },
            options
        );

        if (opts.body && typeof opts.body === 'object' && !(opts.body instanceof FormData)) {
            opts.headers['Content-Type'] = 'application/json';
            opts.body = JSON.stringify(opts.body);
        }

        return fetch(url, opts).then((res) => {
            if (!res.ok) {
                return res.text().then((text) => {
                    throw new Error(text || `Request failed: ${res.status}`);
                });
            }
            const ct = res.headers.get('content-type') || '';
            return ct.includes('application/json') ? res.json() : res.text();
        });
    }

    /* ------------------------------------------------------------
       4. TOAST
       ------------------------------------------------------------ */
    function toast(message, type = 'info', timeout = 4000) {
        let stack = document.querySelector('.toast-stack');
        if (!stack) {
            stack = document.createElement('div');
            stack.className = 'toast-stack';
            document.body.appendChild(stack);
        }

        const icons = {
            success: 'fa-check-circle',
            error: 'fa-times-circle',
            danger: 'fa-times-circle',
            warning: 'fa-exclamation-triangle',
            info: 'fa-info-circle',
            debug: 'fa-bug'
        };

        const item = document.createElement('div');
        item.className = `toast-item toast-${type}`;
        item.innerHTML = `
            <div class="toast-icon"><i class="fas ${icons[type] || icons.info}"></i></div>
            <div class="toast-body">
                <div class="toast-title">${type.charAt(0).toUpperCase() + type.slice(1)}</div>
                <div class="toast-text"></div>
            </div>
            <button type="button" class="toast-close" aria-label="Dismiss"><i class="fas fa-times"></i></button>
            <div class="toast-progress"></div>
        `;
        item.querySelector('.toast-text').textContent = message;

        const progress = item.querySelector('.toast-progress');
        if (progress) progress.style.animationDuration = timeout + 'ms';

        const remove = () => {
            item.style.opacity = '0';
            item.style.transform = 'translateX(30px)';
            setTimeout(() => item.remove(), 200);
        };

        item.querySelector('.toast-close').addEventListener('click', remove);

        let timer = setTimeout(remove, timeout);
        item.addEventListener('mouseenter', () => {
            clearTimeout(timer);
            if (progress) progress.style.animationPlayState = 'paused';
        });
        item.addEventListener('mouseleave', () => {
            timer = setTimeout(remove, timeout);
            if (progress) progress.style.animationPlayState = 'running';
        });

        stack.appendChild(item);
        return item;
    }

    /* ------------------------------------------------------------
       5. CONFIRM DIALOG (Promise-based, replaces confirm())
       ------------------------------------------------------------ */
    function confirmDialog(opts = {}) {
        const {
            title = 'Are you sure?',
            message = '',
            confirmText = 'Yes, continue',
            cancelText = 'Cancel',
            variant = 'danger'
        } = opts;

        return new Promise((resolve) => {
            const overlay = document.createElement('div');
            overlay.style.cssText = `
                position: fixed; inset: 0; z-index: 3000;
                background: rgba(15,23,42,0.55); backdrop-filter: blur(4px);
                display: flex; align-items: center; justify-content: center;
                padding: 20px; animation: fadeUp .2s ease;
            `;

            overlay.innerHTML = `
                <div style="
                    width: 100%; max-width: 420px; background: var(--bg-card);
                    border-radius: 20px; padding: 28px;
                    box-shadow: var(--shadow-lg); text-align: center;
                ">
                    <div style="
                        width: 64px; height: 64px; border-radius: 18px;
                        margin: 0 auto 18px;
                        background: ${variant === 'danger' ? 'rgba(239,68,68,0.12)' : 'rgba(99,102,241,0.12)'};
                        color: ${variant === 'danger' ? 'var(--danger)' : 'var(--primary)'};
                        display: flex; align-items: center; justify-content: center;
                        font-size: 26px;
                    ">
                        <i class="fas fa-${variant === 'danger' ? 'exclamation-triangle' : 'question-circle'}"></i>
                    </div>
                    <h3 style="margin: 0 0 8px; font-weight: 800; color: var(--text-main); font-size: 20px;">${title}</h3>
                    <p style="margin: 0 0 24px; color: var(--text-muted); line-height: 1.6;">${message}</p>
                    <div style="display: flex; gap: 10px;">
                        <button class="btn btn-light" data-action="cancel" style="flex:1;">${cancelText}</button>
                        <button class="btn btn-${variant}" data-action="confirm" style="flex:1;">${confirmText}</button>
                    </div>
                </div>
            `;

            const close = (result) => {
                overlay.remove();
                resolve(result);
            };

            overlay.addEventListener('click', (e) => {
                if (e.target === overlay) close(false);
            });
            overlay.querySelector('[data-action="cancel"]').addEventListener('click', () => close(false));
            overlay.querySelector('[data-action="confirm"]').addEventListener('click', () => close(true));

            document.body.appendChild(overlay);
        });
    }

    /* ------------------------------------------------------------
       6. COUNTER ANIMATION
       ------------------------------------------------------------ */
    function animateCounter(el, opts = {}) {
        if (!el) return;
        const target = parseFloat(el.dataset.target || el.textContent.replace(/[^0-9.-]/g, '') || 0);
        const isCurrency = el.dataset.currency === 'true' || /gh¢|₵/i.test(el.textContent);
        const prefix = isCurrency ? 'GH¢' : '';
        const duration = opts.duration || 900;
        const start = performance.now();

        const tick = (now) => {
            const progress = Math.min((now - start) / duration, 1);
            const eased = 1 - Math.pow(1 - progress, 3);
            const value = target * eased;
            el.textContent = isCurrency ? prefix + value.toFixed(2) : Math.round(value);
            if (progress < 1) requestAnimationFrame(tick);
        };
        requestAnimationFrame(tick);
    }

    /* ------------------------------------------------------------
       7. DEBOUNCE
       ------------------------------------------------------------ */
    function debounce(fn, wait = 200) {
        let timer;
        return function (...args) {
            clearTimeout(timer);
            timer = setTimeout(() => fn.apply(this, args), wait);
        };
    }

    /* ------------------------------------------------------------
       8. SIDEBAR TOGGLE (mobile + collapse)
       ------------------------------------------------------------ */
    function initSidebar() {
        const overlay = document.getElementById('sidebarOverlay');
        if (overlay) {
            overlay.addEventListener('click', () => {
                document.body.classList.remove('sidebar-open');
            });
        }

        document.querySelectorAll('[data-widget="pushmenu"]').forEach((btn) => {
            btn.addEventListener('click', (e) => {
                e.preventDefault();
                const isMobile = window.innerWidth <= 991;
                if (isMobile) {
                    document.body.classList.toggle('sidebar-open');
                } else {
                    document.body.classList.toggle('sidebar-collapse');
                }
            });
        });
    }

    /* ------------------------------------------------------------
       9. DRAWER HELPER (for staff / category / sale drawers)
       ------------------------------------------------------------ */
    function openDrawer(selector) {
        const drawer = document.querySelector(selector);
        if (!drawer) return;
        drawer.classList.add('show');
        const overlay = document.querySelector(drawer.dataset.overlay || '.erp-drawer-overlay');
        if (overlay) overlay.classList.add('show');
        document.body.style.overflow = 'hidden';
    }

    function closeDrawer(selector) {
        const drawer = document.querySelector(selector);
        if (!drawer) return;
        drawer.classList.remove('show');
        const overlay = document.querySelector(drawer.dataset.overlay || '.erp-drawer-overlay');
        if (overlay) overlay.classList.remove('show');
        document.body.style.overflow = '';
    }

    /* ------------------------------------------------------------
       10. BOOT
       ------------------------------------------------------------ */
    document.addEventListener('DOMContentLoaded', function () {
        Theme.init();
        initSidebar();

        const toggle = document.getElementById('themeToggle');
        if (toggle) toggle.addEventListener('click', () => Theme.toggle());

        // animate any KPI that declared data-target
        document.querySelectorAll('[data-target]').forEach(animateCounter);

        // auto-bind auto-dismissing toasts from _alerts.html
        document.querySelectorAll('.toast-item[data-autodismiss]').forEach((toastEl) => {
            const ms = parseInt(toastEl.dataset.autodismiss, 10) || 6000;
            const progress = toastEl.querySelector('.toast-progress');
            if (progress) progress.style.animationDuration = ms + 'ms';

            const closeBtn = toastEl.querySelector('.toast-close');
            const remove = () => {
                toastEl.style.opacity = '0';
                toastEl.style.transform = 'translateX(30px)';
                setTimeout(() => toastEl.remove(), 200);
            };
            if (closeBtn) closeBtn.addEventListener('click', remove);

            let timer = setTimeout(remove, ms);
            toastEl.addEventListener('mouseenter', () => {
                clearTimeout(timer);
                if (progress) progress.style.animationPlayState = 'paused';
            });
            toastEl.addEventListener('mouseleave', () => {
                timer = setTimeout(remove, ms);
                if (progress) progress.style.animationPlayState = 'running';
            });
        });
    });

    /* ------------------------------------------------------------
       EXPORTS
       ------------------------------------------------------------ */
    window.Enterprise = {
        Theme,
        getCsrfToken,
        apiFetch,
        toast,
        confirm: confirmDialog,
        animateCounter,
        debounce,
        openDrawer,
        closeDrawer
    };
    // legacy conveniences
    window.showToast = toast;

})(window);