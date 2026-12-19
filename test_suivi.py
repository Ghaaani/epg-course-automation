"""V0.15. Tests hors ligne. Aucun compte de production n’est utilisé."""
import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

import core, epg, suivi, suivi_sheets as gs, diffusion_epg as ep, avis_whatsapp as wa

STUDENT={"name":"Alex Exemple","id":"6","matricule":"EPG-2099-9006"}
REG={"label":"2026-2027 · Logistique","value":"53"}
TITLE="International Transport Law, Incoterms 2020 and Cargo Insurance"


def course():
    plan={"title":TITLE,"code":"EPG-EXAMPLE","description":"Test","objectives":"Test",
          "chapters":[{"title":"Chapter 1","description":"Test","videos":[{"n":1,"title":"Transport"}]}]}
    return {"plan":plan,"files":[{"n":1,"src":"https://drive.google.com/file/d/ex/preview","drive_id":"ex",
             "original":"001 - Transport.mp4","prepared":"001 - Transport.mp4","size":1000}],
             "epg_complete":True,"epg_verified":{"1":"https://drive.google.com/file/d/ex/preview"},
             "language":"en","module_url":epg.BASE+"/admin/modules/139"}


def data():
    return suivi.assignment_data(STUDENT,REG,5,"2026-12-16","",0)


def published():
    state=course()
    state["after_upload"]={"identity":suivi.identity(state),"published":{"at":"2026-12-15"}}
    return state


def assigned():
    state=published()
    state["after_upload"]["assigned"]=data()
    return state


def detail(text="M1\nFirst course\nhttps://example.org/\n"):
    return {"row":9,"name":"Exemple Alex","program":"Licence · Logistique",
            "cell":{"userEnteredValue":{"stringValue":text},"textFormatRuns":[
                {"startIndex":16,"format":{"link":{"uri":"https://example.org/"}}}]}}


class FakeTracker(gs.Tracker):
    def __init__(self):
        self.info=detail()
        self.written=[]
        self.fail=False

    def people(self,name):
        return [9]

    def detail(self,row,name):
        return copy.deepcopy(self.info)

    def request(self,suffix="",params=None,body=None):
        assert suffix==":batchUpdate"
        self.written.append(body)
        update=body["requests"][0]["updateCells"]
        self.info["cell"]=update["rows"][0]["values"][0]
        if self.fail:
            raise RuntimeError("timeout")
        return {}


class TestFollowUp(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.s=assigned()
        self.enterContext(patch.object(gs,"GID",123))
        self.enterContext(patch.object(gs,"BOOK","SYNTHETIC_BOOK_ID"))

    def test_folder_info(self):
        for name, expected in [(r"C:\Cours\5. M5 Exemple_Camille - Final",(5,"Exemple Camille")),
                              ("M2 TEST_SAM - Final",(2,"TEST SAM")),
                              ("3. Module 01 - Jean-Pierre_Dupont - Final",(1,"Jean-Pierre Dupont")),
                              ("M5_Exemple_Alex_Final",(5,"Exemple Alex")),
                              ("Alex_Exemple M05 - Final",(5,"Alex Exemple")),
                              ("5. M2 M4 Alex",(None,"")),("Final",(None,""))]:
            with self.subTest(name=name):
                self.assertEqual(suivi.folder_info(name),expected)

    def test_names(self):
        self.assertTrue(suivi.same_person("Zoë Ben-Ali","BEN_ALI ZOE"))
        self.assertFalse(suivi.same_person("Exemple","Alex Exemple"))
        self.assertFalse(suivi.same_person("Ann Lee","Anne Lee"))
        self.assertFalse(suivi.same_person("Ben Ben Ali","Ben Ali"))

    def test_only_exact_students(self):
        link=ep.CREATE+"?student_id=6"
        label="EPG-2099-9006 — Alex Exemple"
        self.assertEqual(ep.candidate(link,label,"Exemple Alex"),STUDENT)
        for href,text in [("https://example.org/admin/module-assignments/create?student_id=6",label),
                          (link+"&student_id=8",label),(link,label+" Jr"),(link,"Alex Exemple")]:
            self.assertIsNone(ep.candidate(href,text,"Alex Exemple"))

    def test_incomplete_or_translating(self):
        for change in ({"epg_complete":False},{"language_change":{"target":"fr"}},{"epg_verified":{}},
                       {"pending_resource":1},{"module_url":"http://example.invalid/"},{"pending_chapter":2}):
            with self.assertRaises(ValueError):suivi.record(dict(self.s,**change))

    def test_binding(self):
        self.s["plan"]["title"]="Another course"
        with self.assertRaises(ValueError):suivi.record(self.s)

    def test_confirmation_each_step(self):
        for action,state in [("published",course()),("assigned",published()),("sheet",assigned()),("whatsapp",assigned())]:
            with self.assertRaises(ValueError):suivi.begin(self.folder,state,action,{},confirmed=False)
            self.assertFalse((self.folder/core.STATE).exists())

    def test_duplicate_blocked_and_release_requires_decision(self):
        suivi.begin(self.folder,self.s,"whatsapp",{"contact":"Alex Exemple"},confirmed=True)
        resumed=core.load(self.folder)
        with self.assertRaises(ValueError):suivi.begin(self.folder,resumed,"whatsapp",{},confirmed=True)
        with self.assertRaises(ValueError):suivi.resolve(self.folder,resumed,"whatsapp",happened=False)
        suivi.resolve(self.folder,resumed,"whatsapp",happened=True,checked=True)
        with self.assertRaises(ValueError):suivi.begin(self.folder,resumed,"whatsapp",{},confirmed=True)

    def test_opening_date_order(self):
        self.assertEqual(data()["order"],0)
        self.assertEqual(data()["number"],5)
        with self.assertRaises(ValueError):suivi.assignment_data(STUDENT,REG,5,"2026-12-30","2026-12-29",0)

    def test_duplicate_and_conflict(self):
        for text, expected in [("M5\n"+TITLE+" \n","exists"),("Module 05 : "+TITLE,"exists"),
            ("M5\nInternational Transport Law, Incoterms and Cargo Insurance","conflict"),
            ("M5\nold\nM5\nnew","conflict"),("M5\n\nM6\nnew","conflict"),("M50\ntext\n","append"),
            ("M1\nOld\nM5\n","append"),("M5","append"),("","append")]:
            actual,updated=gs.inspect_cell({"userEnteredValue":{"stringValue":text}},5,TITLE)
            self.assertEqual(actual,expected,text)
            if actual=="append":
                self.assertTrue(updated.startswith(text))
                self.assertTrue(updated.endswith(TITLE))
                self.assertEqual(updated.count("M5\n"),1)
            else:self.assertEqual(updated,text)

    def test_avoid_special_cells(self):
        for c in ({"userEnteredValue":{"formulaValue":"=A1"}},{"dataValidation":{"strict":True}},
                  {"chipRuns":[{"startIndex":1}]},{"formattedValue":"formula result"},
                  {"userEnteredFormat":{"textFormat":{"link":{"uri":"https://example.org"}}}}):
            with self.assertRaises(ValueError):gs.inspect_cell(c,5,TITLE)

    def test_run_break_unicode(self):
        c=detail("M1\n🚚 transport et https://example.org")["cell"]
        runs=gs.runs_after(c)
        self.assertEqual(runs[-1]["startIndex"],len(gs.cell_text(c))+1)
        self.assertEqual(runs[-1]["format"],{})
        self.assertEqual(runs[0],c["textFormatRuns"][0])

    def test_sheet_preserve_and_confirm(self):
        api=FakeTracker()
        prev=api.preview(self.s)[0]
        with self.assertRaises(ValueError):api.apply(self.folder,self.s,prev)
        self.assertFalse(api.written)
        api.apply(self.folder,self.s,prev,confirmed=True)
        result=api.written[0]["requests"][0]["updateCells"]
        self.assertEqual(result["start"],{"rowIndex":8,"columnIndex":13,"sheetId":gs.GID})
        self.assertEqual(result["fields"],"userEnteredValue,textFormatRuns")
        self.assertEqual(gs.cell_text(api.info["cell"]),gs.cell_text(prev["cell"])+"M5\n"+TITLE)
        self.assertEqual(api.info["cell"]["textFormatRuns"][0],prev["cell"]["textFormatRuns"][0])
        self.assertIn("sheet",suivi.record(core.load(self.folder)))

    def test_sheet_row_changed(self):
        api=FakeTracker()
        old=api.preview(self.s)[0]
        api.info["cell"]["userEnteredValue"]["stringValue"]+="someone else"
        with self.assertRaises(ValueError):api.apply(self.folder,self.s,old,confirmed=True)
        self.assertFalse(api.written)

    def test_sheet_duplicate_after_reopen(self):
        api=FakeTracker()
        api.info=detail("M5\n"+TITLE)
        api.apply(self.folder,self.s,api.preview(self.s)[0],confirmed=True)
        self.assertFalse(api.written)
        self.assertEqual(suivi.record(self.s)["sheet"]["action"],"exists")

    def test_sheet_unknown_response_never_retries(self):
        api=FakeTracker()
        api.fail=True
        with self.assertRaises(RuntimeError):api.apply(self.folder,self.s,api.preview(self.s)[0],confirmed=True)
        self.assertEqual(suivi.record(core.load(self.folder))["pending"]["step"],"sheet")
        with self.assertRaises(ValueError):api.apply(self.folder,self.s,api.preview(self.s)[0],confirmed=True)
        self.assertEqual(len(api.written),1)

    def test_wa(self):
        text=suivi.message(5,TITLE)
        self.assertIn("*Module 5 : "+TITLE+"*",text)
        self.assertIn("La Direction – EPG",text)
        self.assertTrue(wa.matches("Exemple Alex","Alex Exemple LICENCE PROFESSIONNELLE Logistique"))
        self.assertFalse(wa.matches("Alex Exemple","EXEMPLETYPE AUTRE"))
        self.assertFalse(wa.matches("Exemple","Alex Exemple"))
        page=Mock()
        with self.assertRaises(ValueError):wa.send(page,self.folder,self.s,{"label":"Alex Exemple"},text)
        page.goto.assert_not_called()
        with self.assertRaises(ValueError):wa.send(page,self.folder,course(),{"label":"Alex Exemple"},text,confirmed=True)
        page.goto.assert_not_called()

    def test_tracker_reads_targeted_ranges(self):
        api=gs.Tracker("testing")
        meta={"spreadsheetId":gs.BOOK,"sheets":[{"properties":{"sheetId":gs.GID,"title":gs.NAME,"gridProperties":{"rowCount":1000}}}]}
        header={"values":[["Nom et Prénom"]+[""]*10+["Modules étudiés durant l’année en cours"]]}
        names={"values":[[],["Exemple Alex"],["Alex"],["Alex Exemple"]]}
        with patch.object(api,"request",side_effect=[meta,header,names]) as req:
            self.assertEqual(api.people("Alex Exemple"),[3,5])
            self.assertIn("C2%3AC1000",req.call_args.args[0])

    def test_tracker_rejects_changed_identity(self):
        api=gs.Tracker("testing")
        fake={"sheets":[{"properties":{"sheetId":gs.GID},"data":[{"startRow":8,"startColumn":2,"rowData":[{"values":[{"formattedValue":"Other Person"}]}]},
                {"startRow":8,"startColumn":10},{"startRow":8,"startColumn":13}]}]}
        with patch.object(api,"request",return_value=fake):
            with self.assertRaises(RuntimeError):api.detail(9,"Alex Exemple")


if __name__=="__main__":unittest.main()
