import time
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    pg = [x for x in b.contexts[0].pages if "flow.google.com" in x.url][0]
    for img_path in [
        r"C:\Users\Admin\Desktop\\Nova\tools\video-studio\public\di_vat_cua_me\ba_tao.png",
        r"C:\Users\Admin\Desktop\\Nova\tools\video-studio\public\di_vat_cua_me\dau_tay_ngheo.png",
    ]:
        add_ing = pg.locator('button[aria-label="Add ingredients to the prompt box"]').first
        add_ing.click(force=True)
        time.sleep(1.5)
        up_btn = pg.locator('button:has-text("Upload media"), button:has-text("Upload"), [role="menuitem"]:has-text("Upload")').first
        print("up_btn count:", up_btn.count())
        if up_btn.count() > 0:
            with pg.expect_file_chooser(timeout=15000) as fc:
                up_btn.click(force=True)
            fc.value.set_files(img_path)
            print("Uploaded:", img_path)
            time.sleep(3)
            add_p = pg.locator('button:has-text("Add to prompt")').first
            print("add_p count:", add_p.count())
            if add_p.count() > 0 and add_p.is_visible():
                add_p.click(force=True)
                print("Clicked Add to prompt")
                time.sleep(1.5)
        else:
            print("Buttons visible:", [x.inner_text().strip() for x in pg.locator("button").all() if x.is_visible()][-10:])
            pg.keyboard.press("Escape")
