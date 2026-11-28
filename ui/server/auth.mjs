// Console sign-in (AUTH-1): accounts with roles, password and passkey (WebAuthn) sign-in, sessions,
// and the permission check every data route goes through. Off unless CASSINI_AUTH=1: then the
// console works as before, with no sign-in and the audit naming "ISU duty officer (console)".
//
// Wired in vite.config.js as one middleware before the data routes. It answers /api/auth/*, refuses
// data routes without a session (401) or without the permission (403), and sets req.user for the
// data routes (null when auth is off). Every POST /api/* outside /api/auth needs 'write', so new
// endpoints are covered without changes here. Smartcard sign-in is designed (see
// SMARTCARD below) but not active in this build: its endpoint always answers 501.
//
// Accounts live outside the repo, like the node keys: $CASSINI_CONSOLE_DIR, default
// ~/.config/cassini/console/ (users.json with scrypt hashes and passkey public keys, auth.jsonl
// with sign-in events). Sessions are in memory: restarting the console signs everyone out.
//
// Passkeys are verified here with node:crypto and a minimal CBOR reader, so the console needs no
// extra dependency. Attestation is not checked (attestation: 'none', as for consumer passkeys).
import crypto from 'node:crypto'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'

export const ROLES = {
  officer: { label: 'Officer', perms: ['read', 'tents', 'write'] }, // decisions, overrides, new places
  viewer: { label: 'Viewer', perms: ['read'] },
  technician: { label: 'Technician', perms: ['read', 'nodes'] }, // opens on the Nodes tab; writes nothing
  // Separation of duties: the administrator manages accounts and sees everything, but decides nothing.
  admin: { label: 'Administrator', perms: ['read', 'tents', 'users'] },
}
export const can = (user, perm) => !!user && (ROLES[user.role]?.perms || []).includes(perm)

const SESSION_H = 12 // one shift
const CHALLENGE_MS = 2 * 60e3
const LOCK_AFTER = 5
const LOCK_MS = 60e3
const MIN_PASSWORD = 10
const COOKIE = 'polaris_session'
const NAME_RE = /^[a-z0-9][a-z0-9._-]{1,31}$/

const b64u = (buf) => Buffer.from(buf).toString('base64url')
const unb64u = (s) => Buffer.from(String(s || ''), 'base64url')
const sha256 = (b) => crypto.createHash('sha256').update(b).digest()

// ---------------------------------------------------------------- minimal CBOR (RFC 8949) reader
// Enough for WebAuthn: unsigned/negative ints, byte and text strings, arrays, maps, tags, simple values.
function cbor(buf) {
  let i = 0
  const need = (n) => { if (i + n > buf.length) throw new Error('CBOR: truncated') }
  const uint = (n) => { need(n); let v = 0; for (let k = 0; k < n; k++) v = v * 256 + buf[i++]; return v }
  const len = (ai) => {
    if (ai < 24) return ai
    if (ai >= 24 && ai <= 27) return uint(1 << (ai - 24))
    throw new Error('CBOR: indefinite lengths are not supported')
  }
  function item(depth = 0) {
    if (depth > 16) throw new Error('CBOR: nested too deep')
    need(1)
    const b = buf[i++]
    const mt = b >> 5
    const ai = b & 31
    switch (mt) {
      case 0: return len(ai)
      case 1: return -1 - len(ai)
      case 2: { const n = len(ai); need(n); const v = buf.subarray(i, i + n); i += n; return v }
      case 3: { const n = len(ai); need(n); const v = buf.toString('utf8', i, i + n); i += n; return v }
      case 4: { const n = len(ai); const a = []; for (let k = 0; k < n; k++) a.push(item(depth + 1)); return a }
      case 5: { const n = len(ai); const m = new Map(); for (let k = 0; k < n; k++) { const key = item(depth + 1); m.set(key, item(depth + 1)) } return m }
      case 6: len(ai); return item(depth + 1)
      default:
        if (ai === 20) return false
        if (ai === 21) return true
        if (ai === 22 || ai === 23) return null
        throw new Error('CBOR: unsupported simple value')
    }
  }
  return item()
}

// ---------------------------------------------------------------- WebAuthn helpers
function parseAuthData(ad) {
  if (ad.length < 37) throw new Error('authenticator data too short')
  const flags = ad[32]
  const out = { rpIdHash: ad.subarray(0, 32), up: !!(flags & 0x01), uv: !!(flags & 0x04), counter: ad.readUInt32BE(33) }
  if (flags & 0x40) {
    if (ad.length < 55) throw new Error('attested credential data missing')
    const n = ad.readUInt16BE(53)
    out.credId = ad.subarray(55, 55 + n)
    out.cose = cbor(ad.subarray(55 + n))
  }
  return out
}

// COSE public key -> JWK. ES256 (-7), EdDSA/Ed25519 (-8) and RS256 (-257): what passkeys use.
function coseToKey(m) {
  if (!(m instanceof Map)) throw new Error('bad credential public key')
  const kty = m.get(1)
  const alg = m.get(3)
  if (kty === 2 && alg === -7 && m.get(-1) === 1) return { alg, jwk: { kty: 'EC', crv: 'P-256', x: b64u(m.get(-2)), y: b64u(m.get(-3)) } }
  if (kty === 1 && alg === -8 && m.get(-1) === 6) return { alg, jwk: { kty: 'OKP', crv: 'Ed25519', x: b64u(m.get(-2)) } }
  if (kty === 3 && alg === -257) return { alg, jwk: { kty: 'RSA', n: b64u(m.get(-1)), e: b64u(m.get(-2)) } }
  throw new Error(`unsupported passkey algorithm ${alg}`)
}

function verifySignature(cred, data, sig) {
  const key = crypto.createPublicKey({ key: cred.jwk, format: 'jwk' })
  return crypto.verify(cred.alg === -8 ? null : 'sha256', data, key, sig) // ES256 signatures are DER
}

// ---------------------------------------------------------------- the store and the routes
export function createAuth(opts = {}) {
  const dir = path.resolve(opts.dir || process.env.CASSINI_CONSOLE_DIR || path.join(os.homedir(), '.config/cassini/console'))
  const USERS = path.join(dir, 'users.json')
  const LOG = path.join(dir, 'auth.jsonl')
  const RP_ID = opts.rpId || process.env.CASSINI_RP_ID || 'localhost'
  const RP_HASH = sha256(RP_ID)
  const sessions = new Map() // token -> { username, exp }
  const challenges = new Map() // challenge -> { type, username?, exp }
  const failures = new Map() // username -> { n, until }

  const load = () => {
    try {
      return JSON.parse(fs.readFileSync(USERS, 'utf8')).users || []
    } catch {
      return []
    }
  }
  const save = (users) => {
    fs.mkdirSync(dir, { recursive: true, mode: 0o700 })
    const tmp = `${USERS}.tmp`
    fs.writeFileSync(tmp, JSON.stringify({ users }, null, 2), { mode: 0o600 })
    fs.renameSync(tmp, USERS)
  }
  const audit = (event, extra = {}) => {
    fs.mkdirSync(dir, { recursive: true, mode: 0o700 })
    fs.appendFileSync(LOG, JSON.stringify({ ts: new Date().toISOString(), event, ...extra }) + '\n', { mode: 0o600 })
  }
  const pub = (u) => ({ username: u.username, display: u.display, role: u.role, roleLabel: ROLES[u.role]?.label, perms: ROLES[u.role]?.perms || [] })

  // scrypt, N=2^15: about 50 ms per check on a laptop.
  const SCRYPT = { N: 1 << 15, r: 8, p: 1, maxmem: 64 * 1024 * 1024 }
  const hashPassword = (pw) => {
    const salt = crypto.randomBytes(16)
    return { salt: b64u(salt), hash: b64u(crypto.scryptSync(pw, salt, 32, SCRYPT)), N: SCRYPT.N }
  }
  const checkPassword = (rec, pw) => {
    const want = unb64u(rec.hash)
    const got = crypto.scryptSync(pw, unb64u(rec.salt), want.length, { ...SCRYPT, N: rec.N || SCRYPT.N })
    return crypto.timingSafeEqual(want, got)
  }
  const DUMMY = hashPassword(crypto.randomBytes(12).toString('hex')) // equal timing for unknown names

  function cookieToken(req) {
    const m = /(?:^|;\s*)polaris_session=([A-Za-z0-9_-]{20,})/.exec(req.headers.cookie || '')
    return m ? m[1] : null
  }
  function sessionUser(req) {
    const tok = cookieToken(req)
    const s = tok && sessions.get(tok)
    if (!s) return null
    if (s.exp < Date.now()) {
      sessions.delete(tok)
      return null
    }
    const u = load().find((x) => x.username === s.username)
    return u && ROLES[u.role] ? u : null
  }
  function startSession(res, u, method) {
    const tok = b64u(crypto.randomBytes(32))
    sessions.set(tok, { username: u.username, exp: Date.now() + SESSION_H * 3600e3 })
    res.setHeader('Set-Cookie', `${COOKIE}=${tok}; HttpOnly; SameSite=Strict; Path=/; Max-Age=${SESSION_H * 3600}`)
    audit('signin', { user: u.username, role: u.role, method })
  }

  function send(res, code, body) {
    res.statusCode = code
    res.setHeader('Content-Type', 'application/json')
    res.setHeader('Cache-Control', 'no-store')
    res.end(JSON.stringify(body))
  }
  function body(req, res, then) {
    let raw = ''
    req.on('data', (c) => {
      raw += c
      if (raw.length > 65536) req.destroy()
    })
    req.on('end', () => {
      let d
      try {
        d = raw ? JSON.parse(raw) : {}
      } catch {
        return send(res, 400, { error: 'body is not JSON' })
      }
      try {
        then(d)
      } catch (e) {
        send(res, 400, { error: e.message })
      }
    })
  }
  // Writes must come from the console's own page (SameSite=Strict already blocks most cross-site posts).
  function sameOrigin(req) {
    const o = req.headers.origin
    if (!o) return true // same-origin fetches without Origin (older browsers) are still SameSite-protected
    try {
      return new URL(o).host === req.headers.host
    } catch {
      return false
    }
  }
  const isLoopback = (req) => ['127.0.0.1', '::1', '::ffff:127.0.0.1'].includes(req.socket.remoteAddress)

  function newChallenge(type, username) {
    const c = b64u(crypto.randomBytes(32))
    const now = Date.now()
    for (const [k, v] of challenges) if (v.exp < now) challenges.delete(k)
    challenges.set(c, { type, username, exp: now + CHALLENGE_MS })
    return c
  }
  // Checks clientDataJSON: type, a challenge we issued (single use), and the page origin on the RP ID.
  function clientData(req, raw, type) {
    const cd = JSON.parse(raw.toString('utf8'))
    if (cd.type !== type) throw new Error('wrong WebAuthn ceremony')
    const ch = challenges.get(cd.challenge)
    challenges.delete(cd.challenge)
    if (!ch || ch.type !== type || ch.exp < Date.now()) throw new Error('the request expired, try again')
    const origin = new URL(cd.origin)
    if (origin.hostname !== RP_ID || (req.headers.origin && req.headers.origin !== cd.origin)) throw new Error(`passkeys work on ${RP_ID} only`)
    return ch
  }

  const routes = {
    'GET /api/auth/me': (req, res) => {
      const u = sessionUser(req)
      if (u) return send(res, 200, { auth: true, user: pub(u), rpId: RP_ID })
      send(res, 401, { auth: true, error: 'not signed in', setup: load().length === 0 && isLoopback(req), rpId: RP_ID })
    },

    // First run: no accounts yet. Only from the console's own machine.
    'POST /api/auth/setup': (req, res) => body(req, res, (d) => {
      if (load().length) return send(res, 409, { error: 'already set up' })
      if (!isLoopback(req)) return send(res, 403, { error: 'set up the console from its own machine' })
      const u = makeUser({ ...d, role: 'admin' })
      save([u])
      audit('setup', { user: u.username })
      startSession(res, u, 'password')
      send(res, 200, { user: pub(u) })
    }),

    'POST /api/auth/login': (req, res) => body(req, res, (d) => {
      const name = String(d.username || '').trim().toLowerCase().slice(0, 32)
      const f = failures.get(name)
      if (f && f.until > Date.now()) return send(res, 429, { error: `Too many attempts. Try again in ${Math.ceil((f.until - Date.now()) / 1000)} s.` })
      const u = load().find((x) => x.username === name)
      const ok = u?.password ? checkPassword(u.password, String(d.password || '')) : (checkPassword(DUMMY, 'x'), false)
      if (!ok) {
        const n = (f?.n || 0) + 1
        failures.set(name, { n, until: n >= LOCK_AFTER ? Date.now() + LOCK_MS : 0 })
        audit('signin_failed', { user: name, method: 'password' })
        return send(res, 401, { error: 'Wrong username or password.' })
      }
      failures.delete(name)
      startSession(res, u, 'password')
      send(res, 200, { user: pub(u) })
    }),

    'POST /api/auth/logout': (req, res) => {
      const tok = cookieToken(req)
      const s = tok && sessions.get(tok)
      if (s) audit('signout', { user: s.username })
      if (tok) sessions.delete(tok)
      res.setHeader('Set-Cookie', `${COOKIE}=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0`)
      send(res, 200, {})
    },

    // Discoverable credentials: the browser offers the passkeys it holds for this site.
    'POST /api/auth/passkey/login/options': (req, res) => send(res, 200, {
      challenge: newChallenge('webauthn.get'), rpId: RP_ID, timeout: 60000, userVerification: 'preferred',
    }),

    'POST /api/auth/passkey/login/verify': (req, res) => body(req, res, (d) => {
      const r = d.response || {}
      const raw = unb64u(r.clientDataJSON)
      try {
        clientData(req, raw, 'webauthn.get')
      } catch (e) {
        return send(res, 400, { error: e.message })
      }
      const users = load()
      const u = users.find((x) => (x.passkeys || []).some((k) => k.id === d.id))
      const cred = u?.passkeys.find((k) => k.id === d.id)
      if (!cred) {
        audit('signin_failed', { method: 'passkey', reason: 'unknown passkey' })
        return send(res, 401, { error: 'This passkey is not registered here. Sign in with your password and add it.' })
      }
      const ad = unb64u(r.authenticatorData)
      const a = parseAuthData(ad)
      const good = a.rpIdHash.equals(RP_HASH) && a.up && (!r.userHandle || r.userHandle === u.id) &&
        verifySignature(cred, Buffer.concat([ad, sha256(raw)]), unb64u(r.signature))
      // A counter that does not move forward means a cloned authenticator (counters of 0 are allowed: synced passkeys).
      const cloned = (a.counter || cred.counter) && a.counter <= cred.counter
      if (!good || cloned) {
        audit('signin_failed', { user: u.username, method: 'passkey', reason: cloned ? 'counter' : 'signature' })
        return send(res, 401, { error: 'Passkey check failed.' })
      }
      cred.counter = a.counter
      cred.last_used = new Date().toISOString()
      save(users)
      startSession(res, u, 'passkey')
      send(res, 200, { user: pub(u) })
    }),

    'POST /api/auth/passkey/register/options': (req, res, me) => {
      const u = load().find((x) => x.username === me.username)
      send(res, 200, {
        challenge: newChallenge('webauthn.create', u.username),
        rp: { id: RP_ID, name: 'Polaris' },
        user: { id: u.id, name: u.username, displayName: u.display },
        pubKeyCredParams: [{ type: 'public-key', alg: -7 }, { type: 'public-key', alg: -8 }, { type: 'public-key', alg: -257 }],
        authenticatorSelection: { residentKey: 'required', userVerification: 'preferred' },
        attestation: 'none',
        excludeCredentials: (u.passkeys || []).map((k) => ({ type: 'public-key', id: k.id })),
        timeout: 60000,
      })
    },

    'POST /api/auth/passkey/register/verify': (req, res, me) => body(req, res, (d) => {
      const r = d.response || {}
      let ch
      try {
        ch = clientData(req, unb64u(r.clientDataJSON), 'webauthn.create')
      } catch (e) {
        return send(res, 400, { error: e.message })
      }
      if (ch.username !== me.username) return send(res, 400, { error: 'the request belongs to another account' })
      const att = cbor(unb64u(r.attestationObject))
      const a = parseAuthData(att.get('authData'))
      if (!a.rpIdHash.equals(RP_HASH) || !a.up || !a.credId) return send(res, 400, { error: 'passkey data does not match this site' })
      const users = load()
      const u = users.find((x) => x.username === me.username)
      const id = b64u(a.credId)
      if (users.some((x) => (x.passkeys || []).some((k) => k.id === id))) return send(res, 409, { error: 'this passkey is already registered' })
      const key = coseToKey(a.cose)
      const label = String(d.label || '').trim().slice(0, 40) || `Passkey ${(u.passkeys || []).length + 1}`
      u.passkeys = [...(u.passkeys || []), { id, ...key, counter: a.counter, label, created: new Date().toISOString() }]
      save(users)
      audit('passkey_added', { user: u.username, label })
      send(res, 200, { passkeys: listKeys(u) })
    }),

    'GET /api/auth/passkeys': (req, res, me) => send(res, 200, { passkeys: listKeys(load().find((x) => x.username === me.username)) }),

    'POST /api/auth/passkeys/delete': (req, res, me) => body(req, res, (d) => {
      const users = load()
      const u = users.find((x) => x.username === me.username)
      const before = (u.passkeys || []).length
      u.passkeys = (u.passkeys || []).filter((k) => k.id !== d.id)
      if (u.passkeys.length === before) return send(res, 404, { error: 'no such passkey' })
      save(users)
      audit('passkey_removed', { user: u.username })
      send(res, 200, { passkeys: listKeys(u) })
    }),

    // Smartcard (PIV, Romanian electronic identity card): designed, not active. In a deployment the
    // reverse proxy asks for a TLS client certificate, checks it against the issuing CA and its
    // revocation list, and passes the verified subject here; the console maps it to an account.
    'POST /api/auth/smartcard': (req, res) => {
      audit('signin_failed', { method: 'smartcard', reason: 'not active in this build' })
      send(res, 501, { error: 'Smartcard sign-in is not active in this build.' })
    },

    'GET /api/auth/users': (req, res) => send(res, 200, { users: load().map((u) => ({ ...pub(u), passkeys: (u.passkeys || []).length, created: u.created })), roles: ROLES }),

    'POST /api/auth/users': (req, res, me) => body(req, res, (d) => {
      const users = load()
      const u = makeUser(d)
      if (users.some((x) => x.username === u.username)) return send(res, 409, { error: `${u.username} already exists` })
      save([...users, u])
      audit('user_added', { user: u.username, role: u.role, by: me.username })
      send(res, 200, { user: pub(u) })
    }),

    'POST /api/auth/users/role': (req, res, me) => body(req, res, (d) => {
      const users = load()
      const u = users.find((x) => x.username === d.username)
      if (!u) return send(res, 404, { error: 'no such user' })
      if (!ROLES[d.role]) return send(res, 400, { error: 'unknown role' })
      if (u.role === 'admin' && d.role !== 'admin' && users.filter((x) => x.role === 'admin').length === 1) {
        return send(res, 409, { error: 'Keep at least one administrator.' })
      }
      u.role = d.role
      save(users)
      audit('role_changed', { user: u.username, role: u.role, by: me.username })
      send(res, 200, { user: pub(u) })
    }),

    'POST /api/auth/users/delete': (req, res, me) => body(req, res, (d) => {
      if (d.username === me.username) return send(res, 409, { error: 'You cannot remove your own account.' })
      const users = load()
      if (!users.some((x) => x.username === d.username)) return send(res, 404, { error: 'no such user' })
      save(users.filter((x) => x.username !== d.username))
      for (const [t, s] of sessions) if (s.username === d.username) sessions.delete(t)
      audit('user_removed', { user: d.username, by: me.username })
      send(res, 200, {})
    }),
  }
  // Routes open without a session; every other /api/auth route needs one, the users routes need 'users'.
  const OPEN = new Set(['GET /api/auth/me', 'POST /api/auth/setup', 'POST /api/auth/login', 'POST /api/auth/logout',
    'POST /api/auth/passkey/login/options', 'POST /api/auth/passkey/login/verify', 'POST /api/auth/smartcard'])

  function listKeys(u) {
    return (u?.passkeys || []).map((k) => ({ id: k.id, label: k.label, created: k.created, last_used: k.last_used || null }))
  }
  function makeUser(d) {
    const username = String(d.username || '').trim().toLowerCase()
    if (!NAME_RE.test(username)) throw new Error('Username: 2-32 characters, lower-case letters, digits, dot, dash or underscore.')
    if (!ROLES[d.role]) throw new Error('Choose a role.')
    const pw = String(d.password || '')
    if (pw.length < MIN_PASSWORD) throw new Error(`Password: at least ${MIN_PASSWORD} characters.`)
    const display = String(d.display || '').trim().slice(0, 60) || username
    return { username, display, role: d.role, id: b64u(crypto.randomBytes(16)), password: hashPassword(pw), passkeys: [], created: new Date().toISOString() }
  }

  // Data routes and the permission each needs. Anything else (the app shell, fonts, map tiles) is open,
  // so the sign-in screen can load.
  function needs(req, p) {
    if (req.method !== 'GET' && req.method !== 'HEAD' && p.startsWith('/api/')) return 'write'
    if (p.startsWith('/iface3/') || p.startsWith('/iface2/') || p.startsWith('/ui/') || p.startsWith('/api/')) return 'read'
    return null
  }

  return {
    rpId: RP_ID,
    // Handles /api/auth/*. Returns true when it answered.
    route(req, res, p) {
      if (!p.startsWith('/api/auth/')) return false
      const key = `${req.method} ${p}`
      const fn = routes[key]
      if (!fn) return send(res, 404, { error: 'unknown auth route' }), true
      if (req.method === 'POST' && !sameOrigin(req)) return send(res, 403, { error: 'cross-site request refused' }), true
      if (OPEN.has(key)) return fn(req, res), true
      const me = sessionUser(req)
      if (!me) return send(res, 401, { error: 'not signed in' }), true
      if (p.startsWith('/api/auth/users') && !can(me, 'users')) return send(res, 403, { error: 'administrators only' }), true
      fn(req, res, me)
      return true
    },
    // For a data route: the signed-in user, or false after answering 401/403. { user: null } for open paths.
    guard(req, res, p) {
      const perm = needs(req, p)
      if (!perm) return { user: null }
      if (req.method === 'POST' && !sameOrigin(req)) return send(res, 403, { error: 'cross-site request refused' }), false
      const user = sessionUser(req)
      if (!user) return send(res, 401, { error: 'not signed in' }), false
      if (!can(user, perm)) return send(res, 403, { error: `${ROLES[user.role].label}s cannot do this.` }), false
      return { user }
    },
  }
}

// The one middleware vite.config.js installs. Sets req.user, and req.hideTents for roles without 'tents'.
export function authMiddleware(opts = {}) {
  const on = (opts.enabled ?? process.env.CASSINI_AUTH === '1')
  if (!on) {
    return (req, res, next) => {
      req.user = null
      if (req.url.split('?')[0] !== '/api/auth/me') return next()
      res.setHeader('Content-Type', 'application/json')
      res.setHeader('Cache-Control', 'no-store')
      res.end(JSON.stringify({ auth: false }))
    }
  }
  const auth = createAuth(opts)
  return (req, res, next) => {
    const p = new URL(req.url, 'http://local').pathname
    if (auth.route(req, res, p)) return
    const ok = auth.guard(req, res, p)
    if (!ok) return
    req.user = ok.user && { username: ok.user.username, display: ok.user.display, role: ok.user.role }
    req.hideTents = !!ok.user && !can(ok.user, 'tents')
    next()
  }
}
