"""Locale completeness, message formatting, preference and staged-choice tests."""
from pathlib import Path
from string import Formatter
import ast
import tempfile
import unittest
from pars_motion import i18n, patches, ui_model
from pars_motion.__main__ import parser

class LanguageTests(unittest.TestCase):
    def test_every_message_has_five_translations_and_same_placeholders(self):
        for key,values in i18n.MESSAGES.items():
            self.assertEqual(len(values),len(i18n.LANGUAGES),key)
            fields=lambda value:{name for _,name,_,_ in Formatter().parse(value) if name is not None}
            expected=fields(values[0])
            for lang,value in zip(i18n.LANGUAGES,values):
                self.assertTrue(value.strip(),(key,lang));self.assertEqual(fields(value),expected,(key,lang))
                self.assertTrue(i18n.message(lang,key,**dict.fromkeys(expected,'X')))
    def test_ui_literal_message_keys_are_present(self):
        tree=ast.parse((Path(__file__).resolve().parents[1]/'pars_motion/gui.py').read_text())
        for node in ast.walk(tree):
            if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and node.func.attr in ('t','button','page') and node.args and isinstance(node.args[0],ast.Constant) and isinstance(node.args[0].value,str):
                self.assertIn(node.args[0].value,i18n.MESSAGES)
    def test_every_feature_has_a_title_and_description_in_each_language(self):
        self.assertEqual(set(i18n.FEATURE_TEXT),set(patches.FEATURES))
        for lang in i18n.LANGUAGES:
            for key in patches.FEATURES:self.assertTrue(all(i18n.feature(lang,key)))
    def test_locale_variants_and_fallback(self):
        for raw,wanted in [('tr_TR.UTF-8','tr'),('de-DE','de'),('fr_FR','fr'),('es_ES:en','es'),('C.UTF-8','en'),('ja_JP','en')]:
            self.assertEqual(i18n.detect_language(raw),wanted)
        self.assertEqual(i18n.resolve('tr','de_DE'),'tr');self.assertEqual(i18n.resolve('auto','de_DE'),'de')
    def test_language_persists_and_corrupt_settings_fall_back(self):
        with tempfile.TemporaryDirectory() as d:
            path=i18n.preference_path(d);self.assertEqual(i18n.load_mode(path),'auto')
            for mode in i18n.MODES:i18n.save_mode(path,mode);self.assertEqual(i18n.load_mode(path),mode)
            path.write_text('{invalid');self.assertEqual(i18n.load_mode(path),'auto')
    def test_cli_all_languages_and_transaction_palette(self):
        for lang in i18n.MODES:self.assertEqual(parser().parse_args(['gui','--lang',lang]).lang,lang)
        self.assertEqual(parser().parse_args(['apply','--features','folder','--live','--palette','teal']).palette,'teal')
        self.assertTrue(parser().parse_args(['palette','nord','--transaction']).transaction)
        self.assertIsNone(parser().parse_args(['gear-style']).value)
        for style in patches.GEAR_STYLES:self.assertEqual(parser().parse_args(['gear-style',style]).value,style)

class DraftTests(unittest.TestCase):
    def setUp(self):self.info={'available':dict.fromkeys(patches.FEATURES,True),'features':['folder','clock'],'prepared':list(patches.FEATURES),'live':True,'google':True,'google_available':True,'palette':'teal'}
    def test_saved_and_user_only_changes(self):
        self.assertFalse(ui_model.draft_state(self.info,{'folder','clock'},'teal',True)['dirty'])
        d=ui_model.draft_state(self.info,{'folder','wifi','clock'},'teal',True);self.assertTrue(d['dirty']);self.assertFalse(d['setup']);self.assertEqual(d['count'],1)
    def test_palette_only_is_not_a_setup(self):
        d=ui_model.draft_state(self.info,{'folder','clock'},'nord',True);self.assertTrue(d['palette_only']);self.assertFalse(d['setup'])
    def test_clock_font_is_effective_only_with_clock_enabled(self):
        d=ui_model.draft_state(self.info,{'folder'},'teal',True);self.assertTrue(d['font_changed']);self.assertEqual(d['count'],2)
    def test_new_component_requires_setup_and_layout_opt_in(self):
        self.info['prepared'].remove('control')
        d=ui_model.draft_state(self.info,{'folder','clock','control'},'teal',True);self.assertTrue(d['setup']);self.assertFalse(d['layout'])
        self.assertTrue(ui_model.draft_state(self.info,{'folder','clock'},'teal',True,arrange=True)['layout'])
    def test_clean_start_no_implicit_changes(self):
        info={'available':self.info['available'],'features':[],'palette':'auto','google_available':True}
        self.assertFalse(ui_model.draft_state(info,set(),'auto',True)['dirty'])
        self.assertTrue(ui_model.draft_state(info,{'folder'},'auto',True)['setup'])

if __name__=='__main__':unittest.main()
