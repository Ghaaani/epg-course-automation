import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import core

def sample():
    return {"title":"Formation de test","code":"EPG-TEST","description":"Description","objectives":"Objectifs","hours":None,"chapters":[{"title":"Chapitre 1","description":"Description 1","videos":[{"n":1,"title":"Introduction"},{"n":2,"title":"Installation"}]}]}
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.folder=Path(self.tmp.name)
        (self.folder/"002 - Old B.mp4").write_bytes(b"test2")
        (self.folder/"001 - Old A.mp4").write_bytes(b"test1")
        self.state={"files":core.scan(self.folder),"plan":core.parse_plan(json.dumps(sample()),2)}
        core.save(self.folder,self.state)
    def tearDown(self):self.tmp.cleanup()
    def test_scan_and_resume(self):
        self.assertEqual(self.state["files"][0]["original"],"001 - Old A.mp4")
        out=core.prepare(self.folder,self.state)
        core.prepare(self.folder,self.state)
        self.assertEqual((out/"001 - Introduction.mp4").read_bytes(),b"test1")
        self.assertTrue((self.folder/"001 - Old A.mp4").exists())
        self.assertEqual(core.load(self.folder)["files"][1]["prepared"],"002 - Installation.mp4")
    def test_gaps(self):
        (self.folder/"002 - Old B.mp4").rename(self.folder/"003 - Old B.mp4")
        files=core.scan(self.folder)
        self.assertEqual([f["n"] for f in files],[1,2])
        self.assertEqual([f["original"] for f in files],["001 - Old A.mp4","003 - Old B.mp4"])
        self.assertIn("002",core.numbering_warning(files))
    def test_playlist_missing_007(self):
        folder=self.folder/"playlist"
        folder.mkdir()
        source_numbers=[1,2,3,4,5,6,8,9,10]
        for n in reversed(source_numbers):
            (folder/f"{n:03d} - Electricite automobile.mp4").write_bytes(str(n).encode())
        files=core.scan(folder)
        self.assertEqual([f["n"] for f in files],list(range(1,10)))
        self.assertEqual([core.number(Path(f["original"])) for f in files],source_numbers)
        self.assertIn("007",core.numbering_warning(files))
        p=sample()
        p["chapters"][0]["videos"]=[{"n":n,"title":f"Leçon {n}"} for n in range(1,10)]
        state={"files":files,"plan":core.parse_plan(json.dumps(p),9)}
        out=core.prepare(folder,state)
        self.assertEqual((out/"007 - Leçon 7.mp4").read_bytes(),b"8")
        self.assertTrue((folder/"008 - Electricite automobile.mp4").exists())
    def test_non_one_start(self):
        (self.folder/"001 - Old A.mp4").rename(self.folder/"005 - Old A.mp4")
        (self.folder/"002 - Old B.mp4").rename(self.folder/"006 - Old B.mp4")
        files=core.scan(self.folder)
        self.assertEqual([f["n"] for f in files],[1,2])
        self.assertIn("001–004",core.numbering_warning(files))
    def test_duplicate_number_rejected(self):
        (self.folder/"001 - Duplicate.mp4").write_bytes(b"duplicate")
        with self.assertRaisesRegex(ValueError,"Duplicate filename numbers"):core.scan(self.folder)
    def test_consecutive_numbering(self):
        self.assertIsNone(core.numbering_warning(core.scan(self.folder)))
    def test_plan_rejects_missing_or_duplicate(self):
        p=sample();p["chapters"][0]["videos"][1]["n"]=1
        with self.assertRaises(ValueError):core.parse_plan(json.dumps(p),2)
    def test_filename_conflict(self):
        out=core.prepare(self.folder,self.state)
        (out/"001 - Introduction.mp4").write_bytes(b"wrong")
        with self.assertRaises(ValueError):core.prepare(self.folder,self.state)
    def test_thumbnail(self):
        from PIL import Image
        p=core.make_thumbnail(self.folder,self.state)
        with Image.open(p) as image:self.assertEqual(image.size,(1600,900))
    def test_ai_thumbnail(self):
        import io
        from PIL import Image
        b=io.BytesIO()
        Image.new("RGB",(900,600),"green").save(b,format="WEBP")
        before=self.state["plan"].copy()
        path=core.import_thumbnail(self.folder,self.state,b.getvalue())
        self.assertEqual(core.load(self.folder)["thumbnail_file"],"EPG_thumbnail_AI.jpg")
        self.assertEqual(core.load(self.folder)["plan"],before)
        with Image.open(path) as im:
            self.assertEqual(im.size,(1600,900))
            self.assertEqual(im.format,"JPEG")
        self.assertLess(path.stat().st_size,5_000_000)
        with self.assertRaises(Exception):
            core.import_thumbnail(self.folder,self.state,b"not an image")
        self.assertEqual(core.load(self.folder)["thumbnail_file"],path.name)
    def test_prompts(self):
        import thumbnail
        self.assertIn("highest available reasoning",core.prompt(self.state["files"]))
        self.assertIn("001 - Old A.mp4",core.prompt(self.state["files"]))
        self.assertIn("Formation de test",thumbnail.prompt(self.state["plan"],2))
    def test_drive_mock(self):
        core.prepare(self.folder,self.state)
        first=self.state["files"][0]
        first_path=self.folder/"EPG_PREPARED"/first["prepared"]
        # Simulate an upload that completed but was not yet recorded by V0.4.
        remote={first_path.name:{"Name":first_path.name,"Size":first_path.stat().st_size,
                "ID":"id001","Hashes":{"md5":core.digest(first_path)}}}
        copied=[]
        def rclone(*args):
            cmd=args[0]
            if cmd=="mkdir":return ""
            if cmd=="lsjson":return "[]" if "--dirs-only" in args else json.dumps(list(remote.values()))
            if cmd=="copyto":
                path=Path(args[1])
                copied.append(path.name)
                remote[path.name]={"Name":path.name,"Size":path.stat().st_size,"ID":"id"+path.name[:3],"Hashes":{"MD5":core.digest(path)}}
                return ""
            if cmd=="link":
                name=args[1].rsplit("/",1)[-1]
                return "https://drive.google.com/open?id="+remote[name]["ID"]
            raise AssertionError(args)
        def transfer(args, progress):
            for name in Path(args[args.index("--files-from-raw")+1]).read_text(encoding="utf-8").splitlines():
                rclone("copyto",str(Path(args[1])/name))
        with patch("core.run_rclone",side_effect=rclone), patch("core.run_transfer",side_effect=transfer):
            core.upload(self.folder,self.state,"epgdrive:PlateformeEPG")
            core.upload(self.folder,self.state,"epgdrive:PlateformeEPG")
            core.share(self.folder,self.state)
        self.assertEqual(len(remote),2)
        self.assertEqual(copied,[self.state["files"][1]["prepared"]])
        self.assertEqual(self.state["files"][0]["src"],"https://drive.google.com/file/d/id001/preview")
    def test_checksum_formats_and_safety(self):
        path=self.folder/"001 - Old A.mp4"
        md5=core.digest(path)
        for key in ("md5","MD5","Md5"):
            core.verify_drive_checksum(path,{"Hashes":{key:md5.upper()}})
        for hashes in ({},{"md5":""},{"md5":"0"*32},{"MD5":md5,"md5":"0"*32}):
            with self.subTest(hashes=hashes), self.assertRaises(ValueError):
                core.verify_drive_checksum(path,{"Hashes":hashes})
    def test_same_size_wrong_hash_does_not_overwrite(self):
        out=core.prepare(self.folder,self.state)
        path=out/self.state["files"][0]["prepared"]
        item={"Name":path.name,"Size":path.stat().st_size,"ID":"id001","Hashes":{"md5":"0"*32}}
        calls=[]
        def rclone(*args):
            calls.append(args)
            if args[0]=="mkdir":return ""
            if args[0]=="lsjson":return "[]" if "--dirs-only" in args else json.dumps([item])
            raise AssertionError(args)
        with patch("core.run_rclone",side_effect=rclone):
            with self.assertRaisesRegex(ValueError,"MD5 différentes"):
                core.upload(self.folder,self.state,"epgdrive:PlateformeEPG")
        self.assertNotIn("drive_id",self.state["files"][0])
        self.assertFalse(any(c[0]=="copyto" for c in calls))
if __name__=="__main__":unittest.main()
