import time
from playwright.sync_api import sync_playwright


def ensure_character_chips(pg, names=("ba_tao.png", "dau_tay_ngheo.png")) -> bool:
    for name in names:
        chip = pg.locator(f'button[aria-label="{name}"]')
        if chip.count() > 0:
            continue
        pg.keyboard.press("Escape")
        time.sleep(0.5)
        add_ing = pg.locator('button[aria-label="Add ingredients to the prompt box"]').first
        add_ing.click(force=True)
        time.sleep(1.2)
        item = pg.locator(f'button:has-text("{name}")').last
        if item.count() > 0 and item.is_visible():
            item.click(force=True)
            time.sleep(0.8)
            add_p = pg.locator('button:has-text("Add to prompt")').last
            if add_p.count() > 0 and add_p.is_visible() and not add_p.is_disabled():
                add_p.click(force=True)
                time.sleep(1.2)
        pg.keyboard.press("Escape")
        time.sleep(0.5)

    ok = all(pg.locator(f'button[aria-label="{n}"]').count() > 0 for n in names)
    print("Attached chips check:", {n: pg.locator(f'button[aria-label="{n}"]').count() for n in names})
    return ok


if __name__ == "__main__":
    with sync_playwright() as p:
        b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
        pg = [x for x in b.contexts[0].pages if "flow.google.com" in x.url][0]
        ensure_character_chips(pg)
