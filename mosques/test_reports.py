import datetime as dt, json, os, subprocess, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build, reports
from reports import Report, decide

NOW = dt.datetime(2026, 12, 28, 12, tzinfo=dt.timezone.utc)
BOOK = {"on": "2026-12-27", "list": [{"i": 7, "n": "الربيعان", "a": "السرة", "la": 29.3, "lo": 48.0, "q": [20, "12:15", 20, 10, None]}]}


def said(who, minutes, prayer="asr", days=1, mosque=7):
    return Report(mosque, prayer, minutes, who, NOW - dt.timedelta(days=days))


class Decide(unittest.TestCase):
    def ask(self, *r, decided=None):
        return decide(r, BOOK, decided or {}, NOW)

    def test_three_agree(self):
        self.assertEqual(self.ask(said("a", 25), said("b", 25), said("c", 25)),
                         [{"mosque": 7, "prayer": "asr", "was": 20, "now": 25, "people": 3}])

    def test_two_do_not(self):
        self.assertEqual(self.ask(said("a", 25), said("b", 25)), [])

    def test_one_person_counts_once_and_by_his_last_word(self):
        self.assertEqual(self.ask(said("a", 25), said("a", 25, days=2), said("a", 25, days=3)), [])
        self.assertEqual(self.ask(said("a", 25, days=3), said("a", 30), said("b", 25), said("c", 25)), [])

    def test_what_it_is_already(self):
        self.assertEqual(self.ask(said("a", 20), said("b", 20), said("c", 20)), [])

    def test_a_draw_waits(self):
        self.assertEqual(self.ask(*[said(w, 25) for w in "abc"], *[said(w, 30) for w in "def"]), [])
        self.assertEqual(self.ask(*[said(w, 25) for w in "abcg"], *[said(w, 30) for w in "def"])[0]["now"], 25)

    def test_old_ones_and_nonsense(self):
        self.assertEqual(self.ask(*[said(w, 25, days=40) for w in "abc"]), [])
        self.assertEqual(self.ask(*[said(w, 95) for w in "abc"]), [])
        self.assertEqual(self.ask(*[said(w, "25") for w in "abc"]), [])
        self.assertEqual(self.ask(*[said(w, 25, mosque=8) for w in "abc"]), [])
        self.assertEqual(self.ask(*[said(w, 25, prayer="duha") for w in "abc"]), [])

    def test_a_decision_starts_over(self):
        yesterday = {(7, "asr"): NOW - dt.timedelta(hours=12)}
        self.assertEqual(self.ask(*[said(w, 25) for w in "abc"], decided=yesterday), [])
        self.assertEqual(len(self.ask(*[said(w, 25, days=0) for w in "abc"], decided=yesterday)), 1)

    def test_fixed_hours_and_unknown_ones(self):
        self.assertEqual(self.ask(*[said(w, 25, "dhuhr") for w in "abc"])[0]["was"], "12:15")
        self.assertIsNone(self.ask(*[said(w, 15, "isha") for w in "abc"])[0]["was"])


class Applied(unittest.TestCase):
    def over(self, change, book=BOOK):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "7-asr.json"), "w") as f:
                json.dump(change, f)
            return build.applied(book, d)

    def test_laid_over(self):
        book, wrong = self.over({"mosque": 7, "prayer": "asr", "was": 20, "now": 25})
        self.assertEqual((book["list"][0]["q"], wrong), ([20, "12:15", 25, 10, None], []))
        self.assertEqual(BOOK["list"][0]["q"][2], 20)

    def test_a_later_list_has_its_way(self):
        later = {"on": "2027-01-27", "list": [dict(BOOK["list"][0], q=[20, 20, 30, 10, 10])]}
        self.assertEqual(self.over({"mosque": 7, "prayer": "asr", "was": 20, "now": 25}, later)[0]["list"][0]["q"][2], 30)

    def test_a_second_change_after_the_first(self):
        first = self.over({"mosque": 7, "prayer": "asr", "was": 20, "now": 25})[0]
        change = decide([said(w, 30) for w in "abc"], first, {}, NOW)[0]
        self.assertEqual(change["was"], 25)
        self.assertEqual(self.over(reports.kept(change, BOOK, NOW.date()))[0]["list"][0]["q"][2], 30)

    def test_mistakes_are_told(self):
        self.assertTrue(self.over({"mosque": 7, "prayer": "asr", "was": 20, "now": 250})[1])
        self.assertTrue(self.over({"mosque": 7})[1])


class Signed(unittest.TestCase):
    def test_openssl_takes_it(self):
        with tempfile.TemporaryDirectory() as d:
            key, public, sig = (os.path.join(d, n) for n in ("k.pem", "p.pem", "s"))
            subprocess.run(["openssl", "ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", key], check=True)
            subprocess.run(["openssl", "ec", "-in", key, "-pubout", "-out", public], check=True, capture_output=True)
            with open(sig, "wb") as f:
                f.write(reports.sign("a:b:c", open(key).read()))
            done = subprocess.run(["openssl", "dgst", "-sha256", "-verify", public, "-signature", sig], input=b"a:b:c", capture_output=True)
            self.assertEqual(done.returncode, 0)

    def test_the_words_carry_the_change(self):
        change = {"mosque": 7, "prayer": "asr", "was": 20, "now": 25, "people": 3}
        title, body = reports.words(change, BOOK["list"][0])
        self.assertIn("الربيعان", title)
        self.assertEqual(json.loads(body.split("<!-- iqama ")[1].split(" -->")[0]), change)


if __name__ == "__main__":
    unittest.main()
