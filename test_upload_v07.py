import json, tempfile, unittest, subprocess, shutil
from pathlib import Path
from unittest.mock import patch
import core
from test_core import sample

class BatchTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.folder=Path(self.tmp.name)
        p=sample(); p['chapters'][0]['videos']=[{'n':i,'title':f'Leçon {i}'} for i in range(1,13)]
        for i in range(1,13): (self.folder/f'{i:03d} - Source.mp4').write_bytes(str(i).encode())
        self.state={'files':core.scan(self.folder),'plan':core.parse_plan(json.dumps(p),12)}
        core.prepare(self.folder,self.state);self.remote={};self.batches=[];self.lists=0
        self.root='Cours 2:PlateformeEPG';self.fail=False
    def tearDown(self):self.tmp.cleanup()
    def command(self,*args):
        if args[0]=='mkdir':return ''
        if args[0]=='lsjson':
            if '--dirs-only' in args:return '[]'
            self.lists+=1;return json.dumps(list(self.remote.values()))
        raise AssertionError(args)
    def transfer(self,args,progress):
        self.assertEqual(args[0],'copy');self.assertIn('--immutable',args);self.assertIn('--checksum',args)
        names=Path(args[args.index('--files-from-raw')+1]).read_text(encoding='utf8').splitlines()
        self.batches.append((names,args[args.index('--transfers')+1],args[args.index('--drive-chunk-size')+1]))
        for name in (names[:2] if self.fail else names):
            path=Path(args[1])/name
            self.assertNotIn(name,self.remote)
            self.remote[name]={'Name':name,'Size':path.stat().st_size,'ID':'id'+name[:3],'Hashes':{'md5':core.digest(path)}}
        if self.fail:raise RuntimeError('network interrupted')
    def run_upload(self,**kwargs):
        with patch('core.run_rclone',side_effect=self.command),patch('core.run_transfer',side_effect=self.transfer):
            core.upload(self.folder,self.state,self.root,**kwargs)
    def test_batches_and_reuse(self):
        self.run_upload()
        self.assertEqual([len(b[0]) for b in self.batches],[5,5,2]);self.assertEqual(self.lists,4)
        self.assertEqual(self.batches[0][1:],('2','64M'))
        self.assertEqual(sum(bool(f.get('drive_id')) for f in core.load(self.folder)['files']),12)
        self.run_upload();self.assertEqual(len(self.batches),3);self.assertEqual(self.lists,5)
    def test_partial_recovery(self):
        self.fail=True
        with self.assertRaisesRegex(RuntimeError,'2/12'):self.run_upload()
        self.state=core.load(self.folder);self.fail=False;self.run_upload()
        self.assertEqual(len(self.remote),12)
        self.assertEqual([len(b[0]) for b in self.batches],[5,5,5])
    def test_missing_confirmed_id_blocks(self):
        self.run_upload();del self.remote[self.state['files'][0]['prepared']]
        with self.assertRaisesRegex(ValueError,'introuvable'):self.run_upload()
        self.assertEqual(len(self.batches),3)
    def test_duplicate_blocks(self):
        self.run_upload();v=next(iter(self.remote.values()));self.remote['duplicate']=dict(v,ID='different')
        with self.assertRaisesRegex(ValueError,'Duplicate'):self.run_upload()
        self.assertEqual(len(self.batches),3)
    def test_resolution_gate(self):
        with patch('core.quality_report',return_value=[{'Fichier':'low.mp4','Résolution courte':360,'État':'OK'}]):
            with self.assertRaisesRegex(ValueError,'480p'):self.run_upload(min_resolution=480)
        self.assertEqual(self.lists,0);self.assertEqual(self.batches,[])
    def test_single_transfer(self):
        self.run_upload(batch_size=1,transfers=5,chunk_mb=32)
        self.assertEqual(len(self.batches),12);self.assertTrue(all(b[1:] == ('1','32M') for b in self.batches))
    def test_real_probe(self):
        if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):self.skipTest('FFmpeg absent')
        path=self.folder/'hd.mp4'
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=size=1280x720:rate=1','-t','1','-c:v','mpeg4',str(path)],check=True)
        self.assertEqual(core.video_quality(path)['Résolution courte'],720)

if __name__=='__main__':unittest.main()
