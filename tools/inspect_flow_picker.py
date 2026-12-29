import time
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    pg = [x for x in b.contexts[0].pages if "flow.google.com" in x.url][0]
    pg.keyboard.press("Escape")
    time.sleep(0.5)

    # Click '+' button
    add_ing = pg.locator('button[aria-label="Add ingredients to the prompt box"]').first
    add_ing.click(force=True)
    time.sleep(1.5)

    # Inspect images & clickable items inside the opened popover/dialog
    info = pg.evaluate("""() => {
        const imgs = Array.from(document.querySelectorAll('img')).map(im => ({
            alt: im.alt || '',
            src: (im.src || '').slice(0, 80),
            w: im.getBoundingClientRect().width,
            h: im.getBoundingClientRect().height,
            y: im.getBoundingClientRect().y
        }));
        const btns = Array.from(document.querySelectorAll('button, [role="option"], [role="menuitem"]'))
            .filter(el => el.getBoundingClientRect().width > 0)
            .slice(-15)
            .map(el => ({
                tag: el.tagName,
                txt: (el.innerText || '').trim().slice(0, 40),
                aria: el.getAttribute('aria-label') || ''
            }));
        return { imgs, btns };
    }""")
    print("Imgs:", len(info["imgs"]))
    for im in info["imgs"]:
        print(" ", im)
    print("Recent btns:")
    for bt in info["btns"]:
        print(" ", bt)
    pg.keyboard.press("Escape")
