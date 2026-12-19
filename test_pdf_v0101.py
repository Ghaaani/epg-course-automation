"""Regression: Python metadata regex must also compile in Playwright/JavaScript."""
import json, shutil, subprocess, tempfile, unittest
from pathlib import Path
from unittest.mock import Mock, patch
import epg
from test_core import sample

class PDFRegexCompatibility(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'Node.js required for JS regex test')
    def test_js_engine_accepts_pattern(self):
        for filename in ['Chapter 01 - International Trade Contracts and Legal Framework of Transport.pdf', 'Électricité (A+B) [2].pdf']:
            pattern=epg.metadata_pattern(filename)
            result=subprocess.run(['node','-e','const [p,n]=JSON.parse(process.argv[1]); const re=new RegExp(p,"i"); if(!re.test(n+" (124 Ko)") || re.test(n+".wrong (124 Ko)")) process.exit(1);',json.dumps([pattern.pattern,filename])],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(pattern.fullmatch(filename+' (124 Ko)').groups(),('124','Ko'))

    def test_resume_existing_pdf_without_submitting(self):
        with tempfile.TemporaryDirectory() as td:
            v={'n':1,'title':'Trade','kind':'pdf'}
            c={'title':'Chapter 1','videos':[{'n':1,'title':'Trade'},v]}
            state={'pending_resource':'pdf:1'}
            with patch('epg.module_page'),patch('epg.verify_resource',return_value='metadata'),patch('epg.chapter_card',return_value=Mock()),patch('epg.chapter_inventory'),patch('epg.submit') as submit:
                self.assertEqual(epg.add_resource(Mock(),epg.BASE+'/admin/modules/1',sample(),c,v,Path(td)/'chapter.pdf',2,td,state),'metadata')
            submit.assert_not_called()
            self.assertNotIn('pending_resource',state)

    def test_playwright_locator(self):
        from playwright.sync_api import sync_playwright, Error
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'Chapter 01 - Trade (A+B).pdf'
            path.write_bytes(b'%PDF-1.7\n'+b'0'*(124*1024-9))
            with sync_playwright() as pw:
                executable=__import__('os').getenv('EPG_TEST_CHROMIUM') or shutil.which('chromium') or shutil.which('google-chrome')
                if not executable: self.skipTest('Chromium unavailable')
                try: browser=pw.chromium.launch(executable_path=executable,headless=True,args=['--no-sandbox'])
                except Error as exc: self.skipTest('Chromium cannot launch: '+str(exc).splitlines()[0])
                try:
                    page=browser.new_page()
                    page.set_content('<form><label>Fichier</label><input type="file"><p>'+path.name+' (124 Ko)</p></form>')
                    self.assertEqual(epg.confirm_pdf_metadata(page.locator('form'),path),'metadata')
                finally: browser.close()
