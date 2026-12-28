'use strict';
const API = '/api';
const S = { user: null, csrf: '', meta: { categories: [], landmarks: [], meetups: [], category_clues: {} }, matches: [], activeMatch: null, chatMatch: null, chatLast: 0, chatTimer: null, chatBusy: false, quiz: null, decide: null, adminTab: 'reviews', notifications: [], unread: 0, notifOpen: false, notifTimer: null, maxNotifId: 0, cashback: null, adminClaims: [], activeAdminCb: null, rwState: { matchId: null, amount: 0, method: 'upi', upi: '', utr: '' } };
const $ = id => document.getElementById(id);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const imgUrl = id => id ? `${API}?r=image&id=${encodeURIComponent(id)}` : null;
const fmt = d => d ? String(d).slice(0, 16).replace('T', ' ') : '—';

async function api(route, { method = 'GET', body = null, query = '' } = {}) {
  const opt = { method, credentials: 'same-origin', headers: {} };
  if (method !== 'GET') opt.headers['X-CSRF-Token'] = S.csrf;
  if (body instanceof FormData) opt.body = body;
  else if (body) { opt.headers['Content-Type'] = 'application/json'; opt.body = JSON.stringify(body); }
  let res, data;
  try { res = await fetch(`${API}?r=${route}${query}`, opt); data = await res.json(); }
  catch (e) { throw Object.assign(new Error('Cannot reach the server. Check that the app is running.'), { status: 0 }); }
  if (!res.ok || data.ok === false) throw Object.assign(new Error(data.error || 'Request failed.'), { status: res.status, data });
  return data;
}
function toast(msg) { const el = $('toast'); el.textContent = msg; el.classList.add('show'); clearTimeout(toast.t); toast.t = setTimeout(() => el.classList.remove('show'), 3500); }
function setErr(id, e) { $(id).textContent = e ? (e.message || e) : ''; }

// ---------- navigation ----------
const MEMBER_VIEWS = ['dashboard', 'lost', 'found', 'matches', 'chat'];
const NAV = { home: 'Home', dashboard: 'Dashboard', lost: 'Report Lost', found: 'Report Found', matches: 'AI Matches & Verify', chat: 'Secure Chat & Handover' };
function renderNav() {
  const admin = S.user && S.user.role === 'admin';
  const views = admin ? ['home'] : Object.keys(NAV);
  const cur = document.querySelector('.view.active')?.id;
  $('navlinks').innerHTML = views.map(v => `<button data-view="${v}" class="${cur === v ? 'active' : ''}">${NAV[v]}</button>`).join('') + (admin ? `<button data-view="admin" class="${cur === 'admin' ? 'active' : ''}">Admin Dashboard</button>` : '');
  $('navlinks').querySelectorAll('button').forEach(b => b.onclick = () => go(b.dataset.view));
  $('accountArea').innerHTML = S.user
    ? `<div class="notif-wrap"><button class="notif-btn" id="notifBtn" type="button" onclick="toggleNotifs(event)" aria-label="Notifications">🔔${S.unread ? `<span class="notif-count">${S.unread > 99 ? '99+' : S.unread}</span>` : ''}</button>${S.notifOpen ? renderNotifPop() : ''}</div><button class="btn outline small" onclick="logout()">${esc(S.user.name)} · Logout</button>`
    : '<button class="btn primary small" onclick="openAuth()">Login / Register</button>';
}
function renderNotifPop() {
  const list = S.notifications.length
    ? S.notifications.map(n => `<button type="button" class="notif-item ${n.is_read ? '' : 'unread'}" onclick="openNotif(${n.notification_id},'${esc(n.link_view)}',${n.match_id ?? 'null'})">${n.is_read ? '' : '<span class="notif-dot"></span>'}<div><b>${esc(n.title)}</b><span>${esc(n.message)}</span><small>${fmt(n.created_at)}</small></div></button>`).join('')
    : '<div class="empty" style="padding:20px 10px">No notifications yet.</div>';
  return `<div class="notif-pop" onclick="event.stopPropagation()"><div class="notif-head"><span>Notifications (${S.unread} unread)</span>${S.unread ? '<button type="button" onclick="markAllNotifsRead()">Mark all read</button>' : ''}</div>${list}</div>`;
}
function toggleNotifs(ev) {
  ev.stopPropagation();
  S.notifOpen = !S.notifOpen;
  renderNav();
  if (S.notifOpen) loadNotifications(true);
}
async function loadNotifications(quiet = false) {
  if (!S.user) return;
  try {
    const r = await api('notifications');
    const prevMax = S.maxNotifId;
    S.notifications = r.notifications || [];
    S.unread = r.unread || 0;
    const newMax = S.notifications.reduce((mx, n) => Math.max(mx, n.notification_id), 0);
    if (!quiet && prevMax > 0) {
      const fresh = S.notifications.find(n => n.notification_id > prevMax && !n.is_read);
      if (fresh) toast(`${fresh.title}: ${fresh.message}`);
    }
    S.maxNotifId = Math.max(prevMax, newMax);
    renderNav();
  } catch (e) {}
}
async function openNotif(id, view, matchId) {
  S.notifOpen = false;
  try { await api('notifications/read', { method: 'POST', body: { notification_id: id } }); } catch (e) {}
  await loadNotifications(true);
  if (matchId) {
    if (view === 'chat') S.chatMatch = matchId;
    if (view === 'matches') S.activeMatch = matchId;
  }
  go(view || 'dashboard');
}
async function markAllNotifsRead() {
  try { await api('notifications/read', { method: 'POST', body: { all: true } }); } catch (e) {}
  await loadNotifications(true);
}
function startNotifPolling() {
  stopNotifPolling();
  if (!S.user) return;
  loadNotifications(true);
  S.notifTimer = setInterval(() => loadNotifications(false), 10000);
}
function stopNotifPolling() { clearInterval(S.notifTimer); S.notifTimer = null; }
function go(id) {
  if ((MEMBER_VIEWS.includes(id) || id === 'admin') && !S.user) { toast('Please log in to continue.'); openAuth(); return; }
  if (id === 'admin' && S.user.role !== 'admin') { toast('Administrator access required.'); return; }
  if (MEMBER_VIEWS.includes(id) && S.user.role === 'admin') { toast('Administrators use the admin dashboard.'); id = 'admin'; }
  document.querySelectorAll('.view').forEach(v => v.classList.toggle('active', v.id === id));
  stopChatPolling();
  renderNav();
  if (id === 'home') loadFeed();
  if (id === 'lost' || id === 'found') { if (!S.meta.categories.length) loadMeta(); else if (id === 'lost') updateCategoryClues(); }
  if (id === 'dashboard') loadDashboard();
  if (id === 'matches') loadMatches();
  if (id === 'chat') loadChatView();
  if (id === 'admin') loadAdmin();
  window.scrollTo({ top: 0, behavior: 'smooth' });
}

// ---------- auth ----------
function openAuth() { $('authModal').classList.add('show'); authTab('login'); }
function closeModal(id) { $(id).classList.remove('show'); }
function authTab(t) {
  ['login', 'admin', 'register', 'forgot'].forEach(x => $('auth' + x[0].toUpperCase() + x.slice(1)).classList.toggle('hidden', x !== t));
  document.querySelectorAll('[data-auth]').forEach(b => b.classList.toggle('active', b.dataset.auth === t));
  ['loginErr', 'adminErr', 'regErr', 'forgotErr'].forEach(i => $(i).textContent = '');
}
function fillLogin(e, p) { $('loginEmail').value = e; $('loginPassword').value = p; }
function fillAdmin() { $('adminEmail').value = 'admin@findback.in'; $('adminPassword').value = 'FindBack@Admin123'; }
async function doLogin(ev, asAdmin) {
  ev.preventDefault();
  const [em, pw, er] = asAdmin ? ['adminEmail', 'adminPassword', 'adminErr'] : ['loginEmail', 'loginPassword', 'loginErr'];
  try {
    const r = await api('auth/login', { method: 'POST', body: { email: $(em).value.trim(), password: $(pw).value, as_admin: asAdmin } });
    S.user = r.user; S.csrf = r.csrf; closeModal('authModal'); $(pw).value = '';
    S.maxNotifId = 0; S.notifOpen = false;
    toast('Welcome, ' + r.user.name + '.'); renderNav(); startNotifPolling();
    go(r.user.role === 'admin' ? 'admin' : 'dashboard');
  } catch (e) { setErr(er, e); }
  return false;
}
async function doRegister(ev) {
  ev.preventDefault();
  try {
    await api('auth/register', { method: 'POST', body: { name: $('regName').value, email: $('regEmail').value, phone: $('regPhone').value, role: $('regRole').value, password: $('regPassword').value } });
    toast('Account created. Please log in.'); authTab('login'); $('loginEmail').value = $('regEmail').value;
  } catch (e) { setErr('regErr', e); }
  return false;
}
function passwordStrength() {
  const p = $('regPassword').value; let s = 0;
  if (p.length >= 8) s++; if (/[A-Z]/.test(p) && /[a-z]/.test(p)) s++; if (/[0-9]/.test(p)) s++; if (/[^A-Za-z0-9]/.test(p)) s++;
  $('strengthBar').style.width = (s * 25) + '%'; $('strengthBar').style.background = s < 2 ? '#EF4444' : s < 4 ? '#F59E0B' : '#10B981';
  $('strengthText').textContent = ['Very weak', 'Weak', 'Fair', 'Good', 'Strong'][s];
}
async function sendResetOtp() {
  try {
    const r = await api('auth/forgot', { method: 'POST', body: { email: $('forgotEmail').value.trim() } });
    $('resetOtpArea').classList.remove('hidden'); setErr('forgotErr', '');
    $('otpHint').innerHTML = esc(r.message) + (r.dev_otp ? `<br><b>Local mode code: ${esc(r.dev_otp)}</b> (also written to storage/logs/mail.log)` : '');
  } catch (e) { setErr('forgotErr', e); }
}
async function resetPassword() {
  try {
    const r = await api('auth/reset', { method: 'POST', body: { email: $('forgotEmail').value.trim(), otp: $('resetOtp').value.trim(), password: $('newPassword').value } });
    toast(r.message); authTab('login');
  } catch (e) { setErr('forgotErr', e); }
}
async function logout() {
  stopNotifPolling(); stopChatPolling();
  try { const r = await api('auth/logout', { method: 'POST' }); S.csrf = r.csrf; } catch (e) {}
  S.user = null; S.matches = []; S.notifications = []; S.unread = 0; S.notifOpen = false; S.maxNotifId = 0; renderNav(); toast('Logged out.'); go('home');
}

// ---------- home feed / meta ----------
async function loadFeed() {
  try {
    const r = await api('public/feed');
    $('publicFeed').innerHTML = r.items.length ? r.items.map(f => `<div class="card feed-row"><div class="thumb">${f.image_id ? `<img alt="Found item photo" src="${imgUrl(f.image_id)}">` : '📦'}</div><div class="details"><h3>${esc(f.item_name)}</h3><div class="hint">${esc(f.location)}</div><div class="mono" style="margin-top:6px">${esc(f.tracking_id)}</div></div><span class="badge green">FOUND</span></div>`).join('') : '<div class="empty card">No found reports yet.</div>';
  } catch (e) { $('publicFeed').innerHTML = `<div class="empty card">${esc(e.message)}</div>`; }
}
function mapUrl(name) { return 'https://maps.google.com/maps?q=' + encodeURIComponent((name || 'Ahmedabad') + (/ahmedabad/i.test(name) ? '' : ', Ahmedabad')) + '&output=embed'; }
function updateMap(p) { const n = $(p + 'Location').value.trim() || 'Ahmedabad'; $(p + 'Map').src = mapUrl(n); $(p + 'MapLabel').textContent = '📍 ' + n; }
function pickLocation(p, n) { $(p + 'Location').value = n; updateMap(p); }
function previewFile(input, id) {
  const box = $(id), f = input.files && input.files[0];
  if (!f) { box.textContent = 'Image preview will appear here'; return; }
  if (!f.type.startsWith('image/')) { input.value = ''; return toast('Please choose an image file.'); }
  if (f.size > 5 * 1048576) { input.value = ''; box.textContent = 'Image preview will appear here'; return toast('Image must be smaller than 5 MB.'); }
  const r = new FileReader(); r.onload = e => box.innerHTML = '<img alt="Uploaded item preview" src="' + e.target.result + '">'; r.readAsDataURL(f);
}
function setNow() { const d = new Date(); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); const v = d.toISOString().slice(0, 16); document.querySelectorAll('.nowInput').forEach(i => { i.value = v; i.max = v; }); }
function updateCategoryClues() {
  const sel = document.querySelector('#lostForm select[name="category"]');
  const cat = sel ? sel.value : 'Wallet / Purse';
  const clues = S.meta.category_clues?.[cat] || S.meta.category_clues?.['Other'];
  if (!clues) return;
  clues.forEach((c, idx) => {
    const inp = document.querySelector(`#lostForm input[name="clue${idx + 1}"]`);
    if (!inp) return;
    const lbl = inp.closest('.field')?.querySelector('label');
    if (lbl) lbl.textContent = c.label;
    inp.placeholder = c.placeholder;
  });
}
async function loadMeta() {
  try { S.meta = await api('meta'); } catch (e) { return; }
  document.querySelectorAll('.catSelect').forEach(s => s.innerHTML = S.meta.categories.map(c => `<option>${esc(c)}</option>`).join(''));
  const lostCat = document.querySelector('#lostForm select[name="category"]');
  if (lostCat && !lostCat.dataset.bound) {
    lostCat.dataset.bound = '1';
    lostCat.addEventListener('change', updateCategoryClues);
    $('lostForm').addEventListener('reset', () => setTimeout(updateCategoryClues, 0));
  }
  updateCategoryClues();
  $('landmarks').innerHTML = S.meta.landmarks.map(l => `<option value="${esc(l)}">`).join('');
  document.querySelectorAll('.presetRow').forEach(r => r.innerHTML = S.meta.landmarks.map(l => `<button type="button" class="preset" data-l="${esc(l)}">${esc(l.split(',')[0])}</button>`).join(''));
  document.querySelectorAll('.presetRow').forEach(r => r.querySelectorAll('button').forEach(b => b.onclick = () => pickLocation(r.dataset.prefix, b.dataset.l)));
  $('meetup').innerHTML = S.meta.meetups.map(m => `<option>${esc(m)}</option>`).join('');
}

// ---------- report forms ----------
async function submitReport(type, ev) {
  ev.preventDefault();
  const form = ev.target, err = type + 'Err'; setErr(err, '');
  const btn = form.querySelector('[type=submit]'); btn.disabled = true;
  try {
    const r = await api('items/' + type, { method: 'POST', body: new FormData(form) });
    form.reset(); setNow(); $(type + 'Preview').textContent = 'Image preview will appear here';
    if (type === 'found') $('trackingPreview').textContent = r.tracking_id;
    toast(`${type === 'lost' ? 'Lost' : 'Found'} report saved. Tracking ID: ${r.tracking_id}` + (r.matches_found ? ` · ${r.matches_found} potential match${r.matches_found > 1 ? 'es' : ''} found` : ''));
    loadNotifications(true);
    go('dashboard');
  } catch (e) { setErr(err, e); if (e.status === 401) openAuth(); }
  btn.disabled = false;
}

// ---------- dashboard ----------
const ST = { active: 'blue', matched: 'amber', recovered: 'green', closed: 'dark', potential: 'amber', verified: 'green', locked: 'red', restricted: 'red' };
const badge = (s, label) => `<span class="badge ${ST[s] || ''}">${esc((label || s).toUpperCase())}</span>`;
async function loadDashboard() {
  try {
    const r = await api('dashboard');
    $('dashRole').textContent = S.user.role.toUpperCase() + ' · ' + S.user.masked_id;
    $('lostCount').textContent = r.kpi.lost; $('foundCount').textContent = r.kpi.found; $('ownerPoints').textContent = r.kpi.trust_points + ' pts'; $('recoveredCount').textContent = r.kpi.recovered;
    S.cashback = r.cashback || null;
    renderFinderCashback(r.cashback);
    S.matches = r.matches;
    $('dashMatches').innerHTML = r.matches.length ? r.matches.map(m => `<div class="card feed-row"><div class="thumb">👛</div><div class="details"><h3>${esc(m.lost.name)} · Tracking ID: ${esc(m.found.tracking_id)}</h3><div class="hint">${m.role === 'owner' ? 'Your lost report' : 'Your found report'} · ${esc(m.lost.location)} ↔ ${esc(m.found.location)}</div></div>${badge(m.status === 'potential' ? 'potential' : m.status, m.scores.total.toFixed(0) + '% ' + m.status)}<button class="btn primary small" onclick="openMatch(${m.match_id})">Review match</button></div>`).join('') : '<div class="empty card">No AI matches yet. They appear automatically when a similar lost/found report exists.</div>';
    $('historyRows').innerHTML = r.items.length ? r.items.map(i => `<tr><td class="mono">${esc(i.tracking_id)}</td><td>${badge(i.type === 'lost' ? 'potential' : 'verified', i.type)}</td><td>${esc(i.item_name)}</td><td>${esc(i.location)}</td><td>${i.match_count}</td><td>${badge(i.status)}</td><td>${fmt(i.created_at)}</td></tr>`).join('') : '<tr><td colspan="7" class="empty">No reports yet.</td></tr>';
  } catch (e) { toast(e.message); if (e.status === 401) { S.user = null; renderNav(); go('home'); } }
}
function renderFinderCashback(cb) {
  let ownerBox = $('ownerPayoutBox');
  let finderBox = $('finderCashbackBox');
  const kpiGrid = document.querySelector('#dashboard .grid.four');
  const payouts = cb?.owner_payouts || [];
  if (payouts.length) {
    if (!ownerBox) {
      ownerBox = document.createElement('div');
      ownerBox.id = 'ownerPayoutBox';
      ownerBox.className = 'card';
      ownerBox.style.marginTop = '16px';
      kpiGrid.insertAdjacentElement('afterend', ownerBox);
    }
    S.ownerPayouts = payouts;
    ownerBox.innerHTML = `<div class="eyebrow">Finder cashback requests</div><h3 style="margin:4px 0">Approve & Pay Finder Cashback via UPI</h3>
      <div class="hint">When a Finder who returned your lost item redeems trust points, approve & pay their cashback via UPI QR.</div>
      <div class="table-wrap" style="margin-top:12px"><table class="data-table"><thead><tr><th>Claim</th><th>Finder</th><th>Item</th><th>Tier / Points</th><th>Amount</th><th>UPI ID</th><th>Status</th><th>Action</th></tr></thead><tbody>${payouts.map(c => `<tr><td class="mono">#${c.reward_id}</td><td>${esc(c.finder_name)}</td><td class="mono">${esc(c.lost_tracking || '—')}<br><span class="hint">${esc(c.lost_name || '')}</span></td><td>${esc(c.tier_name)}<br>${c.points_used} pts @ ₹${c.rate_per_pt.toFixed(2)}</td><td><b>₹${c.amount_inr.toFixed(2)}</b></td><td class="mono">${esc(c.upi_id)}</td><td>${badge(c.status === 'paid' ? 'verified' : c.status === 'rejected' ? 'restricted' : 'potential', c.status)}${c.utr_ref ? `<br><span class="mono">UTR: ${esc(c.utr_ref)}</span>` : ''}</td><td>${c.status === 'pending' ? `<button class="btn primary small" onclick="openOwnerCb(${c.reward_id})">Approve & Pay via UPI QR</button>` : 'Done'}</td></tr>`).join('')}</tbody></table></div>`;
  } else if (ownerBox) {
    ownerBox.remove();
  }
  if (!cb || !cb.show_finder) { if (finderBox) finderBox.remove(); return; }
  if (!finderBox) {
    finderBox = document.createElement('div');
    finderBox.id = 'finderCashbackBox';
    finderBox.className = 'card';
    finderBox.style.marginTop = '16px';
    (ownerBox && ownerBox.parentNode ? ownerBox : kpiGrid).insertAdjacentElement('afterend', finderBox);
  }
  const tierBadge = cb.tier === 'Gold' ? 'amber' : cb.tier === 'Silver' ? 'blue' : cb.tier === 'Bronze' ? 'green' : 'dark';
  const claimsHtml = cb.claims.length
    ? `<div class="table-wrap" style="margin-top:12px"><table class="data-table"><thead><tr><th>Claim</th><th>Owner</th><th>Tier</th><th>Points</th><th>Cashback</th><th>UPI ID</th><th>Status</th><th>UTR</th></tr></thead><tbody>${cb.claims.map(c => `<tr><td class="mono">#${c.reward_id}</td><td>${esc(c.owner_name || 'Owner')}<br><span class="mono">${esc(c.lost_tracking || '')}</span></td><td>${esc(c.tier_name)} (₹${c.rate_per_pt.toFixed(2)}/pt)</td><td>${c.points_used} pts</td><td><b>₹${c.amount_inr.toFixed(2)}</b></td><td class="mono">${esc(c.upi_id)}</td><td>${badge(c.status === 'paid' ? 'verified' : c.status === 'rejected' ? 'restricted' : 'potential', c.status)}</td><td class="mono">${esc(c.utr_ref || '—')}</td></tr>`).join('')}</tbody></table></div>`
    : '';
  const canClaim = cb.eligible && (cb.eligible_matches || []).length > 0;
  finderBox.innerHTML = `<div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap">
    <div><div class="eyebrow">Finder loyalty cashback</div><h3 style="margin:4px 0">Available: ${cb.available_points} pts · Claimable: ₹${cb.estimated_inr.toFixed(2)}</h3>
    <div class="hint">0–49 pts: Locked · 50–149 pts: Bronze (₹0.50/pt) · 150–299 pts: Silver (₹0.75/pt) · 300+ pts: Gold (₹1.00/pt)</div></div>
    <span class="badge ${tierBadge}">${esc(cb.tier)} · ₹${cb.rate.toFixed(2)}/pt</span></div>
    <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:12px">
      <input id="cbQuickUpi" value="${esc(cb.upi_id)}" placeholder="Your UPI ID (e.g. name@okicici)" style="flex:1;min-width:210px;border:1px solid #CBD5E1;border-radius:10px;padding:9px 11px">
      <button class="btn outline small" type="button" onclick="saveFinderUpi('cbQuickUpi')">Save UPI ID</button>
      <button class="btn primary small" type="button" ${canClaim ? '' : 'disabled'} onclick="openCashbackModal()">${canClaim ? 'Claim Cashback →' : 'Need 50+ pts & verified return'}</button>
    </div>${claimsHtml}`;
}
async function saveFinderUpi(inputId) {
  const upi = ($(inputId)?.value || '').trim();
  try {
    const r = await api('cashback/upi', { method: 'POST', body: { upi_id: upi } });
    if (S.user) S.user.upi_id = r.upi_id;
    toast(r.message);
    if (document.querySelector('#dashboard.active')) loadDashboard();
  } catch (e) { toast(e.message); }
}
function ensureCashbackModal() {
  if ($('cashbackModal')) return;
  const el = document.createElement('div');
  el.id = 'cashbackModal'; el.className = 'modal-backdrop'; el.role = 'dialog';
  el.innerHTML = `<div class="modal"><div class="modal-head"><div><div class="eyebrow">Tiered loyalty reward</div><h2>Claim Trust-Points Cashback</h2></div><button class="close" onclick="closeModal('cashbackModal')">×</button></div>
    <div id="cbModalBody"></div><div class="err" id="cbErr"></div>
    <button class="btn primary" style="width:100%;margin-top:12px" id="cbSubmitBtn" onclick="submitCashbackClaim()">Submit Cashback Claim</button></div>`;
  document.body.appendChild(el);
}
function openCashbackModal() {
  const cb = S.cashback; if (!cb || !cb.eligible || !(cb.eligible_matches || []).length) return;
  ensureCashbackModal();
  const curUpi = ($('cbQuickUpi')?.value || cb.upi_id || '').trim();
  const matchOpts = cb.eligible_matches.map(m => `<option value="${m.match_id}">${esc(m.lost_tracking)} · ${esc(m.lost_name)} (Owner: ${esc(m.owner_name)})</option>`).join('');
  $('cbModalBody').innerHTML = `<p class="muted" style="font-size:13px">Current tier: <b>${esc(cb.tier)}</b> (<b>₹${cb.rate.toFixed(2)} / pt</b>). Available balance: <b>${cb.available_points} pts</b>.</p>
    <div class="field"><label>Returned item / Owner who pays</label><select id="cbMatchId">${matchOpts}</select></div>
    <div class="field" style="margin-top:10px"><label>Points to redeem (min 50, max ${cb.available_points})</label><input id="cbPts" type="number" min="50" max="${cb.available_points}" value="${cb.available_points}" oninput="updateCbPreview()"></div>
    <div class="field" style="margin-top:10px"><label>Your UPI ID (for Owner UPI payout)</label><input id="cbUpi" value="${esc(curUpi)}" placeholder="e.g. prem@okicici"></div>
    <div class="trust-banner" style="margin:12px 0"><div>₹</div><div><strong>Estimated Payout: <span id="cbPreviewAmt">₹${cb.estimated_inr.toFixed(2)}</span></strong><span>The Owner receives this request with your UPI QR to pay and enter the UTR.</span></div></div>`;
  setErr('cbErr', ''); $('cbSubmitBtn').disabled = false; $('cashbackModal').classList.add('show');
}
function updateCbPreview() {
  const pts = Math.max(0, parseInt($('cbPts')?.value || '0', 10));
  const rate = S.cashback?.rate || 0;
  if ($('cbPreviewAmt')) $('cbPreviewAmt').textContent = '₹' + (pts * rate).toFixed(2);
}
async function submitCashbackClaim() {
  const pts = parseInt($('cbPts').value || '0', 10), upi = $('cbUpi').value.trim(), match_id = parseInt($('cbMatchId')?.value || '0', 10);
  setErr('cbErr', ''); $('cbSubmitBtn').disabled = true;
  try {
    const r = await api('cashback/claim', { method: 'POST', body: { points: pts, upi_id: upi, match_id } });
    closeModal('cashbackModal'); toast(r.message);
    await loadDashboard(); loadNotifications(true);
  } catch (e) { setErr('cbErr', e); $('cbSubmitBtn').disabled = false; }
}
function ensureOwnerCbModal() {
  if ($('ownerCbModal')) return;
  const el = document.createElement('div');
  el.id = 'ownerCbModal'; el.className = 'modal-backdrop'; el.role = 'dialog';
  el.innerHTML = `<div class="modal"><div class="modal-head"><div><div class="eyebrow">Direct UPI payout</div><h2>Approve & Pay Finder Cashback</h2></div><button class="close" onclick="closeModal('ownerCbModal')">×</button></div>
    <div id="ownerCbBody"></div><div class="err" id="ownerCbErr"></div>
    <div class="btn-row" style="margin-top:12px"><button class="btn success" style="flex:1" onclick="decideOwnerCb('paid')">Approve & Confirm Paid (with UTR)</button><button class="btn danger" onclick="decideOwnerCb('rejected')">Decline</button></div></div>`;
  document.body.appendChild(el);
}
function openOwnerCb(id) {
  const c = (S.ownerPayouts || []).find(x => x.reward_id === id); if (!c) return;
  S.activeOwnerCb = c; ensureOwnerCbModal();
  $('ownerCbBody').innerHTML = `<p class="muted" style="font-size:13px">Pay <b>₹${c.amount_inr.toFixed(2)}</b> to <b>${esc(c.finder_name)}</b> (${c.points_used} pts · ${esc(c.tier_name)}).</p>
    <div class="qr-box">${c.qr_data_url ? `<img class="qr-img" alt="Cashback UPI QR" src="${c.qr_data_url}">` : ''}<div class="mono">${esc(c.upi_id)} · ₹${c.amount_inr.toFixed(2)}</div><a class="btn primary small" href="${esc(c.upi_link)}">Pay ₹${c.amount_inr.toFixed(2)} via UPI App</a></div>
    <div class="field" style="margin-top:12px"><label>12-digit UPI UTR / Transaction Reference (required to confirm paid)</label><input id="ownerCbUtr" placeholder="e.g. 436312345678"></div>
    <div class="field" style="margin-top:10px"><label>Notes (required if declining)</label><input id="ownerCbNotes" placeholder="Payment or decline note"></div>`;
  setErr('ownerCbErr', ''); $('ownerCbModal').classList.add('show');
}
async function decideOwnerCb(decision) {
  setErr('ownerCbErr', '');
  try {
    const r = await api('cashback/owner_pay', { method: 'POST', body: { reward_id: S.activeOwnerCb.reward_id, decision, utr_ref: ($('ownerCbUtr')?.value || '').trim(), notes: ($('ownerCbNotes')?.value || '').trim() } });
    closeModal('ownerCbModal'); toast(r.message); loadDashboard(); loadNotifications(true);
  } catch (e) { setErr('ownerCbErr', e); }
}
function openMatch(id) { S.activeMatch = id; go('matches'); }

// ---------- matches & verification ----------
async function loadMatches() {
  try {
    const r = await api('matches'); S.matches = r.matches;
    if (!S.matches.some(m => m.match_id === S.activeMatch)) S.activeMatch = S.matches[0]?.match_id ?? null;
    renderMatches();
  } catch (e) { $('matchDetail').innerHTML = `<div class="empty card">${esc(e.message)}</div>`; }
}
function renderMatches() {
  if (!S.matches.length) { $('matchPick').innerHTML = ''; $('matchDetail').innerHTML = '<div class="empty card">No AI matches yet. Submit a lost or found report and FindBack will look for candidates automatically.</div>'; return; }
  $('matchPick').innerHTML = S.matches.map(m => `<button data-id="${m.match_id}" class="${m.match_id === S.activeMatch ? 'active' : ''}"><b>${esc(m.lost.name)} · ${m.scores.total.toFixed(0)}%</b>${esc(m.lost.tracking_id)} ↔ ${esc(m.found.tracking_id)}<br>${badge(m.status)}</button>`).join('');
  $('matchPick').querySelectorAll('button').forEach(b => b.onclick = () => { S.activeMatch = +b.dataset.id; renderMatches(); });
  const m = S.matches.find(x => x.match_id === S.activeMatch), s = m.scores, w = m.weights;
  const thumb = (img, em) => `<div class="thumb">${img ? `<img alt="Item photo" src="${imgUrl(img)}">` : em}</div>`;
  const bar = (label, v, wt) => `<div class="bar-row"><span>${label} · ${Math.round(wt * 100)}%</span><div class="bar"><span style="width:${v ?? 0}%"></span></div><b class="mono">${v === null ? 'n/a' : v.toFixed(0) + '%'}</b></div>`;
  const line = (label, v, wt) => v === null ? `${label}: no photo on one report — weight redistributed<br>` : `${label}: ${v.toFixed(1)}% × ${wt.toFixed(2)} = ${(v * wt).toFixed(1)}%<br>`;
  let action;
  if (m.chat_unlocked) action = `<button class="btn success" onclick="chatFor(${m.match_id})">Ownership verified — open secure chat →</button>`;
  else if (m.status === 'locked' || m.status === 'restricted' || m.verification.status === 'failed') action = `<span class="status-lock">Claim Locked – Escalated to Admin. This claim cannot be retried by the claimant.</span>`;
  else if (m.role === 'owner' && m.can_verify) action = `<button class="btn primary" onclick="startQuiz(${m.match_id})">Start Private Ownership Verification →</button><span class="hint" style="align-self:center">Attempts remaining: ${m.verification.attempts_remaining}/1</span>`;
  else if (m.role === 'finder') action = `<span class="hint">Waiting for the owner to complete private ownership verification. Chat unlocks only after they pass.</span>`;
  else action = `<span class="hint">This match is no longer open for claims.</span>`;
  $('matchDetail').innerHTML = `
  <div class="card match-alert" style="margin-bottom:16px"><div style="display:flex;justify-content:space-between;gap:15px;align-items:center;flex-wrap:wrap"><div><div class="eyebrow" style="color:#92400E">Overall multi-modal score</div><div class="match-score">${s.total.toFixed(0)}%</div><p>${s.total >= 75 ? 'Strong' : 'Possible'} candidate across image, text and geographical proximity.</p></div><div class="badge amber">AI SUGGESTION · NOT PROOF</div></div></div>
  <div class="match-layout"><div class="card"><div class="eyebrow">Owner · ${esc(m.owner_label)}</div><div class="compare-item" style="margin-top:12px">${thumb(m.lost.image_id, '👛')}<div><h3 style="margin:0 0 4px">${esc(m.lost.name)}</h3><div class="muted" style="font-size:12px">Lost at ${esc(m.lost.location)}</div>${badge('potential', 'LOST REPORT')}</div></div><p>Public description: ${esc(m.lost.description)}</p><div class="hint">Tracking ID: <span class="mono">${esc(m.lost.tracking_id)}</span></div></div>
  <div class="card"><div class="eyebrow">Finder · ${m.chat_unlocked || m.role === 'admin' ? esc(m.finder_label) : 'identity masked'}</div><div class="compare-item" style="margin-top:12px">${thumb(m.found.image_id, '👛')}<div><h3 style="margin:0 0 4px">${esc(m.found.name)}</h3><div class="muted" style="font-size:12px">Found near ${esc(m.found.location)}</div>${badge('verified', 'FOUND REPORT')}</div></div><p>Tracking ID: <span class="mono">${esc(m.found.tracking_id)}</span></p><div class="hint">Finder: ${esc(m.finder_label)}${m.chat_unlocked ? '' : ' · masked'}</div></div></div>
  <div class="card" style="margin-top:16px"><h3>How the AI score is calculated</h3>${bar('Image', s.image, w.image)}${bar('Text', s.text, w.text)}${bar('Location', s.location, w.location)}
  <div class="formula">${line('Image', s.image, w.image)}${line('Text', s.text, w.text)}${line('Location', s.location, w.location)}<strong>Total weighted score = ${s.total.toFixed(1)}%</strong><br>Estimated proximity distance: <strong>${m.distance_km === null ? 'n/a (location not on map list)' : m.distance_km.toFixed(2) + ' km'}</strong></div>
  <div style="margin-top:17px;display:flex;gap:10px;flex-wrap:wrap">${action}</div></div>
  <div class="trust-banner"><div style="font-size:21px">🔒</div><div><strong>${m.chat_unlocked ? 'Ownership verified' : 'Finder identity stays private'}</strong><span>Chat and handover remain locked until the claimant passes all four private ownership checks.</span></div></div>`;
}
async function startQuiz(id) {
  try {
    const r = await api('verify/start', { method: 'POST', body: { match_id: id } });
    S.quiz = { id, ch: r.challenge };
    $('quizContent').innerHTML = r.challenge.mcq.map((q, i) => `<div style="margin:15px 0"><b style="font-size:13px">Q${i + 1}. ${esc(q.q)}</b>${q.options.map((o, k) => `<label class="quiz-option"><input type="radio" name="q${i}" value="${k}"> ${esc(o)}</label>`).join('')}</div>`).join('')
      + `<div class="field" style="margin-top:18px"><label>Q4. ${esc(r.challenge.text.q)} *</label><textarea id="uniqueClueAnswer" maxlength="200" placeholder="Enter one additional unique identifying detail (minimum 4 characters)"></textarea><span class="hint">This answer must identify a separate detail not covered in Questions 1–3.</span></div>`;
    setErr('quizErr', ''); $('quizSubmit').disabled = false; $('quizModal').classList.add('show');
  } catch (e) { toast(e.message); if (e.data?.locked) loadMatches(); }
}
async function submitQuiz() {
  const answers = S.quiz.ch.mcq.map((_, i) => document.querySelector(`input[name="q${i}"]:checked`)?.value);
  const text = $('uniqueClueAnswer').value.trim();
  if (answers.some(a => a === undefined) || text.length < 4) return setErr('quizErr', 'Answer all 3 multiple-choice questions and enter a unique detail of at least 4 characters.');
  if (!confirm('This is your ONLY attempt. A wrong answer locks the claim and sends it to an administrator. Submit?')) return;
  $('quizSubmit').disabled = true;
  try {
    const r = await api('verify/submit', { method: 'POST', body: { match_id: S.quiz.id, answers: answers.map(Number), text_answer: text } });
    closeModal('quizModal'); toast(r.message);
    await loadMatches(); loadNotifications(true);
    if (r.passed) { S.chatMatch = S.quiz.id; go('chat'); }
  } catch (e) { setErr('quizErr', e); if (e.data?.locked) { closeModal('quizModal'); loadMatches(); loadNotifications(true); } else $('quizSubmit').disabled = false; }
}

// ---------- chat & handover ----------
function stopChatPolling() { clearInterval(S.chatTimer); S.chatTimer = null; }
function chatFor(id) { S.chatMatch = id; go('chat'); }
async function loadChatView() {
  try { const r = await api('matches'); S.matches = r.matches; } catch (e) { return toast(e.message); }
  const open = S.matches.filter(m => m.chat_unlocked);
  $('chatPick').innerHTML = open.map(m => `<button data-id="${m.match_id}" class="${m.match_id === S.chatMatch ? 'active' : ''}"><b>${esc(m.lost.name)}</b>${esc(m.found.tracking_id)} · ${esc(m.role === 'owner' ? m.finder_label : m.owner_label)}</button>`).join('');
  $('chatPick').querySelectorAll('button').forEach(b => b.onclick = () => { S.chatMatch = +b.dataset.id; loadChatView(); });
  if (!open.length) { $('chatLocked').classList.remove('hidden'); $('chatUnlocked').classList.add('hidden'); $('chatStatus').textContent = 'LOCKED'; $('chatStatus').className = 'badge red'; return; }
  if (!open.some(m => m.match_id === S.chatMatch)) S.chatMatch = open[0].match_id;
  $('chatLocked').classList.add('hidden'); $('chatUnlocked').classList.remove('hidden');
  $('chatPick').querySelectorAll('button').forEach(b => b.classList.toggle('active', +b.dataset.id === S.chatMatch));
  $('chatbox').innerHTML = ''; S.chatLast = 0;
  await pollChat(); stopChatPolling(); S.chatTimer = setInterval(pollChat, 4000);
}
async function pollChat() {
  if (!S.chatMatch || S.chatBusy) return;
  S.chatBusy = true;
  try {
    const r = await api('chat/messages', { query: `&match_id=${S.chatMatch}&after=${S.chatLast}` });
    const box = $('chatbox'), stick = box.scrollTop + box.clientHeight >= box.scrollHeight - 30;
    let added = false;
    r.messages.forEach(m => {
      if (box.querySelector(`[data-mid="${m.id}"]`)) return;
      const d = document.createElement('div'); d.className = 'bubble' + (m.mine ? ' mine' : ''); d.dataset.mid = m.id; d.textContent = m.text;
      const sm = document.createElement('small'); sm.textContent = `${m.mine ? 'You' : m.sender} · ${fmt(m.sent_at)}`; d.appendChild(sm); box.appendChild(d); S.chatLast = Math.max(S.chatLast, m.id);
      added = true;
    });
    if (!box.children.length) box.innerHTML = '<div class="empty">Ownership verified. Say hello and agree on a safe public meetup.</div>', S.chatLast = 0;
    else if (box.querySelector('.empty') && added) box.querySelector('.empty').remove();
    if (stick || added) box.scrollTop = box.scrollHeight;
    const done = r.status === 'recovered';
    $('chatTitle').textContent = `${S.user.name} ↔ ${r.counterpart}`;
    $('chatStatus').textContent = done ? 'RECOVERED' : 'VERIFIED · UNLOCKED'; $('chatStatus').className = 'badge green';
    $('chatBadge').textContent = done ? 'RECOVERED' : 'VERIFIED';
    if (r.handover?.meetup_location && document.activeElement !== $('meetup')) $('meetup').value = r.handover.meetup_location;
    $('meetup').disabled = done;
    $('meetNote').textContent = (r.handover?.meetup_location ? 'Agreed: ' + r.handover.meetup_location + '. ' : '') + 'Keep the tracking ID ready: ' + r.tracking_id;
    $('chatInput').disabled = done; $('chatSendBtn').disabled = done;
    $('confirmBtn').disabled = done || !r.is_owner;
    $('confirmNote').textContent = done ? 'Handover completed ' + fmt(r.handover?.confirmed_at) + '.' : (r.is_owner ? 'Only you, the owner, can confirm receipt once you have the item.' : 'The owner confirms receipt after the handover.');
    renderHandoverRewardUI(r);
    if (S.unread > 0) loadNotifications(true);
  } catch (e) { if (e.status === 403 || e.status === 404) { stopChatPolling(); toast(e.message); } }
  finally { S.chatBusy = false; }
}
async function sendMessage() {
  const el = $('chatInput'), btn = $('chatSendBtn'), t = el.value.trim(); if (!t || btn.disabled) return;
  btn.disabled = true;
  try { const r = await api('chat/send', { method: 'POST', body: { match_id: S.chatMatch, text: t } }); el.value = ''; if (r.masked) toast('Personal emails were hidden for your privacy.'); await pollChat(); }
  catch (e) { toast(e.message); }
  finally { if ($('chatStatus').textContent !== 'RECOVERED') btn.disabled = false; }
}
async function saveMeetup() {
  try { await api('handover/meetup', { method: 'POST', body: { match_id: S.chatMatch, location: $('meetup').value } }); toast('Meetup location saved.'); pollChat(); } catch (e) { toast(e.message); }
}
async function confirmHandover() {
  if (!confirm('Confirm that you have received your item? This marks the item as recovered.')) return;
  const btn = $('confirmBtn'); btn.disabled = true;
  const payload = { match_id: S.chatMatch, location: $('meetup').value };
  if ($('rwAmount')) {
    const amt = parseFloat($('rwAmount').value || '0') || 0;
    if (amt > 0) {
      payload.reward_amount = amt;
      payload.reward_method = $('rwMethod')?.value || 'upi';
      payload.reward_upi = ($('rwUpi')?.value || '').trim();
      payload.reward_utr = ($('rwUtr')?.value || '').trim();
    }
  }
  try { const r = await api('handover/confirm', { method: 'POST', body: payload }); toast(r.message); await pollChat(); loadNotifications(true); }
  catch (e) { toast(e.message); btn.disabled = false; }
}
function renderHandoverRewardUI(r) {
  let box = $('handoverRewardBox');
  if (!box) {
    box = document.createElement('div');
    box.id = 'handoverRewardBox';
    const confirmBtn = $('confirmBtn');
    if (!confirmBtn) return;
    confirmBtn.parentNode.insertBefore(box, confirmBtn);
  }
  const done = r.status === 'recovered';
  const h = r.handover || {};
  const rwAmt = Number(h.reward_amount || 0);
  if (done) {
    box.innerHTML = rwAmt > 0
      ? `<div class="rw-box"><b>Thank-you reward: ₹${rwAmt.toFixed(2)} (${esc((h.reward_method || '').toUpperCase())})</b><div class="hint">${h.reward_upi ? 'UPI: ' + esc(h.reward_upi) + ' · ' : ''}${h.reward_utr ? 'UTR: ' + esc(h.reward_utr) : 'Status: ' + esc(h.reward_status || 'paid')}</div></div>`
      : '';
    return;
  }
  if (!r.is_owner) {
    if (box.dataset.mode === 'finder' && box.dataset.match === String(S.chatMatch)) {
      const st = $('finderRwStatus');
      if (st) st.innerHTML = rwAmt > 0 ? `Owner recorded thank-you reward: <b>₹${rwAmt.toFixed(2)} (${esc((h.reward_method || '').toUpperCase())})</b>${h.reward_utr ? ' · UTR: <span class="mono">' + esc(h.reward_utr) + '</span>' : ''}` : 'No optional reward recorded yet. +50 trust points are always awarded on handover.';
      return;
    }
    box.dataset.mode = 'finder'; box.dataset.match = String(S.chatMatch);
    box.innerHTML = `<div class="rw-box"><b style="font-size:12px">Your UPI ID for optional Owner reward</b>
      <div style="display:flex;gap:6px;margin-top:8px;flex-wrap:wrap"><input id="finderChatUpi" value="${esc(r.finder_upi || S.user?.upi_id || '')}" placeholder="e.g. finder@okicici" style="flex:1;min-width:160px;border:1px solid #CBD5E1;border-radius:9px;padding:8px">
      <button class="btn outline small" type="button" onclick="saveFinderUpi('finderChatUpi')">Save UPI</button></div>
      <div class="hint" id="finderRwStatus" style="margin-top:6px">${rwAmt > 0 ? `Owner recorded thank-you reward: <b>₹${rwAmt.toFixed(2)} (${esc((h.reward_method || '').toUpperCase())})</b>` : 'Optional: add your UPI ID if the owner wishes to send a thank-you reward.'}</div></div>`;
    return;
  }
  if (box.dataset.mode === 'owner' && box.dataset.match === String(S.chatMatch)) {
    if (r.finder_upi && $('rwUpi') && !$('rwUpi').value && document.activeElement !== $('rwUpi')) $('rwUpi').value = r.finder_upi;
    return;
  }
  box.dataset.mode = 'owner'; box.dataset.match = String(S.chatMatch);
  const initAmt = rwAmt > 0 ? rwAmt : 0;
  const initMethod = h.reward_method && h.reward_method !== 'none' ? h.reward_method : 'upi';
  const initUpi = h.reward_upi || r.finder_upi || '';
  const ft = r.finder_tier || {};
  const tierHint = ft.eligible ? `Finder loyalty: ${ft.tier} (${r.finder_points} pts · ₹${Number(ft.rate || 0).toFixed(2)}/pt)` : `Finder currently has ${r.finder_points || 0} pts (+50 on this handover)`;
  box.innerHTML = `<div class="rw-box"><b style="font-size:12px">Optional Finder Thank-You Reward (Owner Pays via UPI / Cash)</b>
    <div class="hint">${esc(tierHint)}. +50 trust points are always awarded on handover.</div>
    <div class="rw-chips"><button type="button" onclick="setRwPreset(0)">None (₹0)</button><button type="button" onclick="setRwPreset(25)">₹25</button><button type="button" onclick="setRwPreset(50)">₹50</button><button type="button" onclick="setRwPreset(100)">₹100</button></div>
    <div class="form-grid" style="gap:8px;margin-top:6px">
      <div class="field"><label>Amount (₹)</label><input id="rwAmount" type="number" min="0" max="50000" step="1" value="${initAmt}" oninput="onRwChange()"></div>
      <div class="field"><label>Method</label><select id="rwMethod" onchange="onRwChange()"><option value="upi" ${initMethod === 'upi' ? 'selected' : ''}>UPI QR / App</option><option value="cash" ${initMethod === 'cash' ? 'selected' : ''}>Cash at meetup</option></select></div>
    </div>
    <div id="rwUpiWrap" class="${initAmt > 0 && initMethod === 'upi' ? '' : 'hidden'}" style="margin-top:8px">
      <div class="field"><label>Finder UPI ID</label><div style="display:flex;gap:6px"><input id="rwUpi" value="${esc(initUpi)}" placeholder="e.g. finder@okicici"><button type="button" class="btn outline small" onclick="loadHandoverQr()">Show QR</button></div></div>
      <div id="rwQrArea"></div>
      <div class="field" style="margin-top:8px"><label>UPI Reference / UTR (after paying)</label><input id="rwUtr" value="${esc(h.reward_utr || '')}" placeholder="12-digit UTR (optional)"></div>
    </div>
    <div id="rwSaveRow" class="${initAmt > 0 ? '' : 'hidden'}" style="margin-top:8px;display:flex;gap:8px;align-items:center"><button type="button" class="btn outline small" onclick="saveHandoverReward()">Save Reward</button><span class="hint" id="rwSavedNote">${rwAmt > 0 ? `Saved: ₹${rwAmt.toFixed(2)}` : ''}</span></div>
  </div>`;
  if (initAmt > 0 && initMethod === 'upi' && initUpi) loadHandoverQr();
}
function setRwPreset(val) {
  if (!$('rwAmount')) return;
  $('rwAmount').value = val;
  document.querySelectorAll('#handoverRewardBox .rw-chips button').forEach(b => b.classList.toggle('active', b.textContent.includes('₹' + val)));
  onRwChange();
}
function onRwChange() {
  const amt = parseFloat($('rwAmount')?.value || '0') || 0;
  const method = $('rwMethod')?.value || 'upi';
  $('rwUpiWrap')?.classList.toggle('hidden', !(amt > 0 && method === 'upi'));
  $('rwSaveRow')?.classList.toggle('hidden', !(amt > 0));
  if (amt > 0 && method === 'upi' && ($('rwUpi')?.value || '').trim()) loadHandoverQr();
  else if ($('rwQrArea')) $('rwQrArea').innerHTML = '';
}
async function loadHandoverQr() {
  const amt = parseFloat($('rwAmount')?.value || '0') || 0;
  const upi = ($('rwUpi')?.value || '').trim();
  const area = $('rwQrArea'); if (!area || amt <= 0) return;
  try {
    const r = await api('handover/upi_qr', { query: `&match_id=${S.chatMatch}&amount=${encodeURIComponent(amt)}&upi_id=${encodeURIComponent(upi)}` });
    area.innerHTML = `<div class="qr-box">${r.qr_data_url ? `<img class="qr-img" alt="UPI Payment QR" src="${r.qr_data_url}">` : ''}<div class="mono">${esc(r.upi_id)} · ₹${r.amount.toFixed(2)}</div><a class="btn primary small" href="${esc(r.upi_link)}">Pay ₹${r.amount.toFixed(2)} via UPI App</a></div>`;
  } catch (e) { area.innerHTML = `<div class="err">${esc(e.message)}</div>`; }
}
async function saveHandoverReward() {
  const amt = parseFloat($('rwAmount')?.value || '0') || 0;
  try {
    const r = await api('handover/reward', { method: 'POST', body: { match_id: S.chatMatch, location: $('meetup').value, reward_amount: amt, reward_method: $('rwMethod').value, reward_upi: ($('rwUpi')?.value || '').trim(), reward_utr: ($('rwUtr')?.value || '').trim() } });
    toast(r.message); pollChat();
  } catch (e) { toast(e.message); }
}

// ---------- admin ----------
async function loadAdmin() {
  try {
    const tabs = $('adminTabs');
    if (tabs && !tabs.querySelector('[data-t="cashback"]')) {
      const btn = document.createElement('button');
      btn.dataset.t = 'cashback'; btn.textContent = 'Cashback rewards';
      btn.onclick = () => adminTab('cashback');
      tabs.appendChild(btn);
    }
    const r = await api('admin/overview'); const k = r.kpi;
    $('kReports').textContent = k.reports; $('kMatches').textContent = k.matches; $('kFlags').textContent = k.flagged; $('kRecovered').textContent = k.recovered;
    adminTab(S.adminTab);
  } catch (e) { toast(e.message); }
}
function adminTab(t) {
  S.adminTab = t;
  document.querySelectorAll('#adminTabs button').forEach(b => b.classList.toggle('active', b.dataset.t === t));
  const P = $('adminPanel'); P.innerHTML = '<div class="empty">Loading…</div>';
  const table = (head, body) => `<table class="data-table"><thead><tr>${head.map(h => `<th>${h}</th>`).join('')}</tr></thead><tbody>${body || `<tr><td colspan="${head.length}" class="empty">Nothing here yet.</td></tr>`}</tbody></table>`;
  const run = {
    reviews: async () => { const r = await api('admin/reviews'); S.reviews = r.reviews;
      return table(['Claim / Tracking ID', 'Claimant', 'Reason', 'Status', 'Action'], r.reviews.map(x => `<tr><td class="mono">${esc(x.found_tracking)}<br>vs ${esc(x.lost_tracking)}<br>${esc(x.total_score)}% AI score</td><td>${esc(x.claimant)}<br><span class="hint">${esc(x.claimant_email)}</span></td><td>${esc(x.reason)}${x.notes ? `<br><span class="hint">Admin note: ${esc(x.notes)}</span>` : ''}</td><td>${badge(x.decision === 'pending' ? 'locked' : x.decision === 'cleared' ? 'verified' : 'restricted', x.decision === 'pending' ? 'FLAGGED' : x.decision)}</td><td>${x.decision === 'pending' && ['locked', 'restricted'].includes(x.match_status) ? `<div class="btn-row"><button class="btn danger small" onclick="decide(${x.review_id},'restricted')">Keep locked</button><button class="btn outline small" onclick="decide(${x.review_id},'cleared')">Review / clear</button></div>` : `Resolved${x.decided_at ? '<br><span class="hint">' + fmt(x.decided_at) + '</span>' : ''}`}</td></tr>`).join('')); },
    matches: async () => { const r = await api('admin/matches'); return table(['Match', 'Lost', 'Found', 'Image', 'Text', 'Location', 'Total', 'Status'], r.matches.map(m => `<tr><td>#${m.match_id}</td><td class="mono">${esc(m.lost_tracking)}<br>${esc(m.lost_name)}</td><td class="mono">${esc(m.found_tracking)}<br>${esc(m.found_name)}</td><td>${m.image_score ?? 'n/a'}</td><td>${m.text_score}</td><td>${m.location_score}</td><td><b>${m.total_score}%</b></td><td>${badge(m.status)}</td></tr>`).join('')); },
    items: async () => { const r = await api('admin/items'); return table(['Tracking ID', 'Type', 'Item', 'Reporter', 'Location', 'Status', 'Action'], r.items.map(i => `<tr><td class="mono">${esc(i.tracking_id)}</td><td>${esc(i.type)}</td><td>${esc(i.item_name)}</td><td>${esc(i.reporter)}</td><td>${esc(i.location)}</td><td>${badge(i.status)}</td><td>${i.status === 'active' ? `<button class="btn danger small" onclick="itemStatus(${i.item_id},'closed')">Close</button>` : i.status === 'closed' ? `<button class="btn outline small" onclick="itemStatus(${i.item_id},'active')">Reopen</button>` : '—'}</td></tr>`).join('')); },
    users: async () => { const r = await api('admin/users'); return table(['User', 'Email', 'Role', 'Reports', 'Trust', 'Status', 'Action'], r.users.map(u => `<tr><td>${esc(u.name)}</td><td>${esc(u.email)}</td><td>${esc(u.role)}</td><td>${u.reports}</td><td>${u.trust_points}</td><td>${badge(u.status === 'active' ? 'verified' : 'restricted', u.status)}</td><td>${u.role === 'admin' ? '—' : u.status === 'active' ? `<button class="btn danger small" onclick="userStatus(${u.user_id},'suspended')">Suspend</button>` : `<button class="btn outline small" onclick="userStatus(${u.user_id},'active')">Reactivate</button>`}</td></tr>`).join('')); },
    audit: async () => { const r = await api('admin/audit'); const c = { danger: '#EF4444', success: '#10B981', warning: '#F59E0B', info: '#2563EB' }, b = { danger: 'red', success: 'green', warning: 'amber', info: 'blue' };
      return r.logs.length ? r.logs.map(a => `<div class="audit"><span class="dot" style="background:${c[a.severity]}"></span><div style="flex:1"><b>${esc(a.action)}</b> · ${esc(a.details)}<div class="hint" style="margin-top:4px">${esc(a.created_at)} · ${esc(a.actor || 'system')}${a.ip_address ? ' · ' + esc(a.ip_address) : ''}</div></div><span class="badge ${b[a.severity]}">${esc(a.severity.toUpperCase())}</span></div>`).join('') : '<div class="empty">No activity recorded yet.</div>'; },
    cashback: async () => { const r = await api('admin/cashback');
      return table(['Claim', 'Finder', 'Owner', 'Tier / Points', 'Amount', 'UPI ID', 'Status', 'UTR'], r.claims.map(c => `<tr><td class="mono">#${c.reward_id}<br><span class="hint">${fmt(c.created_at)}</span></td><td>${esc(c.finder_name)}<br><span class="hint">${esc(c.finder_email)}</span></td><td>${esc(c.owner_name || '—')}<br><span class="mono">${esc(c.lost_tracking || '')}</span></td><td>${esc(c.tier_name)}<br>${c.points_used} pts @ ₹${c.rate_per_pt.toFixed(2)}</td><td><b>₹${c.amount_inr.toFixed(2)}</b></td><td class="mono">${esc(c.upi_id)}</td><td>${badge(c.status === 'paid' ? 'verified' : c.status === 'rejected' ? 'restricted' : 'potential', c.status)}</td><td class="mono">${esc(c.utr_ref || '—')}</td></tr>`).join('')); },
  };
  run[t]().then(h => { if (S.adminTab === t) P.innerHTML = h; }).catch(e => P.innerHTML = `<div class="empty">${esc(e.message)}</div>`);
}
function decide(id, d) {
  S.decide = { id, d }; $('decideTitle').textContent = d === 'cleared' ? 'Clear flagged claim' : 'Keep claim restricted';
  $('decideText').textContent = d === 'cleared' ? 'Manual override: the claimant gets secure chat access. This is permanently recorded in the audit log.' : 'The claim stays locked for the claimant. This decision is recorded in the audit log.';
  $('decideNotes').value = ''; setErr('decideErr', ''); $('decideModal').classList.add('show');
}
async function submitDecision() {
  try { const r = await api('admin/review', { method: 'POST', body: { review_id: S.decide.id, decision: S.decide.d, notes: $('decideNotes').value } }); closeModal('decideModal'); toast(r.message); loadAdmin(); }
  catch (e) { setErr('decideErr', e); }
}
async function userStatus(id, st) { if (!confirm(`Set this user to "${st}"?`)) return; try { toast((await api('admin/user_status', { method: 'POST', body: { user_id: id, status: st } })).message); loadAdmin(); } catch (e) { toast(e.message); } }
async function itemStatus(id, st) { try { toast((await api('admin/item_status', { method: 'POST', body: { item_id: id, status: st } })).message); loadAdmin(); } catch (e) { toast(e.message); } }

// ---------- boot ----------
document.querySelectorAll('#adminTabs button').forEach(b => b.onclick = () => adminTab(b.dataset.t));
$('lostForm').addEventListener('submit', e => submitReport('lost', e));
$('foundForm').addEventListener('submit', e => submitReport('found', e));
document.addEventListener('click', () => { if (S.notifOpen) { S.notifOpen = false; renderNav(); } });
document.addEventListener('keydown', e => { if (e.key === 'Escape') { document.querySelectorAll('.modal-backdrop.show').forEach(m => m.classList.remove('show')); if (S.notifOpen) { S.notifOpen = false; renderNav(); } } });
(async function init() {
  setNow(); renderNav();
  try { const r = await api('auth/me'); S.csrf = r.csrf; S.user = r.user; } catch (e) { toast(e.message); }
  renderNav(); loadMeta(); loadFeed();
  if (S.user) { startNotifPolling(); go(S.user.role === 'admin' ? 'admin' : 'dashboard'); }
})();
