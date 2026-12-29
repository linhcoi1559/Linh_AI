import ast
import importlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'server'))

class NovaIsolationTests(unittest.TestCase):
    def test_no_default_page(self):
        import fb_video_publisher as p
        self.assertEqual(p.DEFAULT_PAGE_ID, '')
        with patch.object(p, 'CONFIG_FILE', ROOT/'missing.json'):
            self.assertEqual(p.get_page_credentials(''), (None,None,None))

    def test_exact_target_not_fuzzy_and_disabled_not_selected(self):
        import fb_video_publisher as p
        with tempfile.TemporaryDirectory() as d:
            cfg=Path(d)/'pages.json'
            cfg.write_text(json.dumps({'pages':[
                {'id':'11','name':'Personal Page','token':'fixture'},
                {'id':'12','name':'Off','token':'fixture','enabled':False}]}))
            with patch.object(p,'CONFIG_FILE',cfg):
                self.assertEqual(p.get_page_credentials('Personal'),(None,None,None))
                self.assertEqual(p.get_page_credentials(''),(None,None,None))
                self.assertEqual(p.get_page_credentials('12'),(None,None,None))
                self.assertEqual(p.get_page_credentials('11'),('11','fixture','Personal Page'))

    def test_no_company_startup_or_remote_routes(self):
        text=(ROOT/'server/main.py').read_text(encoding='utf-8-sig')
        ast.parse(text)
        for marker in ['_ve_si_curator_bot_daemon','routes.remote_bridge','routes.b2b_dashboard',
                       'send_phuc_an_bot_message','"git", "push", "origin", "mybis"']:
            self.assertTrue(marker not in text, marker)

    def test_explicit_curator_target_and_no_marketing_redirects(self):
        import fb_group_curator as c
        self.assertEqual(c.get_target_page_token(''),('','','',''))
        self.assertEqual(c.compose_page_top_comment('11'),'')
        self.assertFalse(c.DEFAULT_CONFIG['enabled'])
        self.assertFalse(c.DEFAULT_CONFIG['auto_publish'])

    def test_settings_auth_and_personal_models_preserved(self):
        src=ROOT.with_name('Nova-backup-20261210')/'server/settings.json'
        if not src.exists():src=ROOT.with_name('Mybis')/'server/settings.json'
        if not src.exists():self.skipTest('Original archived after cutover')
        old=json.loads(src.read_text(encoding='utf-8-sig'))
        new=json.loads((ROOT/'server/settings.json').read_text(encoding='utf-8-sig'))
        self.assertEqual(new['auth'],old['auth'])
        for obj in (new,old):
            for accounts in obj['model'].get('accounts',{}).values():
                for account in accounts:account.pop('label',None)
        self.assertEqual(new['model'],old['model'])
        self.assertEqual(new['telegram'],old['telegram'])
        self.assertEqual(new['workspace_name'],'Nova')
        self.assertFalse(new['lark']['enabled'])

    def test_only_personal_owner_has_admin_rights(self):
        import telegram_users as u
        self.assertTrue(u.is_admin('8944162382'))
        for previous in ['1864243614','446161379','1373279564','']:
            self.assertFalse(u.is_admin(previous))

    def test_company_skill_mirrors_removed(self):
        import re
        roots=[ROOT/'.agents/skills',ROOT/'.claude/skills',ROOT/'brains/Brain Default/skills',
               ROOT/'brains/Brain Default/.claude/skills',ROOT/'brains/Brain Default/.agents/skills']
        for base in roots:
            if not base.exists():continue
            for item in base.iterdir():
                self.assertFalse(re.search(r'^(myb|phuc.?an)',item.name,re.I),str(item))
                self.assertNotIn(item.name,('ads-metrics','fb-group-curator','nova-feature-audit','nova-remote-control'))

    def test_logs_mask_tokens_and_preserve_access_formatter(self):
        import logging
        from nova_logging import install
        from uvicorn.logging import AccessFormatter
        install()
        factory=logging.getLogRecordFactory()
        token='1234567890:'+('a'*35)
        record=factory('httpx',20,'t',1,'GET https://example.test/bot%s/getMe',(token,),None)
        self.assertNotIn(token,record.getMessage())
        import httpx
        record=factory('httpx',20,'t',1,'HTTP Request: %s', (httpx.URL('https://example.test/bot'+token+'/getMe'),),None)
        self.assertNotIn(token,record.getMessage())
        access=factory('uvicorn.access',20,'t',1,'%s - "%s %s HTTP/%s" %d',('127.0.0.1','GET','/health','1.1',200),None)
        AccessFormatter('%(client_addr)s - %(request_line)s %(status_code)s').format(access)

if __name__=='__main__':unittest.main()

