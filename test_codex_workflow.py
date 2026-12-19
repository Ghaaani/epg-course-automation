import io, json, os, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, Mock
from PIL import Image
import core, codex_ai as ai, ai_thumbnail, workflow
from test_core import sample

def result(stdout="",stderr="",returncode=0):
    return SimpleNamespace(stdout=stdout,stderr=stderr,returncode=returncode)

class CodexTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.folder=Path(self.temp.name)
        self.state={"files":[{"n":1,"original":"001 - A.mp4"},{"n":2,"original":"002 - B.mp4"}],"language":"fr"}
        core.save(self.folder,self.state)
    def tearDown(self): self.temp.cleanup()

    def test_env_strips_api(self):
        with patch.dict(os.environ,{"OPENAI_API_KEY":"secret","CODEX_API_KEY":"secret","CODEX_ACCESS_TOKEN":"secret","OPENAI_BASE_URL":"bad","ANTHROPIC_API_KEY":"secret","AZURE_OPENAI_KEY":"secret","CODEX_HOME":"home"}):
            env=ai.clean_env()
        self.assertEqual(env["CODEX_HOME"],"home")
        for k in ("OPENAI_API_KEY","CODEX_API_KEY","CODEX_ACCESS_TOKEN","OPENAI_BASE_URL","ANTHROPIC_API_KEY","AZURE_OPENAI_KEY"):
            self.assertNotIn(k,env)

    def test_auth_fail_closed(self):
        for out in ("Logged in using an API key","Unknown","Not logged in","Logged in using ChatGPT and API key"):
            with patch.object(ai,"run_cli",return_value=result(out)):
                with self.assertRaises(ai.CodexError):ai.check_auth("codex",self.folder)
        with patch.object(ai,"run_cli",return_value=result(stderr="Logged in using ChatGPT")):
            self.assertTrue(ai.check_auth("codex",self.folder))

    def test_subscription_exec_flags(self):
        with patch.object(ai,"cli_path",return_value="codex"),patch.object(ai,"run_cli",side_effect=[result("Logged in using ChatGPT"),result()]) as run:
            ai.execute(self.folder,"prompt","read-only")
        args=run.call_args.args[1]
        self.assertIn('forced_login_method=chatgpt',args)
        self.assertIn("--ignore-user-config",args)
        self.assertIn("--ephemeral",args)
        self.assertIn("read-only",args)
        self.assertEqual(args[-1],"-")
        self.assertEqual(run.call_args.args[3],"prompt")
        self.assertEqual(run.call_count,2)

    def test_quota_no_retry(self):
        with patch.object(ai,"cli_path",return_value="codex"),patch.object(ai,"run_cli",side_effect=[result("Logged in using ChatGPT"),result(stderr="429 secret",returncode=1)]) as run:
            with self.assertRaisesRegex(ai.CodexError,"Limite Codex") as err:ai.execute(self.folder,"prompt","read-only")
        self.assertNotIn("secret",str(err.exception));self.assertEqual(run.call_count,2)

    def test_generate_plan_schema_and_validate(self):
        def fake(work,prompt,sandbox,extra,**kwargs):
            self.assertEqual(sandbox,"read-only")
            self.assertIn("--output-schema",extra)
            self.assertTrue((work/"schema.json").is_file())
            self.assertIn("001 - A.mp4",prompt)
            self.assertNotIn(str(self.folder),prompt)
            (work/"plan.json").write_text(json.dumps(sample()),encoding="utf-8")
        with patch.object(ai,"execute",side_effect=fake):
            proposed=ai.propose_plan(self.folder,self.state)
        self.assertEqual(proposed,sample())
        self.assertNotIn("plan",self.state)
        self.assertEqual(ai.current_proposal(core.load(self.folder)),sample())
        ai.commit_plan(self.folder,self.state,json.dumps(proposed))
        self.assertEqual(core.load(self.folder)["plan"],sample())
        self.assertNotIn("plan_proposal",self.state)

    def test_invalid_plan_no_state_change(self):
        original=(self.folder/core.STATE).read_bytes()
        def fake(work,*args,**kwargs):
            p=sample();p["chapters"][0]["videos"][1]["n"]=1
            (work/"plan.json").write_text(json.dumps(p))
        with patch.object(ai,"execute",side_effect=fake):
            with self.assertRaises(ai.CodexError):ai.propose_plan(self.folder,self.state)
        self.assertEqual((self.folder/core.STATE).read_bytes(),original)

    def test_paired_plan_rejects_grouping(self):
        self.state["mode"]="video_pdf"
        def fake(work,*args,**kwargs):
            (work/"plan.json").write_text(json.dumps(sample()))
        with patch.object(ai,"execute",side_effect=fake):
            with self.assertRaises(ai.CodexError):ai.generate_plan(self.state)

    def test_locked_plan(self):
        self.state["files"][0]["prepared"]="old"
        with patch.object(ai,"generate_plan") as gen:
            with self.assertRaises(ValueError):ai.propose_plan(self.folder,self.state)
            gen.assert_not_called()
        with self.assertRaises(ValueError):ai.commit_plan(self.folder,self.state,json.dumps(sample()))

    def test_workflow_pauses_and_resumes_after_manual_image(self):
        calls=[]
        def step(name):return lambda *a,**k:calls.append(name)
        with patch.object(ai,"generate_plan",return_value=sample()) as gen,patch.object(core,"make_thumbnail") as local,patch.object(core,"prepare",side_effect=step("prepare")),patch.object(core,"upload",side_effect=step("upload")),patch.object(core,"share",side_effect=step("share")),patch.object(workflow.epg,"import_epg",side_effect=step("epg")):
            self.assertEqual(workflow.run(self.folder,self.state,"Cours:PlateformeEPG","",lambda s:None,allow_local=False,auto_thumbnail=False),workflow.THUMBNAIL_REQUIRED)
            self.assertEqual(calls,[])
            self.assertEqual(core.load(self.folder)["plan"],sample())
            self.state=core.load(self.folder)
            b=io.BytesIO();Image.new("RGB",(1600,900),"blue").save(b,"PNG")
            core.import_thumbnail(self.folder,self.state,b.getvalue())
            self.assertEqual(workflow.run(self.folder,self.state,"Cours:PlateformeEPG","",lambda s:None,allow_local=False,auto_thumbnail=False),"complete")
            gen.assert_called_once();local.assert_not_called()
        self.assertEqual(calls,["prepare","upload","share","epg"])

    def test_workflow_plan_error_blocks_upload(self):
        with patch.object(ai,"generate_plan",side_effect=ai.CodexError("quota")),patch.object(core,"upload") as upload:
            with self.assertRaises(ai.CodexError):workflow.run(self.folder,self.state,"Cours:PlateformeEPG","",lambda s:None,allow_local=True)
            upload.assert_not_called()
        self.assertNotIn("plan",self.state)

    def test_missing_image_blocks_without_fallback(self):
        self.state["plan"]=sample()
        with patch.object(core,"make_thumbnail") as local,patch.object(core,"prepare") as prepare:
            self.assertEqual(workflow.run(self.folder,self.state,"Cours:PlateformeEPG","",lambda s:None,allow_local=True,auto_thumbnail=False),workflow.THUMBNAIL_REQUIRED)
            prepare.assert_not_called();local.assert_not_called()

    def test_pending_thumbnail_blocks(self):
        self.state["ai_thumbnail_pending"]={"model":"legacy"}
        with patch.object(ai,"generate_plan") as gen:
            with self.assertRaises(ValueError):workflow.run(self.folder,self.state,"Cours:PlateformeEPG","",lambda s:None,auto_thumbnail=False)
            gen.assert_not_called()

    def test_invalid_url_before_ai(self):
        with patch.object(ai,"generate_plan") as gen:
            with self.assertRaises(ValueError):workflow.run(self.folder,self.state,"Cours:PlateformeEPG","https://example.com",lambda s:None)
            gen.assert_not_called()

    def test_existing_draft_inspected_before_transfer(self):
        self.state["plan"]=sample()
        self.state["module_url"]="https://platforme.epg.ma/admin/modules/123"
        with patch.object(workflow.epg,"inspect_epg",side_effect=RuntimeError("not draft")),patch.object(core,"upload") as upload:
            with self.assertRaises(RuntimeError):workflow.run(self.folder,self.state,"Cours:PlateformeEPG","",lambda s:None)
            upload.assert_not_called()
