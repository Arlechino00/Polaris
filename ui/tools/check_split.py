"""Browser check of the chart/rail divider: drag, map resize, keyboard, persistence, reset, phone.

With the console running (npm run dev):  uv run --with playwright python ui/tools/check_split.py
Uses the system Chrome; screenshots go to SHOT below.
"""
from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:5173/"
SHOT = "/tmp/polaris-split-{}.png"
errors = []


def widths(page):
    return page.evaluate("""() => ({
      rail: Math.round(document.querySelector('.rail').getBoundingClientRect().width),
      map: Math.round(document.querySelector('#map').getBoundingClientRect().width),
      canvas: Math.round(document.querySelector('#map canvas')?.getBoundingClientRect().width || 0),
      now: Number(document.querySelector('.split').getAttribute('aria-valuenow')),
      saved: localStorage.getItem('polaris.railWidth') })""")


with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome-stable", args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
    page = b.new_page(viewport={"width": 1440, "height": 900})
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(URL)
    page.evaluate("localStorage.removeItem('polaris.railWidth')")
    page.reload()
    page.wait_for_selector(".split")
    page.wait_for_timeout(1500)
    w0 = widths(page)
    print("start  ", w0)

    box = page.locator(".split").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y)
    page.screenshot(path=SHOT.format("hover"))
    page.mouse.down()
    page.mouse.move(x - 200, y, steps=8)
    page.mouse.up()
    page.wait_for_timeout(400)
    w1 = widths(page)
    print("drag -200", w1)
    assert w1["rail"] >= w0["rail"] + 190, "rail should grow ~200px"
    assert abs(w1["canvas"] - w1["map"]) <= 2, "map canvas should follow its container"
    page.screenshot(path=SHOT.format("dragged"))

    page.mouse.move(x - 200, y)
    page.mouse.down()
    page.mouse.move(x + 900, y, steps=8)  # far right: clamp at rail minimum
    page.mouse.up()
    page.wait_for_timeout(300)
    w2 = widths(page)
    print("clamp min", w2)
    assert w2["rail"] == 340, "rail clamps at 340"

    page.locator(".split").focus()
    page.keyboard.press("ArrowLeft")
    page.keyboard.press("ArrowLeft")
    w3 = widths(page)
    print("2x left", w3)
    assert w3["rail"] == 340 + 48

    page.reload()
    page.wait_for_selector(".split")
    page.wait_for_timeout(800)
    w4 = widths(page)
    print("reload ", w4)
    assert w4["rail"] == w3["rail"], "width persists"

    page.locator(".split").dblclick()
    page.wait_for_timeout(300)
    w5 = widths(page)
    print("reset  ", w5)
    assert w5["rail"] == w0["rail"] and w5["saved"] is None

    page.keyboard.press("Home")  # focus stays on the divider after the double-click
    page.wait_for_timeout(300)
    w6 = widths(page)
    print("Home   ", w6)
    assert abs(w6["map"] - 480) <= 1, "Home: rail to max, map at its 480 px minimum"
    page.keyboard.press("End")
    w7 = widths(page)
    print("End    ", w7)
    assert w7["rail"] == 340

    page.set_viewport_size({"width": 390, "height": 900})
    page.wait_for_timeout(400)
    vis = page.evaluate("getComputedStyle(document.querySelector('.split')).display")
    print("phone split display:", vis)
    assert vis == "none"
    b.close()

print("page errors:", errors or "none")
print("ALL CHECKS PASSED")
