(() => {
  const root = document.getElementById('wz'); if (!root || !root.dataset.avail) return;
  const { $, $$, T, fmt, el, row, getJSON, postJSON, debounce, stepper } = WZ;
  const v = id => $('#' + id).value.trim(), S = { type: null, room: '', quote: null, types: [] };
  const gmode = () => $('input[name=gmode]:checked').value, rmode = () => $('input[name=rmode]:checked').value;

  // ---- step 1: guest
  const syncGuest = () => { $('#gNew').classList.toggle('d-none', gmode() !== 'new'); $('#gExisting').classList.toggle('d-none', gmode() !== 'existing'); };
  $$('input[name=gmode]').forEach(r => r.addEventListener('change', syncGuest)); syncGuest();
  $('#g_search').addEventListener('input', e => { const q = e.target.value.toLowerCase(); $$('#g_pick option').forEach(o => o.hidden = q && !o.dataset.search.includes(q)); });
  const guestName = () => gmode() === 'new' ? (v('g_first') + ' ' + v('g_last')).trim() : ($('#g_pick').selectedOptions[0] || {}).textContent || '';
  const guestEmail = () => gmode() === 'new' ? v('g_email') : ($('#g_pick').selectedOptions[0] || { dataset: {} }).dataset.email || '';

  // ---- step 2: availability, room type, room
  const nights = () => Math.max(Math.round((new Date(v('s_co')) - new Date(v('s_ci'))) / 864e5), 0);
  const stay = () => ({ hotel: v('s_hotel'), check_in: v('s_ci'), check_out: v('s_co'), adults: v('s_adults') || 1, children: v('s_children') || 0 });
  const msg = (t, kind = 'info') => { const m = $('#typesMsg'); m.className = 'alert alert-' + kind + ' py-2'; m.textContent = t; m.classList.toggle('d-none', !t); };
  async function loadTypes() {
    const grid = $('#types'); $('#nightsInfo').textContent = '';
    if (!v('s_ci') || !v('s_co') || nights() < 1) { grid.textContent = ''; return msg(T('Check-out must be after check-in.'), 'warning'); }
    grid.classList.add('loading');
    const [ok, d] = await getJSON(root.dataset.avail, stay()); grid.classList.remove('loading');
    if (!ok) { grid.textContent = ''; return msg(d.message, 'warning'); }
    msg(''); S.types = d.types; $('#nightsInfo').textContent = d.nights + ' ' + (d.nights === 1 ? T('night') : T('nights'));
    if (S.type && !(d.types.find(t => t.id === S.type.id && t.available > 0 && t.fits))) { S.type = null; S.room = ''; S.quote = null; }
    grid.textContent = '';
    d.types.forEach(t => {
      const usable = t.available > 0 && t.fits, c = el('button', 'type-card' + (S.type && S.type.id === t.id ? ' selected' : '') + (usable ? '' : ' disabled'));
      c.type = 'button'; c.disabled = !usable;
      const head = el('div', 'tc-head'); head.append(el('b', '', t.name), el('span', 'tc-badge ' + (usable ? 'ok' : 'no'), !t.fits ? T('Too small for your party') : t.available > 0 ? t.available + ' ' + T('left') : T('Sold out')));
      const meta = el('div', 'tc-meta', [t.bed_type, T('Sleeps') + ' ' + t.max_occupancy].filter(Boolean).join(' · '));
      const amen = el('div', 'tc-amen', t.amenities || '');
      const price = el('div', 'tc-price'); price.append(el('b', '', fmt(t.rate)), el('small', '', ' / ' + T('night')), el('div', 'tc-total', d.nights + ' × ' + fmt(t.rate) + ' = ' + fmt(t.rate * d.nights)));
      c.append(head, meta, amen, price); c.addEventListener('click', () => pick(t)); grid.appendChild(c);
    });
    if (!d.types.length) msg(T('No room types are set up for this hotel.'), 'warning');
    renderRooms(); getQuote();
  }
  function pick(t) { S.type = t; S.room = ''; $$('.type-card').forEach(c => c.classList.remove('selected')); loadTypes(); }
  function renderRooms() {
    const box = $('#roomBox'), list = $('#rooms'); box.classList.toggle('d-none', !S.type); if (!S.type) return;
    const t = S.types.find(x => x.id === S.type.id) || S.type; S.type = t;
    list.classList.toggle('d-none', rmode() !== 'pick'); list.textContent = '';
    t.rooms.forEach(r => { const b = el('button', 'btn btn-pill btn-sm' + (S.room == r.id ? ' active-room' : ''), r.number + ' · ' + T('Floor') + ' ' + r.floor); b.type = 'button';
      b.addEventListener('click', () => { S.room = r.id; renderRooms(); renderSummary(); }); list.appendChild(b); });
  }
  $$('input[name=rmode]').forEach(r => r.addEventListener('change', () => { renderRooms(); renderSummary(); }));
  const reload = debounce(loadTypes, 400);
  ['s_hotel', 's_ci', 's_co', 's_adults', 's_children'].forEach(id => $('#' + id).addEventListener('input', () => { if (id === 's_ci' && v('s_co') <= v('s_ci')) { const d = new Date(v('s_ci')); d.setDate(d.getDate() + 1); $('#s_co').value = d.toISOString().slice(0, 10); } reload(); }));

  // ---- pricing (always asked from the server so the maths lives in one place)
  async function getQuote() {
    if (!S.type) { S.quote = null; return renderSummary(); }
    const [ok, d] = await getJSON(root.dataset.quote, { room_type: S.type.id, check_in: v('s_ci'), check_out: v('s_co'), code: v('p_code') });
    S.quote = ok ? d : null; $('#discMsg').textContent = ok ? (d.discount_error || (d.discount_name ? '✓ ' + d.discount_name + ' (' + d.discount_label + ')' : '')) : d.message;
    $('#discMsg').className = 'form-text ' + (ok && d.discount_error ? 'text-danger' : 'text-success'); renderSummary();
  }
  $('#applyCode').addEventListener('click', getQuote); $('#p_code').addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); getQuote(); } });
  const dep = () => parseFloat(v('p_dep')) || 0;
  function renderSummary() {
    const box = $('#summary'); box.textContent = ''; const q = S.quote;
    box.append(row(T('Guest'), guestName() || '—'));
    if (!S.type) { box.append(el('div', 'text-muted mt-2', T('Choose a room type to see the price.'))); return; }
    box.append(row(T('Room type'), S.type.name), row(T('Check-in'), v('s_ci')), row(T('Check-out'), v('s_co')));
    const room = rmode() === 'later' ? T('Assign at check-in') : rmode() === 'auto' ? T('Auto-assign a room') : (S.type.rooms.find(r => r.id == S.room) || {}).number || '—';
    box.append(row(T('Room'), room));
    if (!q) return;
    box.append(el('hr'), row(T('Nights'), q.nights), row(T('Rate per night'), fmt(q.rate)), row(T('Room total'), fmt(q.subtotal)));
    if (q.discount_amount) box.append(row(T('Discount') + ' · ' + q.discount_name, '− ' + fmt(q.discount_amount)));
    box.append(row(T('Tax') + ' (' + q.tax_rate + '%)', fmt(q.tax)), row(T('Total'), fmt(q.total), true));
    if (dep() > 0) box.append(row(T('Deposit'), '− ' + fmt(dep())), row(T('Balance due'), fmt(Math.max(q.total - dep(), 0)), true));
  }

  // ---- step 3: payment details
  const syncPay = () => { const m = v('p_method'), momo = m.startsWith('momo'), has = dep() > 0;
    $('#phoneBox').classList.toggle('d-none', !(momo && has)); $('#refBox').classList.toggle('d-none', !(has && m !== 'paystack' && m !== 'cash')); $('#onlineNote').hidden = !(has && m === 'paystack'); renderSummary(); };
  ['p_method', 'p_dep'].forEach(id => $('#' + id).addEventListener('input', syncPay)); syncPay();

  // ---- review + submit
  function renderReview() {
    const box = $('#review'); box.textContent = ''; const q = S.quote;
    const card = (title, rows) => { const c = el('div', 'rv-card'); c.appendChild(el('h6', '', title)); rows.forEach(r => c.appendChild(row(r[0], r[1], r[2]))); box.appendChild(c); };
    card(T('Guest'), [[T('Name'), guestName()], [T('Email'), guestEmail() || '—'], ...(gmode() === 'new' ? [[T('Phone'), v('g_phone') || '—'], [T('VIP'), $('#g_vip').checked ? T('Yes') : T('No')]] : [])]);
    card(T('Stay'), [[T('Hotel'), $('#s_hotel').selectedOptions[0].textContent], [T('Room type'), S.type.name], [T('Check-in'), v('s_ci')], [T('Check-out'), v('s_co')], [T('Nights'), q.nights], [T('Guests'), v('s_adults') + ' + ' + v('s_children')],
      [T('Room'), rmode() === 'later' ? T('Assign at check-in') : rmode() === 'auto' ? T('Auto-assign a room') : (S.type.rooms.find(r => r.id == S.room) || {}).number]]);
    card(T('Pricing'), [[T('Rate per night'), fmt(q.rate)], [T('Room total'), fmt(q.subtotal)], ...(q.discount_amount ? [[T('Discount') + ' · ' + q.discount_name, '− ' + fmt(q.discount_amount)]] : []), [T('Tax') + ' (' + q.tax_rate + '%)', fmt(q.tax)], [T('Total'), fmt(q.total), true],
      ...(dep() > 0 ? [[T('Deposit') + ' · ' + $('#p_method').selectedOptions[0].textContent, fmt(dep())], [T('Balance due'), fmt(Math.max(q.total - dep(), 0)), true]] : [])]);
  }
  const validators = {
    1: () => gmode() === 'new' ? (!v('g_first') || !v('g_last') ? T('Enter the guest\'s first and last name.') : (v('g_email') && !/^\S+@\S+\.\S+$/.test(v('g_email')) ? T('Enter a valid email address.') : '')) : (!$('#g_pick').value ? T('Choose a guest.') : ''),
    2: () => nights() < 1 ? T('Check-out must be after check-in.') : !S.type ? T('Choose a room type.') : (rmode() === 'pick' && !S.room ? T('Choose a room.') : (!S.quote ? T('Calculating the price…') : '')),
    3: () => (v('p_code') && S.quote && S.quote.discount_error) ? S.quote.discount_error : dep() < 0 ? T('The deposit can\'t be negative.') : (S.quote && dep() > S.quote.total) ? T('The deposit can\'t be more than the booking total.') : (dep() > 0 && v('p_method').startsWith('momo') && !v('p_phone')) ? T('Enter the mobile money number.') : '',
  };
  async function confirm() {
    const guest = gmode() === 'new' ? { mode: 'new', first_name: v('g_first'), last_name: v('g_last'), email: v('g_email'), phone: v('g_phone'), nationality: v('g_nat'), id_number: v('g_id'), language: v('g_lang'), vip: $('#g_vip').checked, notes: v('g_notes') } : { mode: 'existing', id: v('g_pick') };
    const [, d] = await postJSON(root.dataset.submit, { guest, stay: { ...stay(), room_type: S.type.id, room_mode: rmode(), room: S.room }, send_email: $('#p_mail').checked,
      pricing: { source: v('p_source'), special_requests: v('p_req'), discount_code: v('p_code'), deposit: dep(), pay_method: v('p_method'), pay_phone: v('p_phone'), pay_ref: v('p_ref') } });
    toast(d.message, d.ok ? 'success' : 'danger');
    if (d.ok) setTimeout(() => location.href = d.redirect, 700); else if (/rooms|room was/i.test(d.message)) { flow.go(2); loadTypes(); }
  }
  const flow = stepper(root, { validators, onEnter: { 2: () => { loadTypes(); }, 3: () => { getQuote(); syncPay(); }, 4: renderReview }, onConfirm: confirm });
  ['g_first', 'g_last', 'g_pick'].forEach(id => $('#' + id).addEventListener('input', renderSummary));
  renderSummary();
})();
