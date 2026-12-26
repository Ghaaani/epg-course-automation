"""Local regression tests for generated EPG videos and their titled PDFs."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import pymupdf
import core, epg, pdf_context

TITLES = """La_qualite_dans_la_confection_de_vetements_professionnels
Comment_lire_les_articles_de_l_edition_2015
Contexte_parties_interessees_et_limites_du_systeme
Leadership_risques_et_objectifs
Tracer_la_cartographie_et_construire_le_modele_SIPOC
Pilote_de_processus_et_indicateurs_d_efficacite
Competence_mesure_et_maitrise_des_documents
Conception_prestataire_externe_et_liberation
Planifier_une_experience_mesurable
Executer_a_echelle_limitee
Verifier_l_effet_de_l_experience
Agir_et_ancrer_la_methode_reussie
Feuille_de_releve_et_stratification
Diagramme_de_Pareto_et_choix_des_priorites
Diagramme_d_Ishikawa_et_questions_successives
Histogramme_et_limites_de_specification
Diagramme_de_dispersion_et_interpretation_d_une_correlation
Carte_de_controle_et_limites_d_acceptation_du_client
Du_programme_d_audit_a_la_formulation_du_constat
Satisfaction_du_client_et_decisions_de_revue_de_direction
Correction_et_action_corrective
Quand_clore_l_action_et_lancer_une_nouvelle_amelioration
Preparation_et_etapes_1_et_2_de_l_audit_initial
Decision_de_certification_surveillance_et_transition""".splitlines()


class Pairs(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.v=self.root/"Videos"
        self.p=self.root/"PDFs"
        self.v.mkdir()
        self.p.mkdir()

    def pair(self,n):
        code=f"EPG_MQ2015_V{n:02d}"
        video=self.v/(code+"_AR.mp4")
        pdf=self.p/(code+"_"+TITLES[n-1]+".pdf")
        video.write_bytes(code.encode())
        with pymupdf.open() as doc:
            page=doc.new_page()
            page.insert_text((45,55),f"Exemple de support pour la formation en management de la qualite. {code}")
            doc.save(pdf)
        return video,pdf

    def test_24_course_review_preparation_and_resume(self):
        for i in reversed(range(1,25)):self.pair(i)
        initial={p.name:p.read_bytes() for folder in (self.v,self.p) for p in folder.iterdir()}
        s=core.scan_course(self.root)
        self.assertEqual((len(s["files"]),len(s["pdfs"]),s["excluded_pdfs"]),(24,24,[]))
        for n,(vid,pdf) in enumerate(zip(s["files"],s["pdfs"]),1):
            code=f"EPG_MQ2015_V{n:02d}"
            self.assertEqual(vid["original"],"Videos/"+code+"_AR.mp4")
            self.assertEqual(pdf["original"],"PDFs/"+code+"_"+TITLES[n-1]+".pdf")
            self.assertEqual(core.pair_label(Path(vid["original"]),Path(pdf["original"])),code)
        s["plan"]={"title":"Qualité","code":"TEST","description":"Test","objectives":"Test","chapters":[
            {"title":t,"description":"Test","videos":[{"n":i,"title":t}]} for i,t in enumerate(TITLES,1)]}
        core.prepare(self.root,s)
        stored=core.load(self.root)
        self.assertEqual(len(core.pdf_sources(self.root,stored)),24)
        self.assertEqual(len(list(core.plan_rows(epg.import_plan(stored)))),48)
        context=pdf_context.extract(self.root,stored)
        self.assertEqual(len(context),24)
        for i,row in enumerate(context,1): self.assertIn(f'EPG_MQ2015_V{i:02d}',row['excerpt'])
        self.assertEqual(initial,{p.name:p.read_bytes() for folder in (self.v,self.p) for p in folder.iterdir()})

    def test_no_guessing_other_code_or_position(self):
        v,p=self.pair(1)
        for name in ("EPG_MQ2016_V01_Title.pdf","EPG_MQ2015_V10_Title.pdf","EPG_MQ2015_V01_V02_Title.pdf",
                     "EPG_MQ2015_V01_FR.pdf","V01.pdf","01.pdf","EPG_MQ2015_V010_X.pdf","EPG_MQ2015_V01A.pdf"):
            self.assertFalse(core.pdf_matches(v,Path(name)),name)
        self.assertTrue(core.pdf_matches(v,Path("epg_mq2015_v1_Édition_2015.PDF")))
        self.assertFalse(core.pdf_matches(Path("EPG_MQ2015_V01_Original.mp4"),p))
        p.rename(self.p/"EPG_MQ2014_V01_Intro.pdf")
        with self.assertRaisesRegex(ValueError,"introuvable"):core.scan_course(self.root)
        self.assertFalse((self.root/core.STATE).exists())

    def test_doubled_pdf_before_and_after(self):
        v,p=self.pair(1)
        s=core.scan_course(self.root)
        (self.p/"EPG_MQ2015_V01_Autre.pdf").write_bytes(p.read_bytes())
        with self.assertRaisesRegex(ValueError,"Plusieurs PDF"):core.scan_course(self.root)
        with self.assertRaisesRegex(ValueError,"ambiguë"):core.pdf_sources(self.root,s)

    def test_ambiguous_videos(self):
        self.pair(2)
        (self.v/"EPG_MQ2015_V02_EN.mp4").write_bytes(b"other")
        with self.assertRaisesRegex(ValueError,"plusieurs vidéos"):core.scan_course(self.root)

    def test_changed_document_or_swapped_records(self):
        v,p=self.pair(1)
        self.pair(2)
        s=core.scan_course(self.root)
        swapped=json.loads(json.dumps(s))
        swapped["pdfs"].reverse()
        for n,row in enumerate(swapped["pdfs"],1):row["n"]=n
        with self.assertRaisesRegex(ValueError,"invalide"):core.pdf_sources(self.root,swapped)
        p.write_bytes(p.read_bytes()[:-1]+b"X")
        with self.assertRaisesRegex(ValueError,"modifié"):core.pdf_sources(self.root,s)
