"""Regression for full-page Reel inline disclosures; no accounts or network."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from playwright.sync_api import sync_playwright
from fb_personal_publisher import _enable_ai_label_in_composer

class InlineDisclosureTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.runtime=sync_playwright().start()
  cls.browser=cls.runtime.chromium.launch(channel='chrome',headless=True)
 @classmethod
 def tearDownClass(cls):
  cls.browser.close();cls.runtime.stop()
 def test_below_fold_label_does_not_enable_boost_or_toggle_off(self):
  page=self.browser.new_page()
  try:
   page.set_content('''<div role="switch" id="boost" aria-checked="false" onclick="this.setAttribute('aria-checked','true')">Quảng bá bài viết</div><div style="height:1100px"></div><div role="switch" id="ai" aria-checked="false" onclick="this.setAttribute('aria-checked',this.getAttribute('aria-checked')==='true'?'false':'true')">Thêm nhãn AI <span>Nội dung tạo bằng AI</span></div>''')
   for _ in range(2):
    self.assertTrue(_enable_ai_label_in_composer(page,page.locator('body')))
    self.assertEqual(page.locator('#ai').get_attribute('aria-checked'),'true')
    self.assertEqual(page.locator('#boost').get_attribute('aria-checked'),'false')
  finally:page.close()
 def test_english_switch_without_dialog(self):
  page=self.browser.new_page()
  try:
   page.set_content('''<div role="switch" aria-checked="false" onclick="this.setAttribute('aria-checked','true')">Add AI label</div>''')
   self.assertTrue(_enable_ai_label_in_composer(page,page.locator('body')))
   self.assertEqual(page.get_by_role('switch').get_attribute('aria-checked'),'true')
  finally:page.close()
if __name__=='__main__':unittest.main()
