"""Tests of the parts without the window. Run: test.cmd  (or: python -m unittest discover -s tests)

The translation tests need liblouis (data\\liblouis, NVDA, or the system liblouis on Linux);
without it they are skipped."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("BRFEDITOR_HOME", tempfile.mkdtemp(prefix="brfeditor-test-"))

from brfeditor import batch, brf, brl, documents, emboss, indic, lou, sixkey  # noqa: E402
from brfeditor.config import PAGE_DEFAULTS, Settings  # noqa: E402
from brfeditor.translator import LANGUAGES, Translator  # noqa: E402

HAVE_LOUIS = lou.available()
needs_louis = unittest.skipUnless(HAVE_LOUIS, "liblouis not found")
BLANK = brl.BLANK


class BrailleAsciiTests(unittest.TestCase):
    def test_letters_and_signs(self):
        self.assertEqual(brl.ascii_to_unicode("ABC"), "⠁⠃⠉")
        self.assertEqual(brl.ascii_to_unicode("abc"), "⠁⠃⠉")
        self.assertEqual(brl.ascii_to_unicode("#"), "⠼")
        self.assertEqual(brl.unicode_to_ascii("⠼⠁⠃", "upper"), "#AB")
        self.assertEqual(brl.unicode_to_ascii("⠼⠁⠃"), "#ab")

    def test_all_64_cells_round_trip(self):
        for m in range(64):
            ch = brl.mask_to_ascii(m, "upper")
            self.assertEqual(brl.ascii_to_mask(ch), m)
            self.assertEqual(brl.ascii_to_mask(brl.mask_to_ascii(m, "lower")), m)

    def test_dots(self):
        self.assertEqual(brl.dots_to_mask("1245"), 0b11011)
        self.assertEqual(brl.mask_to_dots(0b11011), "1245")
        self.assertEqual(brl.describe_cell("⠛"), "dots 1 2 4 5")
        self.assertEqual(brl.describe_cell("g"), "dots 1 2 4 5")
        self.assertEqual(brl.describe_cell(" "), "blank")

    def test_eight_dot_cells_lose_dots_7_8_in_brf(self):
        self.assertEqual(brl.unicode_to_ascii("⣁", "upper"), "A")

    def test_page_number(self):
        self.assertEqual(brl.number_to_ascii(12), "#ab")
        self.assertEqual(brl.number_to_ascii(30, "upper"), "#CJ")


class IndicFixTests(unittest.TestCase):
    def test_vowel_sign_at_start_of_word_is_the_vowel(self):
        # liblouis reads ऋ at the start of a word as the sign ृ
        self.assertEqual(indic.fix("\u0943\u0937\u093f", [0, 2, 3], "\u2810\u2817\u282f\u280a"),
                         "\u090b\u0937\u093f")

    def test_tamil_colon_and_bracket(self):
        self.assertEqual(indic.tamil_fix("\u0b86\u0bae\u0bcd\u0b9e (\u0b86\u0bae\u0bcd("),
                         "\u0b86\u0bae\u0bcd: (\u0b86\u0bae\u0bcd)")

    def test_vowel_after_consonant_is_matra(self):
        # हइ from cells ह, इ  -> हि
        self.assertEqual(indic.fix("हइ", [0, 1], "⠓⠊"), "हि")

    def test_explicit_a_keeps_independent_vowel(self):
        # ग ए from ⠛⠁⠑ (the a cell gave no character)
        self.assertEqual(indic.fix("गए", [0, 2], "⠛⠁⠑"), "गए")

    def test_inherent_a_removed(self):
        self.assertEqual(indic.fix("कअ", [0, 1], "⠅⠁"), "क")

    def test_kannada_vocalic_r(self):
        self.assertEqual(indic.fix("ಕಋ", [0, 1], "⠅⠐⠗"), "ಕೃ")

    def test_digits(self):
        self.assertEqual(indic.western_digits("೨೦೨೬ २०"), "2026 20")
        self.assertEqual(indic.native_digits("12", "Kannada"), "೧೨")

    def test_danda(self):
        self.assertEqual(indic.dandas("राम. Mr. X.."), "राम। Mr. X..")
        self.assertEqual(indic.dandas("नमः.."), "नमः॥")

    def test_latin_untouched(self):
        self.assertEqual(indic.fix("ae", [0, 1], "⠁⠑"), "ae")


@needs_louis
class TranslationTests(unittest.TestCase):
    ROUND_TRIP = [
        ("kn", "ಕನ್ನಡ ಭಾಷೆ ಸುಂದರವಾಗಿದೆ. ಶ್ರೀ ಕೃಷ್ಣ 2026"),
        ("kn", "ದುಃಖ ಅಂತಃಕರಣ"),
        ("hi", "हिन्दी गए गे अब कमल नई नी आइए"),
        ("sa", "रामः वनं गच्छति।"),
        ("te", "తెలుగు భాష"),
        ("ta", "தமிழ் மொழி"),
        ("ml", "മലയാളം"),
        ("mr", "मराठी भाषा"),
        ("gu", "ગુજરાતી ભાષા"),
        ("bn", "বাংলা ভাষা"),
        ("kn", "ಬೆಂಗಳೂರು ಕರ್ನಾಟಕದ ರಾಜಧಾನಿ."),
        ("kn", "ದುಃಖ, ಸುಖ, ಮುಖ; ಲಾಖ!"),
        ("kn", "ಹಳೆ ಮೈಸೂರು: 2026 ರಲ್ಲಿ ಕೃಷ್ಣ ಬಂದನು?"),
        ("kn", "\"ಕನ್ನಡ\" (ಭಾಷೆ) - ಒಳ್ಳೆಯದು ಸಂಖ್ಯೆ 10.5"),
        ("kn", "ಋಷಿ ಉಡುಪಿ ಎಂದು ಏಳು ಓದು ಊರು ಐದು ಔಷಧ"),
        ("hi", "ऋषि आए, गए; दुःख, सुख"),
        ("hi", "\"हिन्दी\" (भाषा) - अच्छी संख्या 10.5"),
        ("mr", "मराठी ही महाराष्ट्राची भाषा आहे."),
        ("te", "తెలుగు ముఖ, ఆళూ. ఋషి వచ్చాడు!"),
        ("ta", "திருக்குறள் உலகப் பொதுமறை என்று போற்றப்படுகிறது."),
        ("ta", "தமிழ் நாடு, சென்னை? 123 (ஆம்) \"சரி\""),
        ("ta", "ஃ எஃகு ஔவை ஐந்து; ஆம்: இல்லை"),
        ("ml", "ഋഷി വന്നു, പോയി; ശ്രീ ജ്ഞാനം (ഭാഷ) 2026?"),
        ("bn", "ঋষি এলেন, গেলেন; শ্রী জ্ঞান (ভাষা) 2026?"),
        ("gu", "ઋષિ આવ્યા, ગયા; શ્રી જ્ઞાન (ભાષા) 2026?"),
        ("or", "ଋଷି ଆସିଲେ, ଗଲେ; ଶ୍ରୀ (ଭାଷା) 2026?"),
        # the number sign is also ಣ: inside a word it is the letter
        ("kn", "ಗುಣಿ ಕಾಣದ ಹಣಚ ಹಣಬ ಕಣಗಿಲೆ ಬಾಣಹ ಮಣಿಗಳು ಗಣೇಶ"),
        ("kn", "ಅಣ್ಣ ಕಣ್ಣು ಹಣ್ಣಿನ ಪುಣ್ಯ ಕಣ್ವ 2026ರಲ್ಲಿ 10-20 (5)"),
        ("hi", "गणित अण्णा पुण्य कणिका (5) 10-20"),
        ("ta", "கண்ணன் மணி பணம்"),
        ("te", "గుణం కణ్వ మణి"),
        ("en-ueb2", "The children were knowledgeable."),
        ("en-ueb1", "Braille, 2026."),
    ]

    def test_round_trips(self):
        for key, text in self.ROUND_TRIP:
            with self.subTest(key=key, text=text):
                tr = Translator(key)
                cells = tr.to_cells(text)
                self.assertTrue(cells and all(brl.is_unicode_braille(c) for c in cells), cells)
                self.assertEqual(tr.to_text(cells), text)

    def test_back_translation_from_braille_ascii(self):
        tr = Translator("en-ueb1")
        self.assertEqual(tr.to_text(",brl"), "Brl")

    def test_every_language_has_a_table(self):
        for lang in LANGUAGES:
            with self.subTest(lang=lang.key):
                tr = Translator(lang.key)
                self.assertTrue(lou.check_table(tr.table), tr.table)

    def test_tables_list(self):
        names = dict(lou.list_tables())
        self.assertIn("kn.tbl", names)

    def test_native_digits(self):
        tr = Translator("kn", digits="native")
        self.assertEqual(tr.to_text(tr.to_cells("12")), "೧೨")

    def test_letter_of_each_cell(self):
        tr = Translator("kn")
        self.assertEqual([tr.letter_at(tr.to_cells("ಕಾಣದ"), i) for i in range(4)], ["ಕ", "ಆ", "ಣ", "ದ"])
        self.assertEqual(tr.letter_at(tr.to_cells("ಕನ್ನಡ"), 1), "halant")
        self.assertEqual([tr.letter_at(tr.to_cells("12"), i) for i in range(3)][0], "number sign")
        self.assertEqual(tr.letter_at("⠅", 5), "")

    def test_no_character_codes_in_braille(self):
        # a character the table has no rule for used to be written as its code ('\x20b9')
        for lang in LANGUAGES:
            with self.subTest(lang=lang.key):
                tr = Translator(lang.key)
                ascii_ = brl.unicode_to_ascii(tr.to_cells("a \u20b9 50 \U0001F600 b"))
                self.assertNotIn("\\x", ascii_)
                self.assertNotIn("\\y", ascii_)
        tr = Translator("kn")
        tr.to_cells("ಬೆಲೆ \U0001F600")
        self.assertIn("\U0001F600", tr.left_out_message())

    def test_letters_the_liblouis_tables_lack(self):
        for key, text, cells in (("ta", "தமிழ்", "⠞⠍⠊⠷⠈"), ("ta", "எள் ஒன்று", None), ("te", "మహా", "⠍⠓⠜"),
                                 ("kn", "ಕೢಪ್ತ", None), ("gu", "ઑફિસ", None)):
            with self.subTest(key=key, text=text):
                tr = Translator(key)
                self.assertEqual(tr.to_text(tr.to_cells(text)), text)
                self.assertTrue(all(ord(c) <= 0x283F for c in tr.to_cells(text)), "six dots only")
                self.assertEqual(tr.left_out, set())
                if cells:
                    self.assertEqual(tr.to_cells(text), cells)

    def test_numbers(self):
        for key in ("kn", "hi", "ta", "bn", "or", "en-in", "en-us1", "en-ueb1", "en-ueb2"):
            tr = Translator(key)
            for text in ("10.5", "1,000", "10-20", "3:30", "28/12/2026", "(10.5)"):
                with self.subTest(key=key, text=text):
                    self.assertEqual(tr.to_text(tr.to_cells(text)), text)
        for key, own in (("bn", "২০২৬"), ("te", "౨౦౨౬"), ("kn", "೨೦೨೬"), ("hi", "२०२६")):
            self.assertEqual(Translator(key).to_cells(own), "⠼⠃⠚⠃⠋", key)
        for key, text in (("kn", "ಕೆ.ವಿ. ರಾಮ"), ("kn", "ರೂ.500"), ("kn", "₹500"), ("kn", "ಸೋಽಪಿ"), ("en-in", "No.5")):
            self.assertEqual(Translator(key).to_text(Translator(key).to_cells(text)), text)

    def test_joiners_have_no_braille(self):
        tr = Translator("kn")
        self.assertEqual(tr.to_cells("ರಾಜ್\u200cಕುಮಾರ್"), tr.to_cells("ರಾಜ್ಕುಮಾರ್"))
        self.assertEqual(tr.left_out_message(), "")

    def test_letters_with_nukta_typed_in_two_parts(self):
        tr = Translator("bn")
        two = "\u09a1\u09bc"          # ড + nukta
        self.assertEqual(tr.to_cells(two), tr.to_cells("\u09dc"))

    def test_long_text(self):
        tr = Translator("kn")
        text = "ಕನ್ನಡ ಭಾಷೆ ಸುಂದರವಾಗಿದೆ. " * 300
        self.assertEqual(tr.to_text(tr.to_cells(text)), text.strip())


@needs_louis
class SignTests(unittest.TestCase):
    """The dots of brackets, quotes and percent that the user gave, the same in every language."""
    DOTS = [("(", "2356"), (")", "2356"), ("{", "56 2356"), ("}", "2356 23"), ("[", "6 2356"), ("]", "2356 3"),
            ("\u2018", "236"), ("\u2019", "356"), ("\u201c", "6 236"), ("\u201d", "356 3"), ("%", "56 23")]
    WORDS = {"kn": ("ಕನ್ನಡ", "ರಾಮಃ", "ಕಾವ್ಯಂ"), "sa": ("वनम्", "रामः", "फलं"), "hi": ("हिन्दी", "दुःख", "में"),
             "mr": ("मराठी", "दुःख", "में"), "ne": ("नेपाल", "दुःख", "में"), "te": ("తెలుగు", "రామః", "హంస"),
             "ta": ("தமிழ்", "எள்", "ஒன்று"), "ml": ("മലയാളം", "ദുഃഖം", "കല"), "bn": ("বাংলা", "দুঃখ", "কলা"),
             "gu": ("ગુજરાતી", "દુઃખ", "કલા"), "pa": ("ਪੰਜਾਬੀ", "ਕਮਲ", "ਘਰ"), "or": ("ଭାଷା", "ଦୁଃଖ", "ଘର")}
    ENGLISH = ("child", "the", "was", "bigger", "his", "were", "Hello", "NASA")

    @staticmethod
    def cells(dots):
        return "".join(chr(0x2800 + brl.dots_to_mask(d)) for d in dots.split())

    def test_dots_in_every_language(self):
        for lang in LANGUAGES:
            tr = Translator(lang.key)
            w = self.WORDS.get(lang.key, self.ENGLISH)[0]
            plain = tr.to_cells(w)
            for sign, dots in self.DOTS:
                with self.subTest(lang=lang.key, sign=sign):
                    text = "50%" if sign == "%" else w + sign if sign in ")}]\u2019\u201d" else sign + w
                    got = tr.to_cells(text)
                    want = self.cells(dots)
                    if sign == "%":
                        self.assertEqual(got, "⠼⠑⠚" + want)
                    elif sign in ")}]\u2019\u201d":
                        self.assertTrue(got.endswith(want), got)
                    else:
                        self.assertTrue(got.startswith(want), got)
                    self.assertEqual(tr.to_cells(sign), want)           # alone
                    if lang.key != "en-us2" and lang.key != "en-ueb2":
                        self.assertEqual(got.replace(want, ""), "⠼⠑⠚" if sign == "%" else plain)

    def test_straight_quotes_by_their_place(self):
        tr = Translator("kn")
        for straight, curly in (("\"ಅ\" ಎಂದ", "“ಅ” ಎಂದ"), ("'ಅ' ಎಂದ", "‘ಅ’ ಎಂದ"), ("(\"ಅ\")", "(“ಅ”)"),
                                ("\"ಅ 'ಬ' ಕ\"", "“ಅ ‘ಬ’ ಕ”"), ("\"'ಅ'\"", "“‘ಅ’”"), ("\"ಅ.\" \"ಬ?\"", "“ಅ.” “ಬ?”"),
                                ("ಅ-\"ಬ\"", "ಅ-“ಬ”")):
            self.assertEqual(tr.to_cells(straight), tr.to_cells(curly), straight)
        en = Translator("en-in")
        self.assertEqual(en.to_cells("don't"), "⠙⠕⠝⠄⠞")
        self.assertEqual(en.to_cells("don’t"), "⠙⠕⠝⠄⠞")
        for text in ("don't", "'tis", "boys' books", "it's 'good'", "5' long"):
            for key in ("en-in", "en-ueb1", "en-ueb2", "en-us1", "en-us2"):
                self.assertEqual(Translator(key).to_text(Translator(key).to_cells(text)), text, key)

    def test_read_back_everywhere(self):
        pairs = ["()", "[]", "{}", "''", '""']
        shapes = ["{o}{w}{c}", "{o}{w} {v}{c}", "{v} {o}{w}{c} {v}", "{v} {o}{w}{c}, {v}", "{v} {o}{w}{c}. {v}",
                  "{v} {o}{w}?{c}", "{v} {o}{w}{c}?", "{v} {o}{w}{c}; {v}", "{v} {o}{w}{c}: {v}", "{v} {o}{w}{c}!",
                  "{v} {o}5{c} {w}", "{o}10.5{c}", "{o}{w} 25{c}", "{v}-{o}{w}{c}", "{o}{w}-{v}{c}",
                  "{w} {o}{w}, {v}{c} {w} {o}{v}{c}", "{o}{w}"]
        more = ["50% {w}", "{w} (50%)", "{w} 50 %", "({w} [{v}] {w})", "[({w})]", "({w} ({v}) {w})", '"({w})"', '("{w}")',
                "{{[({w})]}}", "\"{w} '{v}'\"", "'{w} \"{v}\" {w}'", "{w} (5), (6) {v}", "{w} [5]", "{w} {{5}}"]
        for lang in LANGUAGES:
            tr = Translator(lang.key)
            words = self.WORDS.get(lang.key, self.ENGLISH)
            for w in words:
                v = words[0]
                texts = [s.format(o=o, c=c, w=w, v=v) for o, c in pairs for s in shapes] + [
                    s.format(w=w, v=v) for s in more]
                for text in texts:
                    got = tr.to_text(tr.to_cells(text)).replace("।", ".")
                    if got != text:
                        self.fail(f"{lang.key}: {text!r} came back as {got!r}")

    def test_signs_next_to_letters_with_the_same_cells(self):
        for key, text in (("kn", "ಕಾವ್ಯಂ (ಅ)"), ("kn", "ಕಾವ್ಯಂ; ರಾಮಃ (ಅ); ಬ"), ("kn", "ಕಾವ್ಯಂ(ಅ)"), ("kn", "ರಾಮಃ(ಅ)"),
                          ("kn", "ಕಾಲ[ಅ]"), ("kn", "ಅಂ; ಆಂ"), ("sa", "रामः? वनं;"), ("en-ueb2", "bigger egg friend(s) (s)he were"),
                          ("en-ueb1", "a = b (c) + 1")):
            tr = Translator(key)
            self.assertEqual(tr.to_text(tr.to_cells(text)), text)

    def test_standard_ueb_files_still_read(self):
        tr = Translator("en-ueb2")
        self.assertEqual(tr.to_text("⠐⠣⠮⠐⠜⠀⠨⠣⠁⠨⠜⠀⠼⠑⠚⠨⠴"), "(the) [a] 50%")

    def test_name_of_the_sign_at_the_cursor(self):
        tr = Translator("kn")
        cells = tr.to_cells("[ಕ],")
        self.assertEqual([tr.letter_at(cells, i) for i in range(len(cells))],
                         ["left square bracket"] * 2 + ["ಕ"] + ["right square bracket"] * 2 + ["comma"])

    def test_private_characters_never_show(self):
        for lang in LANGUAGES:
            tr = Translator(lang.key)
            text = "(a) [b] {c} ‘d’ “e” 5% । ॥ f. g? (h), 'i'"
            cells = tr.to_cells(text)
            self.assertTrue(all(0x2800 <= ord(c) <= 0x283F for c in cells), (lang.key, cells))
            self.assertFalse(any(0xF500 <= ord(c) <= 0xF5FF or 0x2840 <= ord(c) <= 0x28FF for c in tr.to_text(cells)), lang.key)


@needs_louis
class DandaTests(unittest.TestCase):
    def test_space_before_the_danda(self):
        text = "रामः वनं गच्छति । सः ॥ 1 ॥"
        keep, skip = Translator("sa"), Translator("sa", skip_danda_space=True)
        self.assertEqual(keep.to_text(keep.to_cells(text)), text)
        self.assertEqual(skip.to_cells(text), keep.to_cells("रामः वनं गच्छति। सः॥ 1॥"))
        self.assertEqual(skip.to_text(skip.to_cells(text)), "रामः वनं गच्छति। सः॥ 1॥")
        self.assertEqual(skip.to_cells("सः ."), keep.to_cells("सः।"))
        self.assertEqual(skip.to_cells("इति ... च"), keep.to_cells("इति ... च"))
        for key in ("kn", "te", "hi", "bn", "or", "mr", "en-in"):
            tr = Translator(key, skip_danda_space=True)
            w = SignTests.WORDS.get(key, ("Rama",))[0]
            self.assertEqual(tr.to_cells(w + " ।"), tr.to_cells(w) + "⠲", key)
            self.assertEqual(Translator(key).to_cells(w + " ।"), tr.to_cells(w) + "⠀⠲", key)

    def test_sanskrit_in_kannada_script(self):
        tr = Translator("kn")
        text = "ರಾಮಃ ವನಂ ಗಚ್ಛತಿ । ಸಃ ॥"
        self.assertEqual(tr.to_text(tr.to_cells(text)), text)

    def test_which_stops_are_dandas(self):
        for text, want in (("राम... X", "राम... X"), ("1. राम.", "1. राम।"), ("(राम).", "(राम)।"), ("Mr. X.", "Mr. X."),
                           ("10.5", "10.5"), ("राम .", "राम ।"), ("5..", "5॥")):
            self.assertEqual(indic.dandas(text), want)


class LouisPathTests(unittest.TestCase):
    @needs_louis
    def test_program_folder_with_other_letters_or_a_comma(self):
        import shutil
        import subprocess
        folder = Path(tempfile.mkdtemp()) / "ಕೃಷ್ಣ, test"
        shutil.copytree(ROOT / "brfeditor", folder / "brfeditor", ignore=shutil.ignore_patterns("__pycache__"))
        louis = folder / "data" / "liblouis"
        louis.mkdir(parents=True)
        shutil.copy2(lou.library_path(), louis / ("liblouis.dll" if sys.platform == "win32" else "liblouis.so"))
        shutil.copytree(lou.tables_dir(), louis / "tables")
        code = ("import sys; sys.path.insert(0, '.')\n"
                "from brfeditor import lou\nfrom brfeditor.translator import Translator\n"
                "for k, t in (('kn', '\\u0c95 (\\u0c96)'), ('ta', '\\u0ba4\\u0bae\\u0bbf\\u0bb4\\u0bcd'), ('en-ueb2', '(child)')):\n"
                "    tr = Translator(k)\n    assert tr.to_text(tr.to_cells(t)) == t\n"
                "print(ascii(str(lou.library_path())))")
        env = dict(os.environ, PYTHONPATH="", BRFEDITOR_LIBLOUIS="", BRFEDITOR_HOME=str(folder / "home"))
        r = subprocess.run([sys.executable, "-c", code], cwd=folder, env=env, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(ascii("ಕೃಷ್ಣ")[1:-1], r.stdout)       # its own copy, not another one on this computer


class LayoutTests(unittest.TestCase):
    @staticmethod
    def fake(text):
        """Text -> braille without liblouis: letters to their braille ASCII cells."""
        return brl.ascii_to_unicode(text.upper()).replace(" ", BLANK)

    def doc(self, blocks, **page):
        return brf.layout(blocks, self.fake, page)

    def test_lines_fit_and_pages_are_full_size(self):
        blocks = [documents.Block("para", "word " * 400)]
        d = self.doc(blocks, page_numbers="bottom")
        self.assertGreater(len(d.pages), 1)
        for p in d.pages:
            self.assertEqual(len(p), 25)
            for line in p:
                self.assertLessEqual(len(line), 40)

    def test_page_numbers_bottom_right(self):
        d = self.doc([documents.Block("para", "word " * 400)], page_numbers="bottom")
        for i, p in enumerate(d.pages, 1):
            self.assertTrue(p[-1].endswith(brl.ascii_to_unicode(brl.number_to_ascii(i))), p[-1])
            self.assertEqual(len(p[-1]), 40)

    def test_number_line_keeps_three_blank_cells(self):
        d = self.doc([documents.Block("para", "abcdefghij " * 200)], page_numbers="bottom")
        last = d.pages[0][-1]
        num = brl.ascii_to_unicode(brl.number_to_ascii(1))
        body = last[: -len(num)]
        self.assertTrue(body.endswith(BLANK * 3) or not body.strip(BLANK))

    def test_top_numbers_and_no_numbers(self):
        d = self.doc([documents.Block("para", "word " * 400)])          # top right is the default
        self.assertTrue(d.pages[0][0].endswith(brl.ascii_to_unicode("#a")))
        self.assertEqual(len(d.pages[0][0]), 40)
        self.assertTrue(d.pages[1][0].endswith(brl.ascii_to_unicode("#b")))
        d = self.doc([documents.Block("para", "word " * 400)], page_numbers="none")
        self.assertNotIn("⠼", "".join(d.pages[0]))

    def test_other_sizes(self):
        d = self.doc([documents.Block("para", "word " * 300)], cells_per_line=32, lines_per_page=20,
                     page_numbers="bottom")
        for p in d.pages:
            self.assertEqual(len(p), 20)
            self.assertTrue(all(len(l) <= 32 for l in p))

    def test_paragraph_indent_and_heading(self):
        d = self.doc([documents.Block("heading", "title", 1), documents.Block("para", "one two")])
        p = d.pages[0]
        self.assertTrue(p[0].startswith(BLANK * 10))       # centred
        self.assertEqual(p[1].strip(BLANK), "")              # blank line after the heading
        self.assertTrue(p[2].startswith(BLANK * 2 + self.fake("one")))

    def test_long_word_is_split(self):
        lines = brf.wrap_cells("⠁" * 95, 40)
        self.assertEqual([len(l) for l in lines], [40, 40, 15])

    def test_enter_is_a_new_line_at_the_margin(self):
        blocks = documents.text_to_blocks("one two\nthree\n\nfour\nfive", "enter", False)
        self.assertEqual([(b.kind, b.text) for b in blocks],
                         [("para", "one two"), ("line", "three"), ("para", "four"), ("line", "five")])
        d = self.doc(blocks, page_numbers="none")
        self.assertEqual([len(l) - len(l.lstrip(BLANK)) for l in d.pages[0]], [2, 0, 2, 0])
        self.assertEqual(self.doc(blocks, page_numbers="none", blank_line_between_paragraphs=True).pages[0][2], "")
        d = self.doc(blocks)                                 # the page number shows how long a line can be
        self.assertEqual([(b.kind, b.text) for b in brf.paragraphs(d)],
                         [("para", self.fake("one two")), ("line", self.fake("three")),
                          ("para", self.fake("four")), ("line", self.fake("five"))])
        self.assertEqual(brf.reflow(d, PAGE_DEFAULTS).pages, d.pages)

    def test_page_break_block(self):
        d = self.doc([documents.Block("para", "a"), documents.Block("page"), documents.Block("para", "b")])
        self.assertEqual(len(d.pages), 2)

    def test_brf_file_format(self):
        d = self.doc([documents.Block("para", "word " * 300)], page_numbers="bottom")
        text = brf.to_brf_text(d)
        self.assertIn("\r\n", text)
        self.assertTrue(text.endswith("\f"))
        self.assertEqual(text.count("\f"), len(d.pages))
        self.assertTrue(all(32 <= ord(c) < 127 or c in "\r\n\f" for c in text))
        for page in text.split("\f")[:-1]:
            lines = page.split("\r\n")
            self.assertEqual(len(lines), 26)               # 25 lines and the empty text after the last CR LF
            self.assertTrue(all(len(l) <= 40 for l in lines))
        self.assertEqual(text, text.lower())
        self.assertEqual(brf.to_brf_text(d, "upper"), text.upper())

    def test_parse_round_trip(self):
        d = self.doc([documents.Block("para", "word " * 300)])
        again = brf.parse_brf(brf.to_brf_text(d))
        self.assertEqual(again.pages, [[l.rstrip(BLANK) for l in p] for p in d.pages])

    def test_parse_variants(self):
        d = brf.parse_brf("ab\ncd\fef\n")
        self.assertEqual(len(d.pages), 2)
        d = brf.parse_brf("ab\r\ncd\r\n\f\r\nef\r\n\f")
        self.assertEqual(len(d.pages), 2)
        self.assertEqual(d.pages[1], ["⠑⠋"])

    def test_pef(self):
        d = self.doc([documents.Block("para", "word " * 100)])
        root = ET.fromstring(brf.to_pef(d, "T").encode("utf-8"))
        ns = "{http://www.daisy.org/ns/2008/pef}"
        self.assertEqual(len(root.findall(f".//{ns}page")), len(d.pages))

    def test_reflow_to_other_width(self):
        d = self.doc([documents.Block("para", "word " * 200), documents.Block("para", "next " * 50)])
        r = brf.reflow(d, dict(PAGE_DEFAULTS, cells_per_line=30))
        self.assertTrue(all(len(l) <= 30 for p in r.pages for l in p))
        paras = brf.paragraphs(r)
        self.assertEqual(len(paras), 2)
        self.assertNotIn("⠼", paras[0].text)                 # page numbers removed

    def test_write_files(self):
        d = self.doc([documents.Block("para", "word " * 100)])
        with tempfile.TemporaryDirectory() as tmp:
            for fmt, ext in (("brf", ".brf"), ("brl", ".brl"), ("unicode", ".txt"), ("pef", ".pef")):
                p = Path(tmp) / ("x" + ext)
                brf.write(d, p, fmt)
                self.assertTrue(p.stat().st_size > 100)
            self.assertEqual(brf.read_brf(Path(tmp) / "x.brf").pages[0][0], d.pages[0][0].rstrip(BLANK))
            self.assertEqual(brf.read_brf(Path(tmp) / "x.txt").pages[0][0], d.pages[0][0].rstrip(BLANK))


class BrfFileTests(unittest.TestCase):
    """Typed braille, layout checks, PEF reading and what goes to an embosser."""

    def test_typed_line_becomes_cells(self):
        self.assertEqual(brf.to_cells("ab c"), "⠁⠃⠀⠉")
        self.assertEqual(brf.to_cells("⠁\t⠃"), "⠁⠀⠃")                   # a tab is a blank cell
        self.assertEqual(brf.to_cells("a\x1ab"), "⠁⠃")                   # control characters are dropped
        self.assertEqual(brf.to_cells("⣿"), "⠿")                          # dots 7 and 8 dropped
        # text of another script: translated when a translator is given, otherwise blank cells
        self.assertEqual(brf.to_cells("a ಕಮಲ b"), "⠁⠀⠀⠀⠀⠀⠃")
        self.assertEqual(brf.to_cells("a ಕಮಲ ಹೂ b", lambda t: "⠿" * len(t.split())), "⠁⠀⠿⠿⠀⠃")
        self.assertTrue(brf.has_text_to_translate("ಕ"))
        self.assertFalse(brf.has_text_to_translate(",hello ⠁"))

    @needs_louis
    def test_marks_typed_with_text_of_the_language(self):
        tr = Translator("kn")
        for text in ("(ಕನ್ನಡ), ಭಾಷೆ!", "ಕನ್ನಡ 50% (2026) - ಭಾಷೆ", "\"ಕನ್ನಡ\" ಎಂದ."):
            self.assertEqual(brf.to_cells(text, tr.to_cells), tr.to_cells(text), text)
        self.assertEqual(brf.to_cells("  ಕನ್ನಡ,", tr.to_cells), "⠀⠀" + tr.to_cells("ಕನ್ನಡ,"))
        # words of Braille ASCII on the same line stay as they are
        self.assertEqual(brf.to_cells("k@nn$ (ಭಾಷೆ) #ab", tr.to_cells),
                         brl.ascii_to_unicode("k@nn$") + "⠀" + tr.to_cells("(ಭಾಷೆ)") + "⠀⠼⠁⠃")

    def test_brf_never_holds_other_characters(self):
        d = brf.BrfDocument([["⠁ಕ⠃", "x\ty"]])
        text = brf.to_brf_text(d)
        self.assertTrue(all(32 <= ord(c) < 127 or c in "\r\n\f" for c in text))
        self.assertNotIn("?", text)

    def test_check_layout(self):
        ok = brf.BrfDocument([["⠁" * 40] * 25])
        self.assertEqual(brf.check_layout(ok), [])
        bad = brf.BrfDocument([["⠁" * 41] + ["⠁"] * 25, ["⠁"]])
        problems = brf.check_layout(bad)
        self.assertEqual(len(problems), 2)
        self.assertIn("41 cells", problems[0])
        self.assertIn("26 lines", problems[1])
        self.assertEqual(brf.check_layout(bad, dict(PAGE_DEFAULTS, cells_per_line=42, lines_per_page=26)), [])

    def test_pef_round_trip(self):
        d = brf.BrfDocument([["⠁⠃⠉", "", "⠙⠑"], ["⠋⠛"]])
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "x.pef"
            brf.write(d, p, "pef")
            self.assertEqual(brf.read_brf(p).pages, d.pages)
            bad = Path(tmp) / "bad.pef"
            bad.write_text("<pef>", encoding="utf-8")
            with self.assertRaises(ValueError):
                brf.read_brf(bad)

    def test_braille_text_is_recognised(self):
        self.assertTrue(brf.looks_like_braille("⠠⠓⠑⠇⠇⠕ ⠺⠕⠗⠇⠙\n"))
        self.assertFalse(brf.looks_like_braille("Hello world ⠁"))
        self.assertFalse(brf.looks_like_braille(""))

    def test_utf16_brf(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "u.brf"
            p.write_bytes("ab\r\ncd\f".encode("utf-16"))
            self.assertEqual(brf.read_brf(p).pages, [["⠁⠃", "⠉⠙"]])

    def test_emboss_pages_and_bytes(self):
        d = brf.BrfDocument([["⠁"], ["⠃"], ["⠉"]])
        part = emboss.page_range(d, 2, 9)
        self.assertEqual(part.pages, [["⠃"], ["⠉"]])
        data = emboss.braille_bytes(part, {"letter_case": "lower"}, copies=2)
        self.assertEqual(data, b"b\r\n\fc\r\n\f" * 2)


@needs_louis
class KannadaBrfTests(unittest.TestCase):
    def test_document_to_brf_and_back(self):
        tr = Translator("kn")
        paras = ["ಕನ್ನಡ ಭಾಷೆ ಸುಂದರವಾಗಿದೆ. ಇದು ದ್ರಾವಿಡ ಭಾಷೆಗಳಲ್ಲಿ ಒಂದು."] * 20
        d = brf.layout([documents.Block("para", p) for p in paras], tr.to_cells, {})
        back = [tr.to_text(b.text) for b in brf.paragraphs(brf.parse_brf(brf.to_brf_text(d)))]
        self.assertEqual(back, paras)


BS = chr(92)


class DocumentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_markdown_text(self):
        b = documents.text_to_blocks("# Title\n\nSome **bold** text\n- item\n  - sub\n---page---\nEnd")
        self.assertEqual([x.kind for x in b], ["heading", "para", "item", "item", "page", "para"])
        self.assertEqual(b[1].text, "Some bold text")
        self.assertEqual(b[3].level, 1)

    def test_plain_text_paragraph_modes(self):
        self.assertEqual([x.kind for x in documents.text_to_blocks("a\nb\n\nc", "line", False)], ["para"] * 3)
        self.assertEqual([x.kind for x in documents.text_to_blocks("a\nb\n\nc", "enter", False)], ["para", "line", "para"])
        self.assertEqual([x.text for x in documents.text_to_blocks("a\nb\n\nc", "blank", False)], ["a b", "c"])

    def test_text_encodings(self):
        p = self.tmp / "a.txt"
        p.write_bytes("ಕನ್ನಡ".encode("utf-16"))
        self.assertEqual(documents.open_document(p)[0].text, "ಕನ್ನಡ")
        p.write_bytes(b"\xef\xbb\xbf" + "ಕನ್ನಡ".encode())
        self.assertEqual(documents.open_document(p)[0].text, "ಕನ್ನಡ")
        p.write_bytes("café".encode("cp1252"))
        self.assertEqual(documents.open_document(p)[0].text, "café")

    def test_rtf(self):
        rtf = (r"{\rtf1\ansi\ansicpg1252{\fonttbl{\f0 Arial;}}{\*\generator x;}"
               r"\pard Hello " + BS + "u3221?" + BS + r"u3248? caf\'e9\par Second\page Third\par}")
        text = documents.rtf_to_text(rtf)
        self.assertIn("Hello ಕರ café", text)
        b = documents.text_to_blocks(text, "line", False)
        self.assertEqual([x.kind for x in b], ["para", "para", "page", "para"])

    def test_docx_round_trip(self):
        p = self.tmp / "a.docx"
        documents.save_document(p, "# ಶೀರ್ಷಿಕೆ\nಮೊದಲ ಪ್ಯಾರಾ\n- ಒಂದು\n---page---\nಕೊನೆ")
        b = documents.open_document(p)
        self.assertEqual([(x.kind, x.text) for x in b],
                         [("heading", "ಶೀರ್ಷಿಕೆ"), ("para", "ಮೊದಲ ಪ್ಯಾರಾ"), ("item", "ಒಂದು"), ("page", ""), ("para", "ಕೊನೆ")])

    def test_rtf_round_trip(self):
        p = self.tmp / "a.rtf"
        documents.save_document(p, "# ಶೀರ್ಷಿಕೆ\nಮೊದಲ {ಪ್ಯಾರಾ}\n---page---\nಕೊನೆ 😀")
        text = documents.rtf_to_text(p.read_text("ascii"))
        self.assertIn("ಮೊದಲ {ಪ್ಯಾರಾ}", text)
        self.assertIn("\f", text)
        self.assertIn("😀", text)

    def test_line_breaks_and_numbers_of_every_format(self):
        blocks = [documents.Block("para", "one"), documents.Block("line", "two"), documents.Block("para", "three")]
        for mode in ("line", "enter"):
            text = documents.blocks_to_text(blocks, mode)
            self.assertEqual(documents.text_to_blocks(text, mode), blocks)
            for ext in (".docx", ".rtf"):
                p = self.tmp / (mode + ext)
                documents.save_document(p, text, mode)
                self.assertEqual(documents.open_document(p), blocks, p.name)
        b = documents.html_to_blocks("<p>one<br>two</p><p>three</p><ol><li><p>a</p></li><li>b<ul><li>c</li></ul></li><li>d</li></ol>")
        self.assertEqual([(x.kind, x.text) for x in b],
                         [("para", "one"), ("line", "two"), ("para", "three"), ("item", "1. a"), ("item", "2. b"),
                          ("item", "c"), ("item", "3. d")])
        # a numbered line keeps its number
        self.assertEqual([(x.kind, x.text) for x in documents.text_to_blocks("1. ಒಂದು\n- ಎರಡು")],
                         [("item", "1. ಒಂದು"), ("item", "ಎರಡು")])
        self.assertEqual(documents.rtf_to_text(r"{\rtf1 \lquote a\rquote  \ldblquote b\rdblquote}").strip(), "‘a’ “b”")

    def test_numbers_of_word_lists(self):
        import docx
        d = docx.Document()
        for text, style in (("a", "List Number"), ("b", "List Number"), ("c", "List Bullet")):
            d.add_paragraph(text, style=style)
        p = d.add_paragraph("text")
        p.add_run().add_break(docx.enum.text.WD_BREAK.PAGE)
        p.add_run("after")
        d.save(self.tmp / "n.docx")
        got = [(x.kind, x.text) for x in documents.open_document(self.tmp / "n.docx")]
        self.assertEqual(got[2:], [("item", "c"), ("para", "text"), ("page", ""), ("para", "after")])

    def test_html(self):
        b = documents.html_to_blocks("<html><head><title>x</title><style>p{}</style></head><body><h2>H</h2>"
                                     "<p>One <b>two</b></p><ul><li>a</li></ul><table><tr><td>1</td><td>2</td></tr></table>"
                                     "</body></html>")
        self.assertEqual([(x.kind, x.text) for x in b],
                         [("heading", "H"), ("para", "One two"), ("item", "a"), ("para", "1, 2")])

    def test_odt(self):
        p = self.tmp / "a.odt"
        content = ('<?xml version="1.0"?><office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
                   'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"><office:body><office:text>'
                   '<text:h text:outline-level="1">Head</text:h><text:p>Para<text:s text:c="2"/>x</text:p>'
                   '<text:list><text:list-item><text:p>Item</text:p></text:list-item></text:list>'
                   '</office:text></office:body></office:document-content>')
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("content.xml", content)
        b = documents.open_document(p)
        self.assertEqual([(x.kind, x.text) for x in b], [("heading", "Head"), ("para", "Para  x"), ("item", "Item")])

    def test_epub(self):
        p = self.tmp / "a.epub"
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("META-INF/container.xml", '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
                       '<rootfiles><rootfile full-path="OEBPS/c.opf"/></rootfiles></container>')
            z.writestr("OEBPS/c.opf", '<package xmlns="http://www.idpf.org/2007/opf"><manifest>'
                       '<item id="a" href="a.xhtml"/><item id="b" href="b.xhtml"/></manifest>'
                       '<spine><itemref idref="a"/><itemref idref="b"/></spine></package>')
            z.writestr("OEBPS/a.xhtml", "<html><body><h1>One</h1><p>x</p></body></html>")
            z.writestr("OEBPS/b.xhtml", "<html><body><h1>Two</h1></body></html>")
        b = documents.open_document(p)
        self.assertEqual([x.kind for x in b], ["heading", "para", "page", "heading"])

    def test_save_text_and_markdown(self):
        for ext in (".txt", ".md"):
            p = self.tmp / ("a" + ext)
            documents.save_document(p, "ಒಂದು\nಎರಡು")
            self.assertEqual(documents.read_text_file(p).replace("\r\n", "\n"), "ಒಂದು\nಎರಡು")


class SixKeyTests(unittest.TestCase):
    def chord(self, eng, keys):
        res = None
        for k in keys:
            self.assertTrue(eng.key_down(k))
        for k in keys:
            r = eng.key_up(k)
            if r:
                res = r
        return res

    def test_chords(self):
        e = sixkey.ChordEngine()
        self.assertEqual(self.chord(e, "F"), ("cell", 1))
        self.assertEqual(self.chord(e, "FDJK"), ("cell", 0b11011))
        self.assertEqual(self.chord(e, "FDSJKL"), ("cell", 63))
        self.assertEqual(self.chord(e, " "), ("space", 0))
        self.assertEqual(self.chord(e, "A"), ("backspace", 0))
        self.assertEqual(self.chord(e, ";"), ("enter", 0))

    def test_cell_only_after_all_keys_are_up(self):
        e = sixkey.ChordEngine()
        e.key_down("F")
        e.key_down("D")
        self.assertIsNone(e.key_up("F"))
        e.key_down("F")                 # auto-repeat or a new press while D is still down
        self.assertIsNone(e.key_up("D"))
        self.assertEqual(e.key_up("F"), ("cell", 3))

    def test_other_keys_are_not_taken(self):
        e = sixkey.ChordEngine()
        self.assertFalse(e.key_down("Q"))
        self.assertIsNone(e.key_up("Q"))

    def test_custom_keys(self):
        e = sixkey.ChordEngine({"1": "E", "4": "I"}, "", "")
        self.assertEqual(self.chord(e, "EI"), ("cell", 0b1001))
        self.assertFalse(e.handles("A"))

    def test_word_buffer(self):
        w = sixkey.WordBuffer()
        w.add(1)
        w.add(3)
        self.assertEqual(w.unicode(), "⠁⠃")
        self.assertTrue(w.backspace())
        self.assertEqual(w.take(), "⠁")
        self.assertFalse(w)


@needs_louis
class BatchTests(unittest.TestCase):
    def test_convert_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "a.txt").write_text("ಕನ್ನಡ ಭಾಷೆ\nಎರಡನೆಯ ಸಾಲು", encoding="utf-8")
            (tmp / "b.md").write_text("# ಶೀರ್ಷಿಕೆ\n\nಪಠ್ಯ", encoding="utf-8")
            documents.save_document(tmp / "c.docx", "# Heading\nText")
            (tmp / "skip.xyz").write_text("x")
            st = Settings(tmp / "settings.json")
            st["language"] = "kn"
            files = batch.expand([tmp])
            self.assertEqual(sorted(f.name for f in files), ["a.txt", "b.md", "c.docx"])
            results = batch.convert_all(files, st, None, {"output": "subfolder"})
            self.assertTrue(all(not r.error for r in results), [r.error for r in results])
            out = sorted(p.name for p in (tmp / "BRF").iterdir())
            self.assertEqual(out, ["a.brf", "b.brf", "c.brf"])
            again = batch.convert_all(files[:1], st, None, {"output": "subfolder"})
            self.assertEqual(again[0].target.name, "a (2).brf")
            self.assertIn("3 of 3", batch.summary(results))

    def test_spool_and_leader(self):
        batch.spool_take()
        batch.spool_add(["x1"])
        batch.spool_add(["x2"])
        lock = batch.LeaderLock()
        self.assertTrue(lock.acquire())
        other = batch.LeaderLock()
        if os.name == "nt" or sys.platform.startswith("linux"):
            self.assertFalse(other.acquire())
        lock.release()
        got = batch.gather(wait_quiet=0.2, max_wait=2)
        self.assertEqual([Path(p).name for p in got], ["x1", "x2"])


class SettingsTests(unittest.TestCase):
    def test_defaults_and_save(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "s.json"
            s = Settings(p)
            self.assertEqual(s.page()["cells_per_line"], 40)
            self.assertEqual(s.page()["page_numbers"], "top")
            s["page"]["cells_per_line"] = 32
            s.save()
            self.assertEqual(Settings(p).page()["cells_per_line"], 32)
            p.write_text("{broken", encoding="utf-8")
            self.assertEqual(Settings(p).page()["cells_per_line"], 40)


    def test_settings_of_an_older_version(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "s.json"
            p.write_text(json.dumps({"page": {"page_numbers": "bottom", "cells_per_line": 32}, "text_paragraphs": "line"}))
            s = Settings(p)
            self.assertEqual((s.page()["page_numbers"], s.page()["cells_per_line"], s["text_paragraphs"]), ("top", 32, "enter"))
            s["page"]["page_numbers"] = "bottom"            # chosen now: it stays
            s.save()
            self.assertEqual(Settings(p).page()["page_numbers"], "bottom")
            p.write_text(json.dumps({"page": {"page_numbers": "none"}, "text_paragraphs": "blank"}))
            s = Settings(p)
            self.assertEqual((s.page()["page_numbers"], s["text_paragraphs"]), ("none", "blank"))


class InstallerScriptTests(unittest.TestCase):
    def test_nsis_script_covers_the_program(self):
        from brfeditor.documents import OPEN_EXTENSIONS
        nsi = (Path(__file__).resolve().parent.parent / "installer" / "BrfEditor.nsi").read_text(encoding="utf-8")
        for ext in OPEN_EXTENSIONS:
            self.assertIn(f"!insertmacro ConvertVerb {ext}\n", nsi)
            self.assertIn(f"!insertmacro RemoveVerbsFor ${{ROOT}} {ext}\n", nsi)
        for doc in ("user-guide.html", "user-guide-kn.html"):
            self.assertIn(doc, nsi)
        self.assertIn("WriteUninstaller", nsi)


if __name__ == "__main__":
    unittest.main()
