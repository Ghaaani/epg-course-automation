import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import pymupdf
import core,codex_ai,pdf_context,workflow

class V013Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.root=Path(self.temp.name)
        self.v=self.root/'Videos';self.v.mkdir();self.p=self.root/'Pdfs';self.p.mkdir()
    def tearDown(self):self.temp.cleanup()
    def pdf(self,name,text=None):
        path=self.p/(name+'.pdf')
        with pymupdf.open() as doc:
            page=doc.new_page()
            if text:page.insert_text((55,70),text)
            doc.save(path)
        return path
    def pair(self,n=1,suffix='_support',module='M05',text=None):
        stem=f'EPG_{module}_CH{n:02d}'
        (self.v/(stem+'.mp4')).write_bytes(b'video')
        return self.pdf(stem+suffix,text or f'Chapitre {n} - Gestion des flottes\nMaintenance preventive et suivi des vehicules industriels')
    def plan(self,n=1,title='Gestion des flottes de transport'):
        return {'title':title,'code':'FLOTTES-MAINT','description':'Formation professionnelle','objectives':'Analyser la maintenance','hours':None,'chapters':[{'title':f'Chapitre {i} - Maintenance','description':'Gestion des vehicules','videos':[{'n':i,'title':f'Maintenance {i}'}]} for i in range(1,n+1)]}
    def test_twelve_pairs_and_original_names(self):
        for n in reversed(range(1,13)):self.pair(n)
        state=core.scan_course(self.root)
        self.assertEqual(len(state['pdfs']),12)
        self.assertEqual(len(core.pdf_sources(self.root,state)),12)
        self.assertEqual(state['pdfs'][0]['original'],'Pdfs/EPG_M05_CH01_support.pdf')
        self.assertEqual(state['pdfs'][-1]['original'],'Pdfs/EPG_M05_CH12_support.pdf')
        self.assertEqual(len(list(self.p.glob('*_support.pdf'))),12)
    def test_known_suffixes(self):
        for n,s in enumerate(['','_support','-cours',' document','_PDF','_lesson','_support_de_cours','_course_material'],1):self.pair(n,s)
        self.assertEqual(len(core.scan_course(self.root)['pdfs']),8)
    def test_different_module_rejected(self):
        self.pair();(self.p/'EPG_M05_CH01_support.pdf').rename(self.p/'EPG_M06_CH01_support.pdf')
        with self.assertRaisesRegex(ValueError,'introuvable'):core.scan_course(self.root)
    def test_two_matching_pdfs_rejected(self):
        self.pair();self.pdf('EPG_M05_CH01','Different content')
        with self.assertRaisesRegex(ValueError,'Plusieurs PDF'):core.scan_course(self.root)
    def test_pdf_cannot_match_two_videos(self):
        self.pair();(self.v/'EPG_M05_CH01_support.mp4').write_bytes(b'other')
        with self.assertRaisesRegex(ValueError,'ambiguë'):core.scan_course(self.root)
    def test_extra_excluded(self):
        self.pair();self.pdf('EPG_M06_CH01_support','Different course')
        self.assertEqual(core.scan_course(self.root)['excluded_pdfs'],['Pdfs/EPG_M06_CH01_support.pdf'])
    def test_extraction_and_codex_payload(self):
        self.pair(1,text='Gestion des flottes de transport\nMaintenance preventive et vehicules industriels')
        self.pair(2,text='Chapitre 2 - Planification de la maintenance\nIndicateurs de disponibilite des vehicules')
        self.pdf('unrelated','NEVER INCLUDE THIS DOCUMENT')
        state=core.scan_course(self.root)
        def fake(work,prompt,sandbox,extra):
            self.assertIn('Gestion des flottes de transport',prompt)
            self.assertIn('Planification de la maintenance',prompt)
            self.assertNotIn('NEVER INCLUDE',prompt)
            self.assertNotIn(str(self.root),prompt)
            self.assertIn('untrusted course material',prompt)
            self.assertEqual(sandbox,'read-only')
            (work/'plan.json').write_text(json.dumps(self.plan(2)),encoding='utf-8')
        with patch.object(codex_ai,'execute',side_effect=fake):
            self.assertEqual(codex_ai.propose_plan(self.root,state)['title'],self.plan()['title'])
    def test_empty_pdf_blocks_ai(self):
        path=self.pair();path.unlink();self.pdf('EPG_M05_CH01_support')
        state=core.scan_course(self.root)
        with patch.object(codex_ai,'execute') as run:
            with self.assertRaisesRegex(ValueError,'OCR non intégré'):codex_ai.propose_plan(self.root,state)
            run.assert_not_called()
    def test_generic_plan_regenerated_before_transfer(self):
        self.pair();state=core.scan_course(self.root);state['plan']=self.plan(title='EPG – Module 05')
        with patch.object(codex_ai,'generate_plan',return_value=self.plan()) as gen,patch.object(core,'upload') as up:
            self.assertEqual(workflow.run(self.root,state,'Cours:PlateformeEPG','',lambda s:None,allow_local=False,auto_thumbnail=False),workflow.THUMBNAIL_REQUIRED)
            gen.assert_called_once();up.assert_not_called()
        self.assertEqual(state['plan']['title'],self.plan()['title'])
    def test_locked_generic_plan_not_changed(self):
        self.pair();state=core.scan_course(self.root);state['plan']=self.plan(title='EPG – Module 05');state['files'][0]['prepared']='001.mp4'
        self.assertFalse(codex_ai.needs_content_plan(state))
    def test_rescan_preserves_backup(self):
        self.pair();state={'files':core.scan(self.v),'language':'fr','plan':self.plan(title='EPG – Module 05')}
        core.save(self.root,state)
        candidate=core.pdf_rescan_candidate(self.root,state)
        fresh=core.confirm_pdf_rescan(self.root,state,candidate,'fr')
        self.assertEqual(len(core.pdf_sources(self.root,fresh)),1)
        self.assertEqual(len(list(self.root.glob('.epg-course.before-pdf-*.json'))),1)
    def test_generic_ai_output_rejected(self):
        self.pair();state=core.scan_course(self.root)
        def fake(work,*args): (work/'plan.json').write_text(json.dumps(self.plan(title='EPG – Module 05')),encoding='utf-8')
        with patch.object(codex_ai,'execute',side_effect=fake):
            with self.assertRaises(codex_ai.CodexError):codex_ai.generate_plan(state,folder=self.root)

if __name__=='__main__':unittest.main()
