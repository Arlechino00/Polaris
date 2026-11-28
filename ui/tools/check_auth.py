"""Browser check of AUTH-1 against a console started with sign-in on and an empty account folder:

    CASSINI_AUTH=1 CASSINI_CONSOLE_DIR=$(mktemp -d) npx vite --port 5174 --bypass-lock
    uv run --with playwright python ui/tools/check_auth.py [http://localhost:5174]

First-run setup, password sign-in and lockout, every role's permissions (enforced by the server,
not only hidden), tents hidden from roles without 'tents', real passkey registration and sign-in
through Chrome's virtual authenticator, the smartcard demo, and the cross-site write guard.
It writes no decisions: permitted writes are probed with an invalid body (400 = past the role check).
"""
import sys

from playwright.sync_api import expect, sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:5174"
SHOT = "/tmp/polaris-auth-{}.png"
PW = {"admin": "admin-pass-123", "ana": "officer-pass-123", "vlad": "viewer-pass-123", "tudor": "techn-pass-123"}
errors, results = [], []


def ok(name, cond, detail=""):
    results.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name + (f"  ({detail})" if detail else ""))


def api(page, method, path, body=None, headers=None):
    return page.evaluate("""async ([m, p, b, h]) => {
      const r = await fetch(p, { method: m, headers: { 'Content-Type': 'application/json', ...(h || {}) }, body: b == null ? undefined : JSON.stringify(b) })
      let j = null; try { j = await r.json() } catch {}
      return { status: r.status, body: j }
    }""", [method, path, body, headers])


def tents(page):
    r = page.evaluate("fetch('/iface3/places.geojson').then(r => r.json())")
    return sum(1 for f in r["features"] if f["properties"].get("kind") == "medical_tent")


def sign_in(page, user):
    page.goto(BASE)
    page.locator(".gate").wait_for()
    page.fill("input[name=username]", user)
    page.fill("input[name=password]", PW[user])
    page.click("form[data-pw] button[type=submit]")
    page.locator(".who").wait_for()
    page.locator(".rail .panel:not([hidden])").wait_for()


def sign_out(page):
    page.click(".who summary")
    page.click("[data-out]")
    page.locator(".gate").wait_for()


with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome-stable", args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("dialog", lambda d: d.accept("Test laptop") if d.type == "prompt" else d.accept())

    # first run
    page.goto(BASE)
    page.locator(".gate [data-setup]").wait_for()
    ok("no data before sign-in", api(page, "GET", "/iface3/manifest.json")["status"] == 401)
    page.screenshot(path=SHOT.format("setup"))
    page.fill("input[name=display]", "Ioana Admin")
    page.fill("input[name=username]", "admin")
    page.fill("input[name=password]", PW["admin"])
    page.click("[data-setup] button[type=submit]")
    page.locator(".who").wait_for()
    ok("setup signs the administrator in", "ADMINISTRATOR" in page.inner_text(".who summary"))
    ok("setup is closed once done", api(page, "POST", "/api/auth/setup", {"username": "x2", "password": "y" * 12})["status"] == 409)

    # administrator adds the team
    page.click(".who summary")
    page.click("[data-users]")
    for name, disp, role in [("ana", "Ana Popescu", "officer"), ("vlad", "Vlad Ionescu", "viewer"), ("tudor", "Tudor Marin", "technician")]:
        page.fill(".uadd input[name=display]", disp)
        page.fill(".uadd input[name=username]", name)
        page.select_option(".uadd select[name=role]", role)
        page.fill(".uadd input[name=password]", PW[name])
        page.click(".uadd button[type=submit]")
        expect(page.locator(".utab tbody tr")).to_have_count({"ana": 2, "vlad": 3, "tudor": 4}[name])
    page.screenshot(path=SHOT.format("users"))
    ok("short password refused", api(page, "POST", "/api/auth/users", {"username": "eve", "display": "E", "role": "viewer", "password": "short"})["status"] == 400)
    ok("last administrator kept", api(page, "POST", "/api/auth/users/role", {"username": "admin", "role": "viewer"})["status"] == 409)
    page.click("dialog.users [data-close]")
    ok("administrator decides nothing", api(page, "POST", "/api/decision", {})["status"] == 403)
    ok("administrator sees tents", tents(page) > 0)
    ok("administrator: no decision buttons", page.locator("[data-act], [data-esc]").count() == 0)
    sign_out(page)

    # password failures and lockout
    page.fill("input[name=username]", "ana")
    page.fill("input[name=password]", "wrong-password")
    page.click("form[data-pw] button[type=submit]")
    expect(page.locator(".gate-err")).to_contain_text("Wrong username or password")
    codes = [api(page, "POST", "/api/auth/login", {"username": "ana", "password": "nope"})["status"] for _ in range(5)]
    ok("locked after 5 failures", codes[-1] == 429, str(codes))

    # smartcard demo
    page.click("[data-sc]")
    page.fill("input[name=pin]", "123456")
    page.screenshot(path=SHOT.format("smartcard"))
    page.click("[data-sc-form] button[type=submit]")
    expect(page.locator(".gate-err")).to_contain_text("not active in this build")
    ok("smartcard: honest 'not active'", True)
    ok("smartcard: PIN field cleared", page.input_value("input[name=pin]") == "")
    page.click("[data-back]")

    # officer (after the lockout expires the account works; use a fresh name-less wait instead: viewer first)
    sign_in(page, "vlad")
    ok("viewer: read works", api(page, "GET", "/iface3/manifest.json")["status"] == 200)
    ok("viewer: writes refused", api(page, "POST", "/api/decision", {})["status"] == 403)
    ok("viewer: new endpoints covered too", api(page, "POST", "/api/registry", {})["status"] == 403)
    ok("viewer: no tents", tents(page) == 0)
    ok("viewer: no decision buttons", page.locator("[data-act], [data-esc]").count() == 0)
    ok("viewer: users list refused", api(page, "GET", "/api/auth/users")["status"] == 403)
    ok("viewer: medical-post register hidden", api(page, "GET", "/ui/registry_restricted.jsonl")["status"] == 404)
    ok("viewer: no 'Add a shelter'", page.locator("[data-add]").count() == 0)
    sign_out(page)

    sign_in(page, "tudor")
    ok("technician opens on Nodes", page.get_attribute("#tab-nodes", "aria-selected") == "true")
    ok("technician: writes refused", api(page, "POST", "/api/escalation", {})["status"] == 403)
    sign_out(page)

    page.wait_for_timeout(61_000)  # ana's lockout from the failure test
    sign_in(page, "ana")
    ok("officer: decision buttons", page.locator("[data-act='approve'], [data-esc]").count() > 0)
    ok("officer: write passes the role check", api(page, "POST", "/api/decision", {})["status"] == 400)
    ok("officer: tents", tents(page) > 0)
    ok("officer: medical-post register readable", api(page, "GET", "/ui/registry_restricted.jsonl")["status"] == 200)

    # passkey: register with a virtual authenticator, sign out, sign back in with it
    cdp = ctx.new_cdp_session(page)
    cdp.send("WebAuthn.enable")
    cdp.send("WebAuthn.addVirtualAuthenticator", {"options": {"protocol": "ctap2", "transport": "internal", "hasResidentKey": True, "hasUserVerification": True, "isUserVerified": True, "automaticPresenceSimulation": True}})
    page.click(".who summary")
    page.click("[data-pk-add]")
    expect(page.locator(".who-keys li")).to_have_count(1)
    ok("passkey registered", "Test laptop" in page.inner_text(".who-keys"))
    page.screenshot(path=SHOT.format("menu"))
    page.click("[data-out]")
    page.locator(".gate").wait_for()
    page.screenshot(path=SHOT.format("signin"))
    page.click("[data-pk]")
    page.locator(".who").wait_for()
    ok("passkey sign-in", "Ana Popescu" in page.inner_text(".who summary"))
    page.click(".who summary")
    ok("passkey shows last use", "used" in page.inner_text(".who-keys"))
    page.keyboard.press("Escape")

    # passkeys need the RP ID host
    page2 = ctx.new_page()
    page2.goto(BASE.replace("localhost", "127.0.0.1"))
    page2.locator(".gate").wait_for()
    page2.click("[data-pk]")
    expect(page2.locator(".gate-err")).to_contain_text("Passkeys work on localhost only")
    ok("passkey on 127.0.0.1: explains and links", page2.locator(".gate-err a").count() == 1)
    b.close()

# Cross-site check that really sends a foreign Origin (browsers forbid setting it from fetch).
import json, urllib.request
req = urllib.request.Request(BASE.replace("localhost", "127.0.0.1") + "/api/decision", data=b"{}", method="POST", headers={"Origin": "http://evil.example", "Content-Type": "application/json"})
try:
    urllib.request.urlopen(req)
    code = 200
except urllib.error.HTTPError as e:
    code = e.code
ok("foreign Origin refused before anything else", code == 403, str(code))

print("page errors:", errors or "none")
failed = [n for n, c in results if not c]
print(f"{len(results) - len(failed)}/{len(results)} passed" + (f"; FAILED: {failed}" if failed else ""))
sys.exit(1 if failed else 0)
