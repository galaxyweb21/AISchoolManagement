/* Shared helpers for the multi-step wizards (booking + event). */
window.WZ = (() => {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const T = window.T || (k => k);
  const csrf = () => $('#csrfForm [name=csrfmiddlewaretoken]').value;
  const fmt = n => 'GH₵ ' + Number(n || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };
  const row = (label, value, strong) => { const r = el('div', 'sum-row' + (strong ? ' strong' : '')); r.append(el('span', '', label), el('b', '', value)); return r; };
  const getJSON = async (url, params) => { const r = await fetch(url + '?' + new URLSearchParams(params), { headers: { 'X-Requested-With': 'XMLHttpRequest' } }); return [r.ok, await r.json().catch(() => ({ message: 'Error' }))]; };
  const postJSON = async (url, body) => { const r = await fetch(url, { method: 'POST', headers: { 'X-CSRFToken': csrf(), 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' }, body: JSON.stringify(body) }); return [r.ok, await r.json().catch(() => ({ ok: false, message: 'Unexpected error' }))]; };
  const debounce = (fn, ms = 350) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };

  /* step engine: validators[n]() returns '' (ok) or an error message; onEnter[n]() runs when a step opens */
  function stepper(root, { validators = {}, onEnter = {}, last = 4, onConfirm }) {
    const steps = $$('.wz-step', root), dots = $$('.wz-steps li', root), back = $('#btnBack'), next = $('#btnNext'), confirm = $('#btnConfirm');
    let n = 1;
    const go = k => {
      n = k; steps.forEach(s => s.hidden = +s.dataset.step !== k); dots.forEach(d => { const i = +d.dataset.step; d.classList.toggle('active', i === k); d.classList.toggle('done', i < k); });
      back.hidden = k === 1; next.hidden = k === last; confirm.hidden = k !== last; if (onEnter[k]) onEnter[k]();
      root.scrollIntoView({ behavior: 'smooth', block: 'start' });
    };
    next.addEventListener('click', () => { const err = validators[n] ? validators[n]() : ''; if (err) return toast(err, 'warning'); go(n + 1); });
    back.addEventListener('click', () => go(n - 1));
    confirm.addEventListener('click', async () => { confirm.disabled = true; try { await onConfirm(); } finally { confirm.disabled = false; } });
    dots.forEach(d => d.addEventListener('click', () => { const k = +d.dataset.step; if (k < n) go(k); }));
    return { go, get step() { return n; } };
  }
  return { $, $$, T, fmt, el, row, getJSON, postJSON, debounce, stepper };
})();
