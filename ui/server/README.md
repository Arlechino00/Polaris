# Console sign-in (AUTH-1)

Off by default. Without `CASSINI_AUTH=1` the console has no sign-in, and decisions are logged as "ISU duty officer (console)". The demo and the Playwright checks run this way.

## Turn it on

```sh
cd ui
CASSINI_AUTH=1 npm run dev
```

Open **http://localhost:5173**, not 127.0.0.1: passkeys are bound to the host name `localhost`, and browsers don't accept an IP address there. Password sign-in works on either address.

The first visit from the console's own machine asks you to create the administrator. The administrator then adds the team from the account menu (top right) → **Users**.

## Roles

The server checks every request. Hiding buttons in the page is only a convenience.

| Role | Reads | Medical tents | Writes (decisions, overrides, new places) | Accounts |
|---|---|---|---|---|
| Officer | yes | yes | yes | no |
| Viewer | yes | hidden | no | no |
| Technician | yes, opens on Nodes | hidden | no | no |
| Administrator | yes | yes | **no** | yes |

The administrator decides nothing on purpose, so that managing accounts and making operational decisions stay separate. Every `POST /api/*` outside `/api/auth` needs the write permission, so new endpoints are covered automatically.

## Sign-in methods

- **Passkey (WebAuthn).** Add one from the account menu, then use **Sign in with a passkey**. The server checks the signature with the stored public key, a single-use challenge, the origin and the counter. Attestation is not checked, as for consumer passkeys. No extra dependency: `auth.mjs` reads CBOR itself.
- **Password.** Hashed with scrypt. Five failures lock the username for 60 s.
- **Smartcard: demo, not active.** The screen shows the planned flow, for the Romanian electronic identity card (CEI), PIV/CAC and PKCS#11 tokens. In a deployment a reverse proxy asks for a TLS client certificate, checks it against the issuer and its revocation list, and passes the verified subject to the console, which maps it to an account. In this build the PIN is never sent, and `/api/auth/smartcard` always answers 501.

## Where things are kept

| What | Where |
|---|---|
| Accounts: password hashes, passkey public keys | `~/.config/cassini/console/users.json` (or `$CASSINI_CONSOLE_DIR`), mode 600, **outside the repo** |
| Sign-in log: sign-ins, failures, role changes | `auth.jsonl` in the same folder |
| Sessions | memory only, 12 h; restarting the console signs everyone out |

Each decision record names the signed-in user: `decided_by` in `decisions.jsonl`, and `officer` in the escalation and override logs.

## Settings

| Variable | Default | |
|---|---|---|
| `CASSINI_AUTH` | off | `1` turns sign-in on |
| `CASSINI_CONSOLE_DIR` | `~/.config/cassini/console` | accounts and sign-in log |
| `CASSINI_RP_ID` | `localhost` | the host name passkeys are bound to; set it to the console's host name when served over HTTPS |

## Check

```sh
CASSINI_AUTH=1 CASSINI_CONSOLE_DIR=$(mktemp -d) npx vite --port 5174 --bypass-lock &
uv run --with playwright python ui/tools/check_auth.py http://localhost:5174
```

It runs 30 checks: setup, roles, tents, lockout, real passkey registration and sign-in (through Chrome's virtual authenticator), the smartcard demo, and the cross-site guard. It writes no decisions.

## Not in this build

- HTTPS. Over plain HTTP, run it on the console's own machine only, or behind a TLS proxy.
- Password change and reset. For now the administrator removes the account and adds it again.
- Session revocation across restarts, and SSO.
