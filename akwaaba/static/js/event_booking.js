(() => {
  const root = document.getElementById('wz'); if (!root || !root.dataset.venues) return;
  const { $, $$, T, fmt, el, row, getJSON, postJSON, debounce, stepper } = WZ;
  const v = id => $('#' + id).value.trim(), S = { venue: null, venues: [], quote: null, later: false };
  const etype = () => $('input[name=etype]:checked').value, estatus = () => $('input[name=estatus]:checked').value;
  const when = () => ({ start: v('e_start'), end: v('e_end'), guests: v('e_guests') || 1 });
  const ok = () => v('e_start') && v('e_end') && new Date(v('e_end')) > new Date(v('e_start'));
  const msg = (t, kind = 'info') => { const m = $('#vMsg'); m.className = 'alert alert-' + kind + ' py-2'; m.textContent = t; m.classList.toggle('d-none', !t); };

  async function loadVenues() {
    const grid = $('#venues'); if (!ok()) { grid.textContent = ''; return msg(T('The event must end after it starts.'), 'warning'); }
    grid.classList.add('loading'); const [good, d] = await getJSON(root.dataset.venues, when()); grid.classList.remove('loading');
    if (!good) { grid.textContent = ''; return msg(d.message, 'warning'); }
    msg(''); S.venues = d.venues; if (S.venue && !d.venues.find(x => x.id === S.venue.id && x.free && x.fits)) { S.venue = null; S.quote = null; }
    $('#daysInfo').textContent = d.venues.length ? d.venues[0].days + ' ' + (d.venues[0].days === 1 ? T('day') : T('days')) : '';
    grid.textContent = '';
    d.venues.forEach(x => {
      const usable = x.free && x.fits, c = el('button', 'type-card' + (S.venue && S.venue.id === x.id ? ' selected' : '') + (usable ? '' : ' disabled')); c.type = 'button'; c.disabled = !usable;
      const head = el('div', 'tc-head'); head.append(el('b', '', x.name), el('span', 'tc-badge ' + (usable ? 'ok' : 'no'), !x.fits ? T('Too small for your party') : !x.free ? T('Already booked') : T('Free')));
      c.append(head, el('div', 'tc-meta', T('Capacity') + ' ' + x.capacity + (x.hotel ? ' · ' + x.hotel : '') + (x.fill ? ' · ' + x.fill + '%' : '')), el('div', 'tc-amen', x.features || ''));
      const price = el('div', 'tc-price'); price.append(el('b', '', fmt(x.rate)), el('small', '', ' / ' + T('day')), el('div', 'tc-total', x.days + ' × ' + fmt(x.rate) + ' = ' + fmt(x.total))); c.appendChild(price);
      c.addEventListener('click', () => { S.venue = x; S.later = false; loadVenues(); }); grid.appendChild(c);
    });
    const later = el('button', 'type-card' + (S.later ? ' selected' : '')); later.type = 'button'; later.append(el('b', '', T('Decide venue later')), el('div', 'tc-meta', T('No venue charge yet')));
    later.addEventListener('click', () => { S.venue = null; S.later = true; loadVenues(); }); grid.appendChild(later);
    getQuote();
  }
  async function getQuote() {
    if (!ok()) return;
    const [good, d] = await getJSON(root.dataset.quote, { ...when(), venue: S.venue ? S.venue.id : '', code: v('p_code'), type: etype() });
    S.quote = good ? d : null; const m = $('#discMsg');
    m.textContent = good ? (d.discount_error || (d.discount_name ? '✓ ' + d.discount_name + ' (' + d.discount_label + ')' : '')) : d.message; m.className = 'form-text ' + (good && d.discount_error ? 'text-danger' : 'text-success');
    if (good) { const e = d.estimate; $('#budgetHint').textContent = T('AI estimate') + ': ' + fmt(e.cost) + ' · ' + e.attendance + ' ' + T('guests expected') + ' · ' + e.staff + ' ' + T('staff'); if (!+v('p_budget') && e.cost) $('#p_budget').dataset.suggest = e.cost; }
    renderSummary();
  }
  const dep = () => parseFloat(v('p_dep')) || 0;
  function renderSummary() {
    const box = $('#summary'); box.textContent = ''; box.append(row(T('Event'), v('e_name') || '—'), row(T('Client'), v('c_name') || '—'));
    if (v('e_start')) box.append(row(T('Start'), v('e_start').replace('T', ' ')), row(T('End'), v('e_end').replace('T', ' ')));
    box.append(row(T('Expected guests'), v('e_guests')), row(T('Venue'), S.venue ? S.venue.name : (S.later ? T('Decide venue later') : '—')));
    const q = S.quote; if (!q || !S.venue) return;
    box.append(el('hr'), row(T('Days'), q.days), row(T('Rate per day'), fmt(q.rate)), row(T('Venue total'), fmt(q.venue_total)));
    if (q.discount_amount) box.append(row(T('Discount') + ' · ' + q.discount_name, '− ' + fmt(q.discount_amount)));
    box.append(row(T('Tax') + ' (' + q.tax_rate + '%)', fmt(q.tax)), row(T('Total'), fmt(q.total), true));
    if (dep() > 0) box.append(row(T('Deposit'), '− ' + fmt(dep())), row(T('Balance due'), fmt(Math.max(q.total - dep(), 0)), true));
  }
  const reload = debounce(loadVenues, 400);
  ['e_start', 'e_end', 'e_guests'].forEach(id => $('#' + id).addEventListener('input', () => { if (id === 'e_start' && v('e_end') <= v('e_start')) { const d = new Date(v('e_start')); d.setHours(d.getHours() + 8); $('#e_end').value = new Date(d - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 16); } reload(); }));
  $$('input[name=etype]').forEach(r => r.addEventListener('change', getQuote)); $('#applyCode').addEventListener('click', getQuote);
  const syncPay = () => { const m = v('p_method'), has = dep() > 0; $('#phoneBox').classList.toggle('d-none', !(m.startsWith('momo') && has)); $('#refBox').classList.toggle('d-none', !(has && m !== 'paystack' && m !== 'cash')); $('#onlineNote').hidden = !(has && m === 'paystack'); renderSummary(); };
  ['p_method', 'p_dep'].forEach(id => $('#' + id).addEventListener('input', syncPay)); ['c_name', 'e_name'].forEach(id => $('#' + id).addEventListener('input', renderSummary)); syncPay();

  function renderReview() {
    const box = $('#review'); box.textContent = ''; const q = S.quote;
    const card = (t, rows) => { const c = el('div', 'rv-card'); c.appendChild(el('h6', '', t)); rows.forEach(r => c.appendChild(row(r[0], r[1], r[2]))); box.appendChild(c); };
    card(T('Client'), [[T('Name'), v('c_name')], [T('Email'), v('c_email') || '—'], [T('Phone'), v('c_phone') || '—']]);
    card(T('Event'), [[T('Event'), v('e_name')], [T('Type'), $('input[name=etype]:checked + label').textContent], [T('Start'), v('e_start').replace('T', ' ')], [T('End'), v('e_end').replace('T', ' ')], [T('Expected guests'), v('e_guests')], [T('Venue'), S.venue ? S.venue.name : T('Decide venue later')], [T('Status'), $('input[name=estatus]:checked + label').textContent]]);
    const rows = [[T('Budget'), fmt(parseFloat(v('p_budget')) || 0)]];
    if (q && S.venue) rows.push([T('Venue total'), fmt(q.venue_total)], ...(q.discount_amount ? [[T('Discount') + ' · ' + q.discount_name, '− ' + fmt(q.discount_amount)]] : []), [T('Tax') + ' (' + q.tax_rate + '%)', fmt(q.tax)], [T('Total'), fmt(q.total), true]);
    if (dep() > 0) rows.push([T('Deposit') + ' · ' + $('#p_method').selectedOptions[0].textContent, fmt(dep())]);
    card(T('Pricing'), rows);
  }
  const validators = {
    1: () => !v('c_name') || !v('e_name') ? T('Enter the client\'s name and the event name.') : (v('c_email') && !/^\S+@\S+\.\S+$/.test(v('c_email')) ? T('Enter a valid email address.') : ''),
    2: () => !ok() ? T('The event must end after it starts.') : (!S.venue && !S.later ? T('Choose a venue.') : ''),
    3: () => (v('p_code') && S.quote && S.quote.discount_error) ? S.quote.discount_error : dep() < 0 ? T('The deposit can\'t be negative.') : (dep() > 0 && v('p_method').startsWith('momo') && !v('p_phone')) ? T('Enter the mobile money number.') : '',
  };
  async function confirm() {
    const [, d] = await postJSON(root.dataset.submit, { client: { name: v('c_name'), email: v('c_email'), phone: v('c_phone') }, checklist: $('#p_check').checked, send_email: $('#p_mail').checked,
      event: { name: v('e_name'), type: etype(), start: v('e_start'), end: v('e_end'), guests: v('e_guests'), venue: S.venue ? S.venue.id : '', status: estatus() },
      pricing: { budget: v('p_budget'), deposit: dep(), pay_method: v('p_method'), pay_phone: v('p_phone'), pay_ref: v('p_ref'), discount_code: v('p_code'), notes: v('p_notes') } });
    toast(d.message, d.ok ? 'success' : 'danger'); if (d.ok) setTimeout(() => location.href = d.redirect, 700); else if (/venue|booked/i.test(d.message)) { flow.go(2); loadVenues(); }
  }
  const flow = stepper(root, { validators, onEnter: { 2: loadVenues, 3: () => { getQuote(); syncPay(); const b = $('#p_budget'); if (!+b.value && b.dataset.suggest) b.value = b.dataset.suggest; }, 4: renderReview }, onConfirm: confirm });
  renderSummary();
})();
