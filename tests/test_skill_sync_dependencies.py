import sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'server'))
import system_sync as s
class SkillSyncFiles(unittest.TestCase):
 def test_dependencies_pruned_but_tool_sources_preserved(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);skill=root/'stageshow';skill.mkdir();(skill/'SKILL.md').write_text('Skill',encoding='utf-8')
   for rel in ['node_modules/vendor/index.js','tools/node_modules/vendor/index.js','tools/render.js','examples/index.html','.cache/item.txt']:
    p=skill/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('source',encoding='utf-8')
   with patch.object(s,'SYSTEM_SKILLS_DIR',root),patch.object(s,'SYSTEM_LOOPS_DIR',root/'none'):
    files={x[4] for x in s._system_items()}
   self.assertEqual(files,{'SKILL.md','tools/render.js','examples/index.html'})
if __name__=='__main__':unittest.main()
