(() => {
  const I18N = JSON.parse((document.getElementById('i18n-data') || {}).textContent || '{}'), T = k => I18N[k] || k;
  window.T = T;
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const csrf = () => ($('#csrfForm [name=csrfmiddlewaretoken]') || {}).value;
  const XHR = { 'X-Requested-With': 'XMLHttpRequest' };

  // theme + sidebar
  $('#themeToggle')?.addEventListener('click', () => {
    const t = document.documentElement.dataset.bsTheme === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.bsTheme = t; localStorage.setItem('theme', t);
    if (window.Chart) Chart.defaults.color = t === 'dark' ? '#94a3b8' : '#64748b';
  });
  $('#sidebarToggle')?.addEventListener('click', () => document.body.classList.toggle('sidebar-open'));

  // toasts
  window.toast = (msg, type = 'success') => {
    const el = document.createElement('div');
    el.className = `toast align-items-center text-bg-${type} border-0`;
    el.innerHTML = '<div class="d-flex"><div class="toast-body"></div><button class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button></div>';
    $('.toast-body', el).textContent = msg; $('#toasts').appendChild(el);
    new bootstrap.Toast(el, { delay: 4200 }).show(); el.addEventListener('hidden.bs.toast', () => el.remove());
  };
  $$('#djMessages span').forEach(m => toast(m.textContent, m.dataset.level === 'error' ? 'danger' : (m.dataset.level || 'success')));

  // count-up
  const countUp = el => {
    const target = parseFloat(el.dataset.count); if (isNaN(target)) return;
    const dec = (el.dataset.count.split('.')[1] || '').length, t0 = performance.now(), dur = 900;
    const tick = now => { const p = Math.min((now - t0) / dur, 1), v = target * (1 - Math.pow(1 - p, 3));
      el.textContent = v.toLocaleString(undefined, { minimumFractionDigits: dec, maximumFractionDigits: dec }); if (p < 1) requestAnimationFrame(tick); };
    requestAnimationFrame(tick);
  };
  $$('[data-count]').forEach(countUp);

  // modal forms
  const modalEl = $('#formModal'), content = $('#modalContent'), modal = modalEl ? new bootstrap.Modal(modalEl) : null;
  async function openModal(url) {
    content.innerHTML = '<div class="p-5 text-center"><div class="spinner-border text-primary"></div></div>'; modal.show();
    const r = await fetch(url, { headers: XHR });
    content.innerHTML = r.ok ? await r.text() : (r.status === 403 ? '<div class="p-5 text-center"><div class="display-5">🔒</div><h5 class="mt-2">Not allowed</h5><p class="text-muted mb-3">Your role can\'t do this. Ask an administrator for access.</p><button class="btn btn-soft" data-bs-dismiss="modal">Close</button></div>' : '<div class="p-4 text-danger">' + T('Could not load this form.') + '</div>');
    initPw(content); initFormLogic(content);
    $('input:not([type=hidden]):not([type=radio]),select,textarea', content)?.focus();
  }
  function after(d) {
    if (d.redirect) return (location.href = d.redirect);
    if (d.reload || !$('#table-wrap')) return setTimeout(() => location.reload(), 500);
    refresh(location.pathname + location.search);
  }
  document.addEventListener('click', async e => {
    const m = e.target.closest('[data-modal-url]');
    if (m) { e.preventDefault(); return openModal(m.dataset.modalUrl); }
    const p = e.target.closest('[data-post]');
    if (p) {
      e.preventDefault(); if (p.dataset.confirm && !confirm(p.dataset.confirm)) return;
      p.disabled = true;
      let body;
      if (p.dataset.amountInput) body = new URLSearchParams({ amount: ($(p.dataset.amountInput) || {}).value || '' });
      if (p.dataset.fieldInput) { const [k, sel] = p.dataset.fieldInput.split(':'); body = new URLSearchParams({ [k]: ($(sel) || {}).value || '' }); }
      const r = await fetch(p.dataset.post, { method: 'POST', headers: { ...XHR, 'X-CSRFToken': csrf() }, body });
      const d = await r.json().catch(() => ({ ok: false, message: 'Unexpected error' }));
      toast(d.message, d.ok ? 'success' : 'danger'); p.disabled = false; if (d.ok) after(d);
    }
    const pg = e.target.closest('#table-wrap .page-link[href]');
    if (pg) { e.preventDefault(); refresh(pg.getAttribute('href')); }
  });
  document.addEventListener('submit', async e => {
    const f = e.target.closest('#modalContent form'); if (!f) return; e.preventDefault();
    const btn = $('[type=submit]', f), label = btn.innerHTML; btn.disabled = true; btn.innerHTML = '<span class="spinner-border spinner-border-sm"></span> ' + T('Saving…');
    const r = await fetch(f.getAttribute('action'), { method: 'POST', body: new FormData(f), headers: XHR });
    if ((r.headers.get('content-type') || '').includes('json')) {
      const d = await r.json();
      if (d.ok) { modal.hide(); toast(d.message); after(d); } else { toast(d.message, 'danger'); btn.disabled = false; btn.innerHTML = label; }
    } else { content.innerHTML = await r.text(); initPw(content); initFormLogic(content); }
  });

  // ---- password UX: strength meter, match check, show/hide, generator ----
  const LABELS = ['Too weak', 'Weak', 'Fair', 'Good', 'Strong'].map(T), COLORS = ['#f43f5e', '#f97316', '#f59e0b', '#22c55e', '#10b981'];
  const rules = p => ({ len: p.length >= 8, case: /[a-z]/.test(p) && /[A-Z]/.test(p), num: /\d/.test(p), sym: /[^A-Za-z0-9]/.test(p) });
  function score(p) {
    if (!p) return -1; const r = rules(p); let s = Object.values(r).filter(Boolean).length - 1; if (p.length >= 12) s++;
    if (/(password|qwerty|1234|admin|letmein|akwaaba)/i.test(p) || /(.)\1{2,}/.test(p)) s = Math.min(s, 1);
    if (!r.len) s = Math.min(s, 1); return Math.max(0, Math.min(4, s));
  }
  window.initPw = (root = document) => {
    $$('input[data-strength]', root).forEach(inp => {
      if (inp._pw) return; inp._pw = true;
      const m = document.createElement('div'); m.className = 'pw-meter'; m.hidden = true;
      m.innerHTML = '<div class="pw-bars"><i></i><i></i><i></i><i></i></div><div class="pw-label small"></div><ul class="pw-rules small"><li data-r="len">' + T('8+ characters') + '</li><li data-r="case">' + T('Upper & lowercase') + '</li><li data-r="num">' + T('A number') + '</li><li data-r="sym">' + T('A symbol') + '</li></ul>';
      inp.closest('.input-group').after(m);
      const upd = () => { const p = inp.value, s = score(p); m.hidden = !p; m.dataset.s = s; const lab = $('.pw-label', m); lab.textContent = s >= 0 ? LABELS[s] : ''; lab.style.color = COLORS[Math.max(s, 0)];
        const r = rules(p); $$('li', m).forEach(li => li.classList.toggle('ok', r[li.dataset.r])); };
      inp.addEventListener('input', upd); upd();
    });
    $$('input[data-match]', root).forEach(inp => {
      if (inp._m) return; inp._m = true; const t = $(inp.dataset.match, inp.form); if (!t) return;
      const chk = () => { if (!inp.value) return inp.classList.remove('is-valid', 'is-invalid'); const ok = inp.value === t.value; inp.classList.toggle('is-valid', ok); inp.classList.toggle('is-invalid', !ok); };
      inp.addEventListener('input', chk); t.addEventListener('input', chk);
    });
  };
  const genPw = () => { const set = ['abcdefghijkmnpqrstuvwxyz', 'ABCDEFGHJKLMNPQRSTUVWXYZ', '23456789', '!@#$%&*?']; const all = set.join(''); const rnd = n => crypto.getRandomValues(new Uint32Array(1))[0] % n;
    const out = set.map(s => s[rnd(s.length)]); while (out.length < 14) out.push(all[rnd(all.length)]); for (let i = out.length - 1; i > 0; i--) { const j = rnd(i + 1); [out[i], out[j]] = [out[j], out[i]]; } return out.join(''); };
  document.addEventListener('click', e => {
    const t = e.target.closest('[data-toggle-pw]');
    if (t) { const i = t.closest('.input-group').querySelector('input'), show = i.type === 'password'; i.type = show ? 'text' : 'password'; t.firstElementChild.className = 'bi bi-eye' + (show ? '-slash' : ''); }
    const g = e.target.closest('[data-gen-pw]');
    if (g) { const pw = genPw(), first = g.closest('.input-group').querySelector('input'), conf = $('input[data-match]', first.form);
      [first, conf].forEach(i => { if (i) { i.value = pw; i.type = 'text'; i.dispatchEvent(new Event('input', { bubbles: true })); } });
      navigator.clipboard?.writeText(pw).catch(() => {}); toast('Strong password generated – copied to your clipboard.'); }
  });
  initPw();
  // live validation feedback on blur
  document.addEventListener('focusout', e => { const el = e.target; if (!el.matches || !el.closest('.adv-form') || !el.matches('input:not([type=radio]):not([type=checkbox]):not([type=hidden]),select,textarea') || el.hasAttribute('data-match')) return;
    if (el.required || el.value) { const ok = el.checkValidity(); el.classList.toggle('is-invalid', !ok); el.classList.toggle('is-valid', ok && !!el.value); } });

  // ---- show the mobile-money number only when a mobile money method is chosen
  window.initFormLogic = (root = document) => {
    const m = $('select[name=method]', root), ph = $('input[name=payer_phone]', root); if (!m || !ph || m._logic) return; m._logic = true;
    const box = ph.closest('[class*=col-]'), sync = () => { box.classList.toggle('d-none', !m.value.startsWith('momo')); };
    m.addEventListener('change', sync); sync();
  };

  // auto-filter (debounced, no page reload)
  async function refresh(url) {
    const wrap = $('#table-wrap'); if (!wrap) return; wrap.classList.add('loading');
    const r = await fetch(url, { headers: XHR }); wrap.innerHTML = await r.text(); wrap.classList.remove('loading');
    history.replaceState(null, '', url);
    $$('#export-link').forEach(a => a.href = url.split('?')[0] + (url.includes('?') ? url.slice(url.indexOf('?')) + '&' : '?') + 'export=csv');
  }
  const ff = $('#filterForm');
  if (ff) {
    let t; const go = () => { const q = new URLSearchParams(new FormData(ff)); [...q.keys()].forEach(k => !q.get(k) && q.delete(k));
      refresh(location.pathname + (q.toString() ? '?' + q : '')); };
    ff.addEventListener('input', e => { clearTimeout(t); t = setTimeout(go, e.target.matches('input[type=search]') ? 280 : 0); });
    ff.addEventListener('submit', e => { e.preventDefault(); go(); });
    $('#filterReset')?.addEventListener('click', () => { ff.reset(); $$('select,input', ff).forEach(i => i.value = ''); go(); });
  }
  $$('[data-autosubmit]').forEach(s => s.addEventListener('change', () => s.form.submit()));

  // charts
  if (window.Chart) {
    Chart.defaults.font.family = 'Inter, system-ui, sans-serif'; Chart.defaults.color = document.documentElement.dataset.bsTheme === 'dark' ? '#94a3b8' : '#64748b';
    Chart.defaults.plugins.legend.labels.usePointStyle = true; Chart.defaults.maintainAspectRatio = false;
    Chart.defaults.animation.duration = 1100; Chart.defaults.animation.easing = 'easeOutQuart';
  }
  window.PALETTE = ['#4f46e5', '#06b6d4', '#f59e0b', '#10b981', '#f43f5e', '#8b5cf6', '#64748b', '#0ea5e9'];
  window.mkChart = (id, cfg) => { const c = document.getElementById(id); return c ? new Chart(c, cfg) : null; };
  window.grad = (id, a = 'rgba(79,70,229,.35)', b = 'rgba(79,70,229,0)') => { const c = document.getElementById(id).getContext('2d'); const g = c.createLinearGradient(0, 0, 0, 300); g.addColorStop(0, a); g.addColorStop(1, b); return g; };

  // AI concierge
  const log = $('#chatLog'), hist = [];
  const bubble = (t, who) => { const b = document.createElement('div'); b.className = 'bubble ' + who; b.textContent = t; log.appendChild(b); log.scrollTop = log.scrollHeight; return b; };
  if (log) {
    bubble("Hi, I'm Akwaaba. Ask me about occupancy, arrivals, revenue, stock, housekeeping or events.", 'ai');
    $('#chatForm').addEventListener('submit', async e => {
      e.preventDefault(); const i = $('#chatInput'), q = i.value.trim(); if (!q) return; i.value = ''; bubble(q, 'me');
      const t = document.createElement('div'); t.className = 'bubble ai typing'; t.innerHTML = '<span></span><span></span><span></span>'; log.appendChild(t); log.scrollTop = log.scrollHeight;
      const r = await fetch(e.target.dataset.url, { method: 'POST', headers: { 'X-CSRFToken': csrf(), 'Content-Type': 'application/json' }, body: JSON.stringify({ message: q, history: hist }) });
      const d = await r.json().catch(() => ({ answer: 'Something went wrong.' })); t.remove(); const a = d.answer || d.message || 'No answer.';
      bubble(a, 'ai'); hist.push({ role: 'user', content: q }, { role: 'assistant', content: a });
    });
    $$('[data-ask]').forEach(b => b.addEventListener('click', () => { $('#chatInput').value = b.dataset.ask; $('#chatForm').requestSubmit(); }));
  }

  // ---- notifications bell: poll every minute (this also runs the server-side check-out watcher + email retries)
  const bell = $('#notifBell');
  if (bell) {
    let last = parseInt(sessionStorage.getItem('akw_last_notif') || '-1', 10);
    const badge = $('#notifBadge'), list = $('#notifList');
    const paint = d => {
      badge.textContent = d.unread; badge.hidden = !d.unread; list.textContent = '';
      if (!d.items.length) { const e = document.createElement('div'); e.className = 'p-4 text-center text-muted small'; e.textContent = T('Nothing here yet.'); list.appendChild(e); }
      d.items.forEach(n => {
        const a = document.createElement('a'); a.className = 'notif-item ' + (n.read ? '' : 'unread'); a.href = '/notifications/open/' + n.id + '/';
        const dot = document.createElement('span'); dot.className = 'nd nd-' + n.level;
        const box = document.createElement('div'); const t = document.createElement('div'); t.className = 'nt'; t.textContent = n.title;
        const b = document.createElement('div'); b.className = 'nb'; b.textContent = n.body; const w = document.createElement('small'); w.className = 'text-muted'; w.textContent = n.when;
        box.append(t, b, w); a.append(dot, box); list.appendChild(a);
      });
    };
    const poll = async () => {
      try {
        const r = await fetch(bell.dataset.feed, { headers: XHR }); if (!r.ok) return; const d = await r.json(); paint(d);
        if (last >= 0) d.items.filter(n => n.id > last && !n.read).slice(0, 3).forEach(n => toast(n.title + (n.body ? ' – ' + n.body : ''), n.level === 'danger' ? 'danger' : n.level === 'warning' ? 'warning' : 'info'));
        last = Math.max(last, d.latest); sessionStorage.setItem('akw_last_notif', last);
      } catch (e) { /* offline: stay silent */ }
    };
    $('#notifBtn').addEventListener('show.bs.dropdown', poll);
    $('#notifReadAll').addEventListener('click', async () => { await fetch(bell.dataset.read, { method: 'POST', headers: { ...XHR, 'X-CSRFToken': csrf() } }); poll(); });
    poll(); setInterval(poll, 60000);
  }
})();
