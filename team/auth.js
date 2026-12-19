/* Laloo team portal sign-in.
   Uses the same Supabase sign-in as admin.html (shared session key "laloo_admin").
   Access: admins, and people who joined with a viewer invite link. Viewers can only look:
   the database gives them no extra rights, the portal itself shows public data only. */
(function () {
  'use strict';
  var SB_URL = 'https://tizfdnsjhhepxnqqrzuk.supabase.co';
  var SB_KEY = 'sb_publishable_DcfxBTRo0n2m1go5_yYjkw_qNzD6ie6';
  var KEY = 'laloo_admin', INVITE = 'laloo_team_invite';
  var BACK = location.origin + '/team/';
  var $ = function (id) { return document.getElementById(id); };
  var S = null, mode = 'signin';

  try { S = JSON.parse(localStorage.getItem(KEY) || 'null'); } catch (e) {}
  function jwtEmail(t) { try { return JSON.parse(atob(t.split('.')[1].replace(/-/g, '+').replace(/_/g, '/'))).email || ''; } catch (e) { return ''; } }
  function save(d) {
    S = { access_token: d.access_token, refresh_token: d.refresh_token,
      expires_at: +d.expires_at || Math.floor(Date.now() / 1000) + (+d.expires_in || 3600) };
    S.email = (d.user && d.user.email) || jwtEmail(S.access_token);
    try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) {}
  }
  function clearSession() { S = null; try { localStorage.removeItem(KEY); } catch (e) {} }
  function getInvite() { try { return localStorage.getItem(INVITE) || ''; } catch (e) { return ''; } }
  function setInvite(v) { try { v ? localStorage.setItem(INVITE, v) : localStorage.removeItem(INVITE); } catch (e) {} }

  async function call(path, opts) {
    opts = opts || {};
    var h = { apikey: SB_KEY, 'Content-Type': 'application/json' };
    if (opts.auth && S) h.Authorization = 'Bearer ' + S.access_token;
    var r;
    try { r = await fetch(SB_URL + path, { method: opts.method || 'POST', headers: h, body: opts.body ? JSON.stringify(opts.body) : null }); }
    catch (e) { throw new Error('No internet connection. Try again in a moment.'); }
    var t = await r.text(), d = {};
    try { d = t ? JSON.parse(t) : {}; } catch (e) { d = t; }
    if (!r.ok) throw new Error((d && (d.error_description || d.msg || d.message)) || 'Something went wrong. Try again.');
    return d;
  }
  async function fresh() {
    if (S && Date.now() / 1000 > S.expires_at - 60) {
      try { save(await call('/auth/v1/token?grant_type=refresh_token', { body: { refresh_token: S.refresh_token } })); }
      catch (e) { clearSession(); throw new Error('Your session ended. Please sign in again.'); }
    }
  }
  async function rpc(name, body) { await fresh(); return call('/rest/v1/rpc/' + name, { auth: true, body: body || {} }); }

  /* ---------- screens ---------- */
  function msg(t, isErr) { var m = $('g-msg'); m.textContent = t || ''; m.className = 'small' + (isErr ? ' err' : ''); }
  function setMode(m) {
    mode = m;
    var signup = m === 'signup', reset = m === 'newpw';
    $('g-pw2-wrap').hidden = !(signup || reset);
    $('g-email').closest('form').querySelector('label[for="g-email"]').hidden = reset;
    $('g-email').hidden = reset;
    $('g-pw').autocomplete = (signup || reset) ? 'new-password' : 'current-password';
    $('g-go').textContent = signup ? 'Create account' : reset ? 'Save new password' : 'Sign in';
    $('gate-title').textContent = signup ? 'Welcome to Laloo' : reset ? 'Choose a new password' : 'Team portal';
    $('gate-lead').textContent = signup
      ? 'Pick the email and password you want to use. Your password stays with you; nobody else sees it.'
      : reset ? 'Use at least 8 characters.'
      : 'Sign in to see the site, the code, the designs and the jobs. Everything here is view only.';
    $('g-switch').textContent = signup ? 'Already have an account? Sign in' : 'New here? Create your account';
    $('g-switch').hidden = reset || (!signup && !getInvite());
    $('g-forgot').hidden = signup || reset;
    msg('');
  }
  function showGate(m, note, isErr) {
    $('app').hidden = true; $('gate').hidden = false;
    setMode(m || (getInvite() ? 'signup' : 'signin'));
    if (note) msg(note, isErr);
  }
  async function enter() {
    var invite = getInvite();
    if (invite) {
      try { await rpc('laloo_claim_viewer_invite', { p_token: invite }); setInvite(''); }
      catch (e) { setInvite(''); clearSession(); return showGate('signin', e.message, true); }
    }
    var role = await rpc('laloo_team_role');
    if (role !== 'admin' && role !== 'viewer') {
      clearSession();
      return showGate('signin', 'This account does not have access yet. Ask Uzay for an invite link.', true);
    }
    $('gate').hidden = true; $('app').hidden = false;
    $('me').textContent = S.email || '';
    window.LalooPortal.start();
  }

  /* ---------- actions ---------- */
  $('gate-form').addEventListener('submit', async function (e) {
    e.preventDefault();
    var email = $('g-email').value.trim(), pw = $('g-pw').value, pw2 = $('g-pw2').value;
    if ((mode === 'signup' || mode === 'newpw') && pw.length < 8) return msg('Use at least 8 characters for the password.', true);
    if ((mode === 'signup' || mode === 'newpw') && pw !== pw2) return msg('The two passwords are not the same.', true);
    if (mode !== 'newpw' && !email) return msg('Enter your email.', true);
    $('g-go').disabled = true;
    try {
      if (mode === 'signin') {
        save(await call('/auth/v1/token?grant_type=password', { body: { email: email, password: pw } }));
        await enter();
      } else if (mode === 'signup') {
        var d = await call('/auth/v1/signup?redirect_to=' + encodeURIComponent(BACK), { body: { email: email, password: pw } });
        if (d.access_token) { save(d); await enter(); }
        else { setMode('signin'); msg('Check your inbox and tap the confirmation link. Then sign in here with the same email and password.'); }
      } else if (mode === 'newpw') {
        await fresh();
        await call('/auth/v1/user', { method: 'PUT', auth: true, body: { password: pw } });
        await enter();
      }
    } catch (err) {
      var t = String(err.message || '');
      if (/already registered/i.test(t)) { setMode('signin'); msg('This email already has an account. Sign in with it below.', true); }
      else if (/invalid login/i.test(t)) msg('Email or password is not right.', true);
      else msg(t, true);
    } finally { $('g-go').disabled = false; }
  });
  $('g-switch').addEventListener('click', function () { setMode(mode === 'signup' ? 'signin' : 'signup'); });
  $('g-forgot').addEventListener('click', async function () {
    var email = $('g-email').value.trim();
    if (!email) return msg('Type your email first, then tap Forgot password.', true);
    try { await call('/auth/v1/recover?redirect_to=' + encodeURIComponent(BACK), { body: { email: email } }); msg('If that email has an account, a reset link is on its way.'); }
    catch (err) { msg(err.message, true); }
  });
  $('signout').addEventListener('click', async function () {
    try { if (S) await call('/auth/v1/logout', { auth: true }); } catch (e) {}
    clearSession(); showGate('signin');
  });

  /* ---------- start ---------- */
  (async function boot() {
    // Invite link: laloo.org/team/?invite=...  (kept on this device until used, then removed from the address bar)
    var q = new URLSearchParams(location.search);
    if (q.get('invite')) { setInvite(q.get('invite')); history.replaceState(null, '', location.pathname + location.hash); }
    // Links from Supabase emails land here with tokens in the address
    var type = '';
    if (/access_token|error/.test(location.hash)) {
      var h = new URLSearchParams(location.hash.slice(1));
      history.replaceState(null, '', location.pathname);
      if (h.get('error')) return showGate('signin', (h.get('error_description') || 'That link did not work.').replace(/\+/g, ' '), true);
      save(Object.fromEntries(h));
      type = h.get('type') || '';
    }
    if (type === 'recovery') return showGate('newpw');
    if (!S) return showGate();
    try { await enter(); } catch (e) { clearSession(); showGate('signin', e.message, true); }
  })();
})();
