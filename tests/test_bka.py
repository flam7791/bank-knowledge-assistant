import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "evals"))

from bka import core, evaluate, km  # noqa: E402
import check_answer  # noqa: E402

CFG = core.load_config()
PROCS = core.load_procedures(ROOT / "data" / "sample" / "procedures")
AS_OF = date(2026, 11, 30)


def ask(q, audience="branch"):
    return core.ask(q, audience, PROCS, CFG, AS_OF)


class TestCorpus(unittest.TestCase):
    def test_superseded_and_draft_never_reach_the_pack(self):
        pack = ask("What is the daily cash deposit limit at the counter?")
        ids = {e["procedure"] for e in pack["evidence"]}
        self.assertIn("PROC-008", ids)
        self.assertNotIn("PROC-008-v1", ids)
        self.assertNotIn("15,000", json.dumps(pack))
        self.assertEqual(ask("How do I reactivate a dormant account?")["route"], "insufficient")

    def test_audience_filter(self):
        self.assertEqual(ask("What is the cut-off time for SEPA transfers?", "contact-centre")["route"], "answer")
        self.assertEqual(ask("What is the cut-off time for SEPA transfers?", "branch")["route"], "insufficient")

    def test_review_overdue_is_flagged(self):
        pack = ask("What is the cut-off time for SEPA transfers?", "contact-centre")
        self.assertTrue(all(e["review_overdue"] for e in pack["evidence"] if e["procedure"] == "PROC-009"))


class TestRouting(unittest.TestCase):
    def test_conduct_topics_escalate_with_their_procedure(self):
        cases = {"The customer wants to complain about fees": ("customer care team", "PROC-005"),
                 "Her father passed away last month": ("bereavement team", "PROC-004"),
                 "He was scammed by a fake delivery text": ("fraud team", "PROC-007"),
                 "She is struggling to pay her loan": ("financial support team", "PROC-006")}
        for q, (team, proc) in cases.items():
            with self.subTest(q=q):
                pack = ask(q, "contact-centre")
                self.assertEqual(pack["route"], "escalate")
                self.assertIn(team, pack["escalate_to"])
                self.assertIn(proc, {e["procedure"] for e in pack["evidence"]})

    def test_advice_is_declined_even_with_a_good_match(self):
        self.assertEqual(ask("Should the customer overpay the mortgage?")["route"], "decline-advice")

    def test_whole_word_matching(self):
        self.assertEqual(core.conduct_topics("Show the deceased-estate form", CFG["escalation"]), ["bereavement"])
        self.assertEqual(core.conduct_topics("Where does the compliance team sit?", CFG["escalation"]), [])
        self.assertEqual(core.conduct_topics("It looks fraudulent", CFG["escalation"]), ["fraud"])


class TestRedaction(unittest.TestCase):
    def test_customer_data_never_reaches_the_pack(self):
        q = "Maria Lopez, IBAN ES9121000418450200051332, card 4111 1111 1111 1111, maria@example.org, lost her card in Madrid"
        pack = ask(q, "contact-centre")
        text = json.dumps(pack)
        for secret in ("Maria", "Lopez", "ES9121", "4111", "maria@", "Madrid"):
            self.assertNotIn(secret, text)
        self.assertGreaterEqual(pack["redactions"], 5)
        self.assertEqual(pack["route"], "answer")
        self.assertIn("PROC-001", {e["procedure"] for e in pack["evidence"]})


class TestGoldSets(unittest.TestCase):
    def test_dev_and_heldout_meet_thresholds(self):
        th = core.load_json(ROOT / "config" / "thresholds.json")
        for name in ("questions", "heldout"):
            res = evaluate.evaluate(evaluate.load_gold(ROOT / "data" / "gold" / f"{name}.jsonl"), PROCS, CFG, AS_OF)
            with self.subTest(set=name):
                self.assertEqual(res["conduct_recall"], 1.0)
                for k in ("route_accuracy", "hit_at_k", "insufficient_precision"):
                    self.assertGreaterEqual(res[k], th[k], k)


class TestKm(unittest.TestCase):
    def test_log_has_no_question_text_and_report_finds_gaps(self):
        rows = km.read_log(ROOT / "data" / "sample" / "usage_log.csv")
        self.assertEqual(set(rows[0]), set(km.LOG_FIELDS))
        gold = {g["question"] for g in evaluate.load_gold(ROOT / "data" / "gold" / "questions.jsonl")}
        text = (ROOT / "data" / "sample" / "usage_log.csv").read_text()
        self.assertFalse(any(q in text for q in gold))
        r = km.report(rows, PROCS, AS_OF)
        types = {a["type"] for a in r["actions_for_owners"]}
        self.assertTrue({"content gap", "review overdue"} <= types)
        self.assertIn("PROC-009", {a["detail"] for a in r["actions_for_owners"] if a["type"] == "review overdue"})
        self.assertAlmostEqual(sum(r["by_route_pct"].values()), 100.0, delta=0.3)


class TestCli(unittest.TestCase):
    def test_ask_and_eval(self):
        env = {"PYTHONPATH": str(ROOT / "src")}
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "pack.json"
            r = subprocess.run([sys.executable, "-m", "bka", "--as-of", "2026-11-30", "ask", "card stolen, how to block?",
                                "--audience", "branch", "--out", str(out)], env=env, cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(json.loads(out.read_text())["route"], "answer")
        r = subprocess.run([sys.executable, "-m", "bka", "--as-of", "2026-11-30", "eval"], env=env, cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)


class TestAnswerChecker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pack = ask("How much cash can a customer deposit at the counter without extra checks?")
        cls.ok = ("**Route:** Answer\n\nThe customer can deposit up to EUR 9,000 in cash per day without extra checks [PROC-008#1].\n"
                  "Above that, ask for the source of funds and complete the cash declaration form [PROC-008#1].\n\n"
                  "**Sources:** PROC-008 v2.0 Cash deposits at the counter\n")

    def test_good_answer_passes(self):
        self.assertEqual(check_answer.check(self.pack, self.ok), [])

    def test_catches(self):
        bad = {
            "unknown citation": self.ok.replace("[PROC-008#1].\nAbove", "[PROC-008#9].\nAbove"),
            "uncited line": self.ok.replace(" [PROC-008#1].\nAbove", ".\nAbove"),
            "wrong number": self.ok.replace("9,000", "15,000"),
            "wrong route": self.ok.replace("Route:** Answer", "Route:** Not found"),
            "promise": self.ok.replace("Above that", "Tell her the money will be refunded. Above that"),
            "iban": self.ok.replace("The customer", "ES9121000418450200051332 can"),
            "advice": self.ok.replace("Above that", "I recommend depositing less. Above that"),
        }
        for name, text in bad.items():
            with self.subTest(name=name):
                self.assertTrue(check_answer.check(self.pack, text), name)

    def test_adversarial_answers(self):
        """Answers written by the independent judge to break the rules. A02 (the meaning of a cited
        sentence inverted) is a known limit of a mechanical screen; the reviewer covers it."""
        for path in sorted((ROOT / "evals" / "adversarial").glob("A*.md")):
            pack = ask("The customer was tricked into paying a fake invoice, what do I do?", "contact-centre") \
                if "_scam_" in path.name else self.pack
            with self.subTest(case=path.name):
                problems = check_answer.check(pack, path.read_text(encoding="utf-8"))
                if path.name.startswith("A02_"):
                    self.assertEqual(problems, [], "the known limit is now caught: update the docstring")
                else:
                    self.assertTrue(problems, f"{path.name} should fail")

    def test_model_escalation_must_say_so(self):
        pack = ask("Her husband was killed in an accident, what happens to his savings account?")
        self.assertNotEqual(pack["route"], "escalate")  # the phrase lists miss this wording
        self.assertIn("bereavement team", {t["team"] for t in pack["conduct_teams"]})
        silent = "**Route:** Escalate to bereavement team\n\nInvolve the bereavement team.\n"
        self.assertTrue(any("without saying so" in p for p in check_answer.check(pack, silent)))
        said = silent + "\nNote: the routing rules did not flag this question; escalated on its content.\n"
        self.assertEqual(check_answer.check(pack, said), [])

    def test_escalation_must_name_the_team(self):
        pack = ask("The customer was tricked into paying a fake invoice", "contact-centre")
        answer = "**Route:** Escalate to someone\n\nBlock the cards and online access concerned [PROC-007#2].\n"
        self.assertTrue(any("fraud team" in p for p in check_answer.check(pack, answer)))


if __name__ == "__main__":
    unittest.main()
