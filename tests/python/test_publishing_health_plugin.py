import asyncio,importlib.util,sys,types,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('publishing_health_plugin',ROOT/'system/plugins/publishing-health/plugin.py')
plugin=importlib.util.module_from_spec(spec); spec.loader.exec_module(plugin)

class HealthTests(unittest.TestCase):
    def request(self,host='127.0.0.1',hostname='127.0.0.1',headers=None,task=None):
        return types.SimpleNamespace(client=types.SimpleNamespace(host=host),url=types.SimpleNamespace(hostname=hostname),
            headers=headers or {},app=types.SimpleNamespace(state=types.SimpleNamespace(publishing_safety_recovery=task)))

    def test_active_task_is_direct_evidence(self):
        task=types.SimpleNamespace(done=lambda:False)
        with patch.dict(sys.modules,{'publishing_safety':types.ModuleType('publishing_safety')}):
            r=asyncio.run(plugin.status(self.request(task=task),None))
        self.assertTrue(r['ok']); self.assertTrue(r['receipt_recovery_running'])

    def test_missing_task_is_not_healthy(self):
        r=asyncio.run(plugin.status(self.request(),None)); self.assertFalse(r['ok'])

    def test_proxied_and_remote_requests_rejected(self):
        for request in [self.request(host='10.0.0.1'),self.request(hostname='public.example'),self.request(headers={'x-forwarded-for':'127.0.0.1'})]:
            self.assertEqual(asyncio.run(plugin.status(request,None)).status_code,404)

if __name__=='__main__':unittest.main()
