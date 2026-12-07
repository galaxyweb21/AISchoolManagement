(() => {
  const root = document.getElementById('pos'); if (!root) return;
  const T = window.T || (k => k);
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const csrf = () => $('#csrfForm [name=csrfmiddlewaretoken]').value;
  const fmt = n => 'GH₵ ' + n.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const KEY = 'akwaaba_cart_v1', VIEW = 'akwaaba_menu_view';
  const cards = $$('.menu-card'), grid = $('#menuGrid'), menu = {};
  cards.forEach(c => menu[c.dataset.id] = { id: c.dataset.id, name: c.dataset.name, price: parseFloat(c.dataset.price), emoji: c.dataset.emoji, card: c });
  const roomGuest = JSON.parse(($('#room-guest') || {}).textContent || '{}');

  // ---- cart (kept in localStorage so a refresh never loses an order in progress)
  let cart = {}; try { cart = JSON.parse(localStorage.getItem(KEY) || '{}'); } catch (e) { cart = {}; }
  Object.keys(cart).forEach(id => { if (!menu[id] || !(cart[id] > 0)) delete cart[id]; });
  const save = () => localStorage.setItem(KEY, JSON.stringify(cart));
  const add = (id, d = 1) => { const q = (cart[id] || 0) + d; if (q <= 0) delete cart[id]; else cart[id] = Math.min(q, 50); save(); render(); };

  function render() {
    const lines = $('#cartLines'); lines.textContent = '';
    let total = 0, count = 0;
    Object.entries(cart).forEach(([id, qty]) => {
      const m = menu[id], line = document.createElement('div'); line.className = 'cart-line'; total += m.price * qty; count += qty;
      const art = document.createElement('span'); art.className = 'cl-art'; art.textContent = m.emoji;
      const info = document.createElement('div'); info.className = 'cl-info';
      const nm = document.createElement('div'); nm.className = 'cl-name'; nm.textContent = m.name;
      const pr = document.createElement('small'); pr.className = 'text-muted'; pr.textContent = fmt(m.price);
      info.append(nm, pr);
      const st = document.createElement('div'); st.className = 'stepper';
      const mk = (txt, d) => { const b = document.createElement('button'); b.type = 'button'; b.textContent = txt; b.addEventListener('click', () => add(id, d)); return b; };
      const q = document.createElement('span'); q.textContent = qty; st.append(mk('−', -1), q, mk('+', 1));
      const lt = document.createElement('div'); lt.className = 'cl-total'; lt.textContent = fmt(m.price * qty);
      const rm = document.createElement('button'); rm.type = 'button'; rm.className = 'cl-remove'; rm.innerHTML = '<i class="bi bi-x-lg"></i>'; rm.addEventListener('click', () => add(id, -qty));
      line.append(art, info, st, lt, rm); lines.appendChild(line);
    });
    $('#cartEmpty').hidden = count > 0; $('#subtotal').textContent = fmt(total); $('#cartCount').textContent = count; $('#placeOrder').disabled = count === 0;
    cards.forEach(c => { const q = cart[c.dataset.id] || 0, b = $('.qty-badge', c); b.hidden = !q; b.textContent = q; c.classList.toggle('in-cart', q > 0); });
  }
  cards.forEach(c => c.addEventListener('click', e => { add(c.dataset.id, 1); if (c.animate) c.animate([{ transform: 'scale(1)' }, { transform: 'scale(.96)' }, { transform: 'scale(1)' }], { duration: 240, easing: 'ease-out' }); }));
  $('#clearCart').addEventListener('click', () => { cart = {}; save(); render(); });

  // ---- filter / sort / view
  const st = { cat: '', q: '', veg: false, sort: 'pop' };
  const SORTS = { pop: (a, b) => b.dataset.sold - a.dataset.sold, name: (a, b) => a.dataset.name.localeCompare(b.dataset.name),
                  'price-asc': (a, b) => a.dataset.price - b.dataset.price, 'price-desc': (a, b) => b.dataset.price - a.dataset.price };
  function apply() {
    let shown = 0;
    cards.forEach(c => { const ok = (!st.cat || c.dataset.cat === st.cat) && (!st.q || c.dataset.search.includes(st.q)) && (!st.veg || c.dataset.veg === '1'); c.hidden = !ok; if (ok) shown++; });
    [...cards].sort(SORTS[st.sort]).forEach(c => grid.appendChild(c));
    $('#noMatch').classList.toggle('d-none', shown > 0 || cards.length === 0);
  }
  $('#menuSearch').addEventListener('input', e => { st.q = e.target.value.trim().toLowerCase(); apply(); });
  $('#menuSort').addEventListener('change', e => { st.sort = e.target.value; apply(); });
  $('#vegOnly').addEventListener('change', e => { st.veg = e.target.checked; apply(); });
  $$('.chip').forEach(ch => ch.addEventListener('click', () => { $$('.chip').forEach(x => x.classList.remove('active')); ch.classList.add('active'); st.cat = ch.dataset.cat; apply(); }));
  const setView = v => { grid.className = 'menu-grid view-' + v; $$('.view-btn').forEach(b => b.classList.toggle('active', b.dataset.view === v)); localStorage.setItem(VIEW, v); };
  $$('.view-btn').forEach(b => b.addEventListener('click', () => setView(b.dataset.view)));
  setView(localStorage.getItem(VIEW) === 'list' ? 'list' : 'grid');
  document.addEventListener('keydown', e => { if (e.key === '/' && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) { e.preventDefault(); $('#menuSearch').focus(); } });

  // ---- order type drives which selectors are shown
  const otype = () => ($('input[name=otype]:checked') || {}).value;
  const syncType = () => { $('#tableWrap').classList.toggle('d-none', otype() !== 'dine_in'); $('#roomWrap').classList.toggle('d-none', otype() !== 'room_service'); };
  $$('input[name=otype]').forEach(r => r.addEventListener('change', syncType)); syncType();
  $('#roomSel').addEventListener('change', e => { const g = roomGuest[e.target.value]; if (g) $('#guestSel').value = g.id; });

  // ---- settlement: put it on the stay's final bill, or pay now (cash / mobile money / POS / online)
  const settle = () => ($('input[name=settle]:checked') || {}).value;
  const syncSettle = () => {
    const has = !!($('#guestSel').value), folio = $('#st_folio'), now = $('#st_now');
    folio.disabled = !has; if (!has) now.checked = true; else if (!settle()) folio.checked = true;
    $('#nowBox').classList.toggle('d-none', settle() !== 'pay_now'); const m = $('#payMethod').value;
    $('#payPhoneBox').classList.toggle('d-none', !(settle() === 'pay_now' && m.startsWith('momo')));
    $('#payRefBox').classList.toggle('d-none', !(settle() === 'pay_now' && m !== 'cash' && m !== 'paystack' && !m.startsWith('momo') || (settle() === 'pay_now' && m.startsWith('momo'))));
    $('#settleHint').textContent = !has ? T('Walk-in orders are paid now.') : settle() === 'folio' ? T('Settled with the final bill before check-out.') : (m === 'paystack' ? T('You will be taken to the secure online payment page after confirming.') : '');
  };
  $$('input[name=settle]').forEach(r => r.addEventListener('change', syncSettle)); $('#payMethod').addEventListener('change', syncSettle); $('#guestSel').addEventListener('change', syncSettle);
  $('#roomSel').addEventListener('change', () => setTimeout(syncSettle, 0)); syncSettle();

  // ---- place the order
  $('#placeOrder').addEventListener('click', async e => {
    const btn = e.currentTarget; btn.disabled = true;
    const body = { order_type: otype(), table: $('#tableSel').value, room: $('#roomSel').value, guest: $('#guestSel').value, notes: $('#orderNotes').value, settlement: settle(), pay_method: $('#payMethod').value, pay_phone: $('#payPhone').value, pay_ref: $('#payRef').value,
                   items: Object.entries(cart).map(([id, qty]) => ({ id, qty })) };
    const r = await fetch(root.dataset.submit, { method: 'POST', headers: { 'X-CSRFToken': csrf(), 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' }, body: JSON.stringify(body) });
    const d = await r.json().catch(() => ({ ok: false, message: 'Unexpected error' }));
    toast(d.message, d.ok ? 'success' : 'danger');
    if (d.ok) { cart = {}; save(); setTimeout(() => location.href = d.redirect, 500); } else btn.disabled = Object.keys(cart).length === 0;
  });
  apply(); render();
})();
