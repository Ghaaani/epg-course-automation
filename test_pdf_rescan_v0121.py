import tempfile
import unittest
from pathlib import Path
import core

class PDFRescanTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.folder=Path(self.tmp.name)
        self.names=['Chapitre 01 - Flotte','Chapitre 02 - Maintenance']
        for name in self.names: (self.folder/(name+'.mp4')).write_bytes(b'video')
        self.state=core.scan_course(self.folder)
        self.state['language']='fr'
        core.save(self.folder,self.state)
        self.old=(self.folder/core.STATE).read_bytes()
    def tearDown(self): self.tmp.cleanup()
    def pair(self):
        v=self.folder/'Videos';v.mkdir()
        p=self.folder/'Pdfs';p.mkdir()
        for name in self.names:
            (self.folder/(name+'.mp4')).rename(v/(name+'.mp4'))
            (p/(name+'.pdf')).write_bytes(b'%PDF-1.7\nexample')
        return p
    def test_initial_capitalized_folders(self):
        self.pair(); state=core.scan_course(self.folder)
        self.assertEqual(state['mode'],'video_pdf')
        self.assertEqual(len(core.pdf_sources(self.folder,state)),2)
    def test_normal_video_only_unchanged(self):
        self.assertFalse(core.needs_pdf_rescan(self.folder,self.state))
        self.assertIsNone(core.pdf_rescan_candidate(self.folder,self.state))
        self.assertEqual(core.pdf_sources(self.folder,self.state),{})
    def test_saved_video_manifest_migrates_with_backup(self):
        p=self.pair();(p/'Other.pdf').write_bytes(b'%PDF-1.7\nextra')
        self.assertTrue(core.needs_pdf_rescan(self.folder,self.state))
        candidate=core.pdf_rescan_candidate(self.folder,self.state)
        self.assertEqual(candidate['excluded_pdfs'],['Pdfs/Other.pdf'])
        self.assertEqual((self.folder/core.STATE).read_bytes(),self.old)
        updated=core.confirm_pdf_rescan(self.folder,self.state,candidate,'fr')
        self.assertEqual(updated,core.load(self.folder))
        self.assertEqual(len(core.pdf_sources(self.folder,updated)),2)
        backups=list(self.folder.glob('.epg-course.before-pdf-*.json'))
        self.assertEqual(len(backups),1)
        self.assertEqual(backups[0].read_bytes(),self.old)
        self.assertFalse(core.needs_pdf_rescan(self.folder,updated))
    def test_mismatch_does_not_change_state(self):
        p=self.pair();(p/(self.names[0]+'.pdf')).rename(p/'Chapitre 01 - Autre.pdf')
        with self.assertRaisesRegex(ValueError,'introuvable'): core.pdf_rescan_candidate(self.folder,self.state)
        self.assertEqual((self.folder/core.STATE).read_bytes(),self.old)
    def test_prepared_or_remote_state_blocked(self):
        self.pair()
        for extra in ({'module_url':'https://example.test/module/1'},{'remote':'drive:course'},{'module_attempted':True}):
            with self.assertRaisesRegex(ValueError,'progression'): core.pdf_rescan_candidate(self.folder,dict(self.state,**extra))
        state=core.load(self.folder);state['files'][0]['prepared']='file.mp4'
        with self.assertRaisesRegex(ValueError,'progression'): core.pdf_rescan_candidate(self.folder,state)
        out=self.folder/'EPG_PREPARED';out.mkdir();(out/'partial.mp4').write_bytes(b'partial')
        with self.assertRaisesRegex(ValueError,'copies préparées'): core.pdf_rescan_candidate(self.folder,self.state)
    def test_no_silent_video_only_processing(self):
        self.pair()
        with self.assertRaisesRegex(ValueError,'actualisez'): core.pdf_sources(self.folder,self.state)
    def test_changed_pdf_after_preview_blocks_confirmation(self):
        p=self.pair();candidate=core.pdf_rescan_candidate(self.folder,self.state)
        (p/(self.names[0]+'.pdf')).write_bytes(b'%PDF-1.7\nchanged')
        with self.assertRaisesRegex(ValueError,'modifiés'): core.confirm_pdf_rescan(self.folder,self.state,candidate,'fr')
        self.assertEqual((self.folder/core.STATE).read_bytes(),self.old)

if __name__=='__main__':unittest.main()
