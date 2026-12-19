"""Offline, browser-independent unit tests for V0.3 safety gates."""
import unittest
from unittest.mock import patch
import epg

class Node:
    def __init__(self, tag, resources=0, add_chapter=0, parent=None):
        self.tag=tag
        self.resources=resources
        self.add_chapter=add_chapter
        self.parent=parent
    def count(self):return 1
    def evaluate(self, expression):return self.tag
    def locator(self, selector):
        assert selector=="xpath=.."
        return self.parent
    def get_by_role(self, role, name, exact):
        return Count(self.resources if name=="Ajouter une ressource" else self.add_chapter)
class Count:
    def __init__(self,n):self.n=n
    def count(self):return self.n

class Tests(unittest.TestCase):
    def test_nested_header_single_chapter(self):
        body=Node("body",1,1)
        module=Node("main",1,1,body)
        card=Node("section",1,0,module)
        header=Node("header",1,0,card)
        title=Node("h3",0,0,header)
        with patch("epg.text_exact",return_value=title):
            self.assertIs(epg.chapter_card(object(),"Chapitre"),card)
    def test_multiple_chapters(self):
        body=Node("body",2,1)
        wrapper=Node("div",2,0,body)
        card=Node("section",1,0,wrapper)
        header=Node("header",1,0,card)
        title=Node("h3",0,0,header)
        with patch("epg.text_exact",return_value=title):
            self.assertIs(epg.chapter_card(object(),"Chapitre"),card)
    def test_body_is_not_a_card(self):
        body=Node("body",1,0)
        title=Node("h3",0,0,body)
        with patch("epg.text_exact",return_value=title):
            with self.assertRaises(RuntimeError):epg.chapter_card(object(),"Chapitre")
    def test_live_empty_marker_punctuation(self):
        for label in ["Aucune ressource.","Aucune ressource"," Aucune ressource. "]:
            with self.subTest(label=label):
                self.assertIsNotNone(epg.EMPTY_RESOURCE_LABEL.fullmatch(label))
        for label in ["Aucune ressource supprimée","1 ressource","Aucune ressource. Ajouter du contenu"]:
            self.assertIsNone(epg.EMPTY_RESOURCE_LABEL.fullmatch(label))
    def test_empty_inventory_with_live_label(self):
        class Card:
            def get_by_text(self,pattern):
                return Count(int(bool(pattern.fullmatch("Aucune ressource."))))
        c={"title":"Fondamentaux","videos":[{"n":1,"title":"Séance 1"}]}
        with patch("epg.title_occurrences",return_value=Count(0)), \
             patch("epg.text_exact",return_value=Count(0)), \
             patch("epg.link",return_value=Count(1)):
            self.assertEqual(epg.chapter_inventory(object(),Card(),c),[])
    def test_empty(self):
        epg.check_inventory("Chapter",["a","b"],[],0,1,1)
    def test_partial_and_complete(self):
        epg.check_inventory("Chapter",["a","b"],["a"],1,0,2)
        epg.check_inventory("Chapter",["a","b"],["a","b"],2,0,3)
    def test_unconfirmed_empty(self):
        with self.assertRaises(RuntimeError):epg.check_inventory("Chapter",["a"],[],0,0,1)
    def test_unexpected_externals(self):
        with self.assertRaises(RuntimeError):epg.check_inventory("Chapter",["a"],[],1,0,2)
        with self.assertRaises(RuntimeError):epg.check_inventory("Chapter",["a","b"],["a"],2,0,3)
    def test_unexpected_edit_control(self):
        with self.assertRaises(RuntimeError):epg.check_inventory("Chapter",["a","b"],["a"],1,0,3)
    def test_inconsistent_empty_marker(self):
        with self.assertRaises(RuntimeError):epg.check_inventory("Chapter",["a"],["a"],1,1,2)

if __name__=="__main__":unittest.main()
