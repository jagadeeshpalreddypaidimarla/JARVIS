import unittest,tempfile,re,io,json
from pathlib import Path
from unittest.mock import Mock,patch
from jarvis import lab,planner,core
from jarvis.engine import Engine

class Lab(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir=Path(d.name)
        self.e=Engine(self.dir,{'Workspace':self.dir})
        self.addCleanup(self.e.journal.db.close)
        self.addCleanup(self.e.shutdown)
        self.e.review=Mock()
        self.e.ai=Mock(return_value='# Practice\nTry a question.')
    def go(self,text,generated=False):
        steps=planner.parse(text,self.e.cfg)
        self.e.plan=[s.describe() for s in steps]
        return self.e.execute(steps[0],generated)
    def test_menu(self):
        html=(Path(__file__).parents[1]/'dashboard.html').read_text(encoding='utf8')
        for s in re.findall('<option>([^<]+)</option>',html.split('id="labExamples"')[1].split('</select>')[0]):
            with self.subTest(s=s):
                self.assertTrue(planner.parse('Hey Jarvis, '+s+'.',self.e.cfg))
    def test_projects(self):
        for k in lab.SAMPLES:
            self.assertTrue(self.go('Create Python '+k+' project named Test'+k).verified)
            self.assertTrue(self.go('Test Python project Test'+k).verified)
            with self.assertRaises(core.Problem):self.go('Create Python '+k+' project named Test'+k)
    def test_changed(self):
        self.go('create python tasks project named StudyTasks')
        (self.dir/'StudyTasks/main.py').write_text('print(4)')
        with patch.object(lab,'test_template') as test:
            with self.assertRaises(core.Problem):self.go('test python project StudyTasks')
            test.assert_not_called()
    def test_budget(self):
        from openpyxl import load_workbook
        self.assertIn('90,000',self.go('Create budget for 20000 and 12500').text)
        sheet=load_workbook(self.e.files.last).active
        self.assertEqual(sheet['B2'].value,20000)
        self.assertEqual(len(sheet._charts),1)
    def test_diagram(self):
        from PIL import Image
        self.go('Draw flowchart Input then Process then Output')
        with Image.open(self.e.files.last) as f:f.verify()
    def test_survey(self):
        (self.dir/'Survey.csv').write_text('Name,Vote\nA,Yes\nA,Yes\nB,No')
        text=self.go('Analyze survey Survey.csv').text
        self.assertIn('2 • Yes',text)
        self.assertNotIn('2 • A',text)
    def test_formats(self):
        from docx import Document
        self.go('Writing style concise')
        for k in lab.FORMATS:
            if k in ('pitch deck','seminar'):continue
            res=self.go('Create '+k+' for students')
            self.assertIn('concise',self.e.ai.call_args.args[0])
            self.assertTrue(self.e.ai.call_args.kwargs['private'])
            p=self.e.files.last
            if p.suffix=='.docx':self.assertIn('Try a question',Document(p).paragraphs[-1].text)
            else:self.assertEqual(p.suffix,'.txt')
    def test_slides(self):
        from pptx import Presentation
        self.e.ai.return_value=json.dumps({'slides':[{'title':'Example','points':['A','B']}]*3})
        self.go('Create pitch deck for campus food')
        self.assertEqual(len(Presentation(self.e.files.last).slides),4)
    def test_safety(self):
        with self.assertRaises(core.Problem):self.go('Create budget for 1 and 2',True)
        self.e.cfg['screen']=False
        with self.assertRaises(core.Problem):self.go('Scroll down in Brave')
        self.e.stop.set()
        with self.assertRaises(core.Cancelled):self.go('Create budget for 1 and 2')
        self.assertFalse(list(self.dir.glob('*.xlsx')))
    def test_windows(self):
        with patch.object(lab.windows,'run',side_effect=[[(1,'brave.exe','Example',10)],core.Result('ok')]) as run:
            self.go('Set scroll speed fast')
            self.go('Scroll down in Brave')
            self.assertEqual(run.call_args.args[-1][1],'fast')
    def test_web(self):
        self.assertEqual(planner.parse('Open Figma web',self.e.cfg)[0].target,'https://www.figma.com')
    def test_number(self):
        d=self.dir/'Notes'
        d.mkdir()
        (d/'a.txt').write_text('one')
        self.go('number copies of Notes as Unit')
        self.assertEqual(next(self.dir.glob('Numbered-*/Unit-001.txt')).read_text(),'one')
        self.assertTrue((d/'a.txt').exists())
    def test_revision(self):
        (self.dir/'test.py').write_text('a=1')
        self.e.ai.return_value='a=2'
        self.go('Revise code test.py to use two')
        self.assertEqual(self.e.files.last.read_text(),'a=2')
        self.assertEqual((self.dir/'test.py').read_text(),'a=1')
        self.e.ai.return_value='def !'
        with self.assertRaises(core.Problem):self.go('Revise code test.py to use three')
    def test_sources(self):
        self.e.online=True
        with patch('jarvis.network.website',return_value='Source example') as read:
            self.go('Compare pages https://example.com and https://example.org')
            self.assertEqual(read.call_count,2)
            self.assertEqual(self.e.files.last.suffix,'.docx')
