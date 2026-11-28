// Sign-in (AUTH-1), browser side: the sign-in screen (passkey, password, smartcard demo), the user
// menu in the header (own passkeys, sign out) and the administrator's user list. The server decides
// every permission (ui/server/auth.mjs); this file only hides what the role cannot use.
// With CASSINI_AUTH unset the server answers { auth: false } and none of this appears.
import { esc } from './fmt.js'

const day = (iso) => new Date(iso).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })

const ALL = ['read', 'tents', 'write', 'nodes', 'users']
let me = { auth: false, user: null, perms: ALL }

export const can = (perm) => me.perms.includes(perm)
export const role = () => me.user?.role || null

const KEY_ICON = '<svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true"><circle cx="8" cy="12" r="4" fill="none" stroke="currentColor" stroke-width="2"/><path d="M12 12h9m-3 0v3m-3-3v2" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>'
const CARD_ICON = '<svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2" fill="none" stroke="currentColor" stroke-width="2"/><rect x="6" y="9" width="5" height="4" rx="1" fill="currentColor"/></svg>'

// ---------------------------------------------------------------- server calls
async function call(url, body) {
  const r = await fetch(url, {
    method: body === undefined ? 'GET' : 'POST',
    headers: body === undefined ? {} : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
    cache: 'no-store',
  })
  const j = await r.json().catch(() => ({}))
  if (!r.ok) throw Object.assign(new Error(j.error || `server answered ${r.status}`), { status: r.status, body: j })
  return j
}

// WebAuthn sends ArrayBuffers; the server speaks base64url.
const toBuf = (s) => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/') + '='.repeat((4 - (s.length % 4)) % 4)), (c) => c.charCodeAt(0)).buffer
const toB64u = (b) => btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')

function passkeyProblem(rpId) {
  if (!window.PublicKeyCredential) return 'This browser does not support passkeys.'
  if (location.hostname !== rpId) return `Passkeys work on ${rpId} only. <a href="${location.protocol}//${rpId}:${location.port}${location.pathname}">Open the console on ${rpId}</a>.`
  return null
}
// A cancelled or timed-out browser prompt is not an error worth a red line.
const cancelled = (e) => e?.name === 'NotAllowedError' || e?.name === 'AbortError'

async function passkeySignIn() {
  const o = await call('/api/auth/passkey/login/options', {})
  const cred = await navigator.credentials.get({
    publicKey: { challenge: toBuf(o.challenge), rpId: o.rpId, timeout: o.timeout, userVerification: o.userVerification, allowCredentials: [] },
  })
  const r = cred.response
  return call('/api/auth/passkey/login/verify', {
    id: cred.id,
    response: {
      clientDataJSON: toB64u(r.clientDataJSON),
      authenticatorData: toB64u(r.authenticatorData),
      signature: toB64u(r.signature),
      userHandle: r.userHandle ? toB64u(r.userHandle) : null,
    },
  })
}

async function passkeyAdd(label) {
  const o = await call('/api/auth/passkey/register/options', {})
  const cred = await navigator.credentials.create({
    publicKey: {
      ...o,
      challenge: toBuf(o.challenge),
      user: { ...o.user, id: toBuf(o.user.id) },
      excludeCredentials: o.excludeCredentials.map((c) => ({ ...c, id: toBuf(c.id) })),
    },
  })
  return call('/api/auth/passkey/register/verify', {
    id: cred.id,
    label,
    response: { clientDataJSON: toB64u(cred.response.clientDataJSON), attestationObject: toB64u(cred.response.attestationObject) },
  })
}

// ---------------------------------------------------------------- sign-in screen
function gateHtml(setup) {
  const head = `<img class="gate-logo" src="/brand/polaris-lockup.svg" alt="Polaris" width="190" height="40">`
  if (setup) {
    return `${head}<h1>Create the administrator</h1><p class="gate-sub">First start. Accounts are stored on this computer only.</p>
      <form class="gate-form" data-setup>
        <label>Name<input name="display" autocomplete="name" required maxlength="60"></label>
        <label>Username<input name="username" autocomplete="username" required pattern="[a-z0-9][a-z0-9._\\-]{1,31}" title="Lower-case letters, digits, dot, dash or underscore"></label>
        <label>Password<input name="password" type="password" autocomplete="new-password" required minlength="10"><small>At least 10 characters.</small></label>
        <button class="pri" type="submit">Create and sign in</button>
      </form><p class="gate-err" role="alert"></p>`
  }
  return `${head}<h1>Sign in</h1><p class="gate-sub">Galați officer console</p>
    <button class="pri gate-wide" type="button" data-pk>${KEY_ICON}Sign in with a passkey</button>
    <p class="gate-or"><span>or</span></p>
    <form class="gate-form" data-pw>
      <label>Username<input name="username" autocomplete="username" required autocapitalize="none" spellcheck="false"></label>
      <label>Password<input name="password" type="password" autocomplete="current-password" required></label>
      <button type="submit">Sign in</button>
    </form>
    <button class="gate-wide gate-sc" type="button" data-sc>${CARD_ICON}Use a smartcard<span class="tg">DEMO</span></button>
    <p class="gate-err" role="alert"></p>`
}

// The smartcard flow as it would run in a deployment. Nothing here reads a card: the PIN is never
// sent, and the server's smartcard endpoint always answers "not active in this build".
const SMARTCARD = `<img class="gate-logo" src="/brand/polaris-lockup.svg" alt="Polaris" width="190" height="40">
  <h1>Smartcard <span class="tg">DEMO · NOT ACTIVE</span></h1>
  <ol class="sc-steps">
    <li><b>Insert your card</b> in the reader.</li>
    <li><b>Enter the card PIN.</b> It stays on the card; the card signs the sign-in request.</li>
    <li><b>The console checks the certificate</b> against its issuer and revocation list, then opens your account.</li>
  </ol>
  <p class="sc-cards">Romanian electronic identity card (CEI) · PIV / CAC · PKCS#11 tokens</p>
  <form class="gate-form" data-sc-form>
    <label>Card PIN<input name="pin" type="password" inputmode="numeric" autocomplete="off" maxlength="8"></label>
    <div class="btns"><button class="pri" type="submit">Continue</button><button type="button" data-back>Back</button></div>
  </form>
  <p class="gate-err" role="alert"></p>`

function showGate(state) {
  document.body.classList.add('locked')
  const gate = document.createElement('main')
  gate.className = 'gate'
  gate.innerHTML = `<div class="gate-card">${gateHtml(state.setup)}</div>`
  document.body.append(gate)
  const card = gate.firstElementChild
  const err = (html) => { card.querySelector('.gate-err').innerHTML = html || '' }
  const busy = (on) => card.querySelectorAll('button, input').forEach((x) => { x.disabled = on })

  return new Promise((resolve) => {
    const done = (j) => {
      gate.remove()
      document.body.classList.remove('locked')
      resolve(j)
    }
    const run = async (fn) => {
      err('')
      busy(true)
      try {
        done(await fn())
      } catch (e) {
        busy(false)
        if (!cancelled(e)) err(esc(e.message))
      }
    }
    card.addEventListener('submit', (e) => {
      e.preventDefault()
      const f = Object.fromEntries(new FormData(e.target))
      if (e.target.matches('[data-setup]')) run(() => call('/api/auth/setup', f))
      if (e.target.matches('[data-pw]')) run(() => call('/api/auth/login', f))
      if (e.target.matches('[data-sc-form]')) {
        e.target.reset()
        busy(true)
        call('/api/auth/smartcard', {}).catch((x) => { busy(false); err(`${esc(x.message)} Use a passkey or your password.`) })
      }
    })
    card.addEventListener('click', (e) => {
      if (e.target.closest('[data-pk]')) {
        const problem = passkeyProblem(state.rpId)
        if (problem) return err(problem)
        run(passkeySignIn)
      }
      if (e.target.closest('[data-sc]')) {
        card.innerHTML = SMARTCARD
        card.querySelector('input').focus()
      }
      if (e.target.closest('[data-back]')) {
        card.innerHTML = gateHtml(false)
        card.querySelector('[data-pk]').focus()
      }
    })
    card.querySelector('input:not([disabled]), button').focus()
  })
}

// ---------------------------------------------------------------- session
// Resolves once the console may load: at once when auth is off, after sign-in when it is on.
export async function session() {
  let j
  try {
    j = await call('/api/auth/me')
  } catch (e) {
    if (e.status !== 401) return me // server without the auth route (older build): behave as before
    j = await showGate(e.body)
    j = await call('/api/auth/me')
  }
  if (j.auth === false) return me
  me = { auth: true, user: j.user, perms: j.user.perms, rpId: j.rpId }
  // A session that ends (expiry, account removed, server restart) sends the officer back to sign-in.
  const f = window.fetch.bind(window)
  window.fetch = async (...a) => {
    const r = await f(...a)
    if (r.status === 401 && new URL(r.url, location.href).origin === location.origin) location.reload()
    return r
  }
  mountMenu()
  return me
}

// ---------------------------------------------------------------- header menu
function mountMenu() {
  const u = me.user
  const box = document.createElement('details')
  box.className = 'who'
  box.innerHTML = `<summary aria-label="Account: ${esc(u.display)}, ${esc(u.roleLabel)}"><span class="who-name">${esc(u.display)}</span><span class="tg">${esc(u.roleLabel.toUpperCase())}</span></summary><div class="who-pop"></div>`
  document.querySelector('.top').append(box)
  const pop = box.querySelector('.who-pop')
  let keys = []
  let msg = ''

  const paint = () => {
    pop.innerHTML = `<p class="who-id"><b>${esc(u.display)}</b><small>${esc(u.username)} · ${esc(u.roleLabel)}</small></p>
      <h4 class="lbl">Passkeys</h4>
      ${keys.length ? `<ul class="who-keys">${keys.map((k) => `<li><span>${esc(k.label)}<small>Added ${day(k.created)}${k.last_used ? ` · used ${day(k.last_used)}` : ''}</small></span><button type="button" class="sm" data-pk-del="${esc(k.id)}" aria-label="Remove ${esc(k.label)}">Remove</button></li>`).join('')}</ul>` : '<p class="quiet">None yet.</p>'}
      <button type="button" data-pk-add>${KEY_ICON}Add a passkey</button>
      ${msg ? `<p class="note warn" role="alert">${msg}</p>` : ''}
      <div class="who-foot">${can('users') ? '<button type="button" data-users>Users</button>' : ''}<button type="button" data-out>Sign out</button></div>`
  }
  const refresh = async () => {
    keys = (await call('/api/auth/passkeys').catch(() => ({ passkeys: [] }))).passkeys
    paint()
  }
  box.addEventListener('toggle', () => { if (box.open) { msg = ''; refresh() } })
  document.addEventListener('click', (e) => { if (box.open && !box.contains(e.target)) box.open = false })
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && box.open) { box.open = false; box.querySelector('summary').focus() } })

  pop.addEventListener('click', async (e) => {
    const t = e.target.closest('button')
    if (!t) return
    msg = ''
    try {
      if (t.matches('[data-pk-add]')) {
        const problem = passkeyProblem(me.rpId)
        if (problem) throw Object.assign(new Error(), { html: problem })
        const label = prompt('Name this passkey (for example "Work laptop" or "Phone")', '')
        if (label === null) return
        keys = (await passkeyAdd(label)).passkeys
      }
      if (t.matches('[data-pk-del]') && confirm('Remove this passkey? You can add it again later.')) {
        keys = (await call('/api/auth/passkeys/delete', { id: t.dataset.pkDel })).passkeys
      }
      if (t.matches('[data-out]')) {
        await call('/api/auth/logout', {})
        location.reload()
        return
      }
      if (t.matches('[data-users]')) {
        box.open = false
        openUsers()
        return
      }
    } catch (x) {
      if (!cancelled(x)) msg = x.html || esc(x.message)
    }
    paint()
  })
}

// ---------------------------------------------------------------- administrator: users
async function openUsers() {
  let dlg = document.querySelector('dialog.users')
  if (!dlg) {
    dlg = document.createElement('dialog')
    dlg.className = 'users'
    dlg.setAttribute('aria-labelledby', 'users-h')
    document.body.append(dlg)
  }
  let data = await call('/api/auth/users')
  let msg = ''
  const roleOpts = (cur) => Object.entries(data.roles).map(([k, r]) => `<option value="${k}"${k === cur ? ' selected' : ''}>${esc(r.label)}</option>`).join('')
  const paint = () => {
    dlg.innerHTML = `<div class="dt"><h2 id="users-h">Users</h2><button type="button" class="sm" data-close>Close</button></div>
      <table class="utab"><thead><tr><th>Name</th><th>Username</th><th>Role</th><th>Passkeys</th><th></th></tr></thead><tbody>
      ${data.users.map((u) => `<tr><td>${esc(u.display)}</td><td>${esc(u.username)}</td>
        <td><select data-role="${esc(u.username)}" aria-label="Role of ${esc(u.username)}">${roleOpts(u.role)}</select></td>
        <td>${u.passkeys}</td>
        <td>${u.username === me.user.username ? '<small>You</small>' : `<button type="button" class="sm" data-del="${esc(u.username)}">Remove</button>`}</td></tr>`).join('')}
      </tbody></table>
      <p class="fine">Officers decide. Viewers read. Technicians see the nodes. Administrators manage accounts and decide nothing.</p>
      <h3 class="lbl">Add a user</h3>
      <form class="uadd" data-add>
        <label>Name<input name="display" required maxlength="60"></label>
        <label>Username<input name="username" required autocapitalize="none" spellcheck="false"></label>
        <label>Role<select name="role">${roleOpts('viewer')}</select></label>
        <label>First password<input name="password" type="password" required minlength="10" autocomplete="new-password"></label>
        <button class="pri" type="submit">Add</button>
      </form>
      ${msg ? `<p class="note warn" role="alert">${esc(msg)}</p>` : ''}`
  }
  const act = async (fn) => {
    msg = ''
    try {
      await fn()
      data = await call('/api/auth/users')
    } catch (x) {
      msg = x.message
    }
    paint()
  }
  paint()
  dlg.onclick = (e) => {
    if (e.target === dlg || e.target.closest('[data-close]')) return dlg.close()
    const del = e.target.closest('[data-del]')
    if (del && confirm(`Remove ${del.dataset.del}? They are signed out at once.`)) act(() => call('/api/auth/users/delete', { username: del.dataset.del }))
  }
  dlg.onchange = (e) => {
    const s = e.target.closest('[data-role]')
    if (s) act(() => call('/api/auth/users/role', { username: s.dataset.role, role: s.value }))
  }
  dlg.onsubmit = (e) => {
    e.preventDefault()
    const f = Object.fromEntries(new FormData(e.target))
    act(() => call('/api/auth/users', f))
  }
  dlg.showModal()
}
