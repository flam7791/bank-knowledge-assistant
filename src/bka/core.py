"""Procedures corpus, BM25 retrieval, conduct-risk routing and the evidence pack.

The evidence pack is the only thing the answer agent sees: in-force passages for the member of
staff's audience, the route (answer, escalate, decline-advice, insufficient) and why, and freshness
flags. Superseded and draft procedures never reach it.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config"
WORD = re.compile(r"[a-z0-9]+")


def load_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def load_config(d=CONFIG):
    d = Path(d)
    syn = d / "synonyms.json"
    return {"escalation": load_json(d / "escalation.json"), "retrieval": load_json(d / "retrieval.json"),
            "synonyms": load_json(syn)["map"] if syn.exists() else {}}


# ----------------------------------------------------------------------------- corpus

def _value(v: str):
    v = v.strip()
    if v.startswith("[") and v.endswith("]"):
        return [x.strip() for x in v[1:-1].split(",") if x.strip()]
    return v


def load_procedures(folder) -> list[dict]:
    procs = []
    for path in sorted(Path(folder).glob("*.md")):
        text = path.read_text(encoding="utf-8")
        meta, body = {}, text
        if text.startswith("---"):
            end = text.find("\n---", 3)
            for line in text[3:end].splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip()] = _value(v)
            body = text[end + 4:]
        meta.setdefault("id", path.stem)
        audience = meta.get("audience") or []
        procs.append({**meta, "audience": audience if isinstance(audience, list) else [audience], "body": body})
    return procs


def passages(proc: dict) -> list[dict]:
    """One passage per '##' section; the passage ID is PROC-nnn#k."""
    out = []
    parts = re.split(r"(?m)^##\s+", proc["body"])
    for k, part in enumerate(parts[1:], 1):
        heading, _, text = part.partition("\n")
        out.append({"id": f"{proc['id']}#{k}", "procedure": proc["id"], "title": proc.get("title", ""),
                    "section": heading.strip(), "text": " ".join(text.split())})
    return out


def usable(proc: dict, audience: str) -> bool:
    return proc.get("status") == "in-force" and (audience in proc["audience"] or "all" in proc["audience"])


# ----------------------------------------------------------------------------- retrieval

def tokens(text: str, stop: set[str]) -> list[str]:
    out = []
    for t in WORD.findall(text.lower()):
        if t in stop:
            continue
        if len(t) > 4 and t.endswith("s") and not t.endswith("ss"):
            t = t[:-1]
        out.append(t)
    return out


class BM25:
    def __init__(self, docs: list[dict], cfg: dict, vocab: set[str] | None = None):
        self.cfg = cfg
        self.vocab = vocab
        self.stop = set(cfg["stopwords"])
        self.docs = docs
        self.tf = []
        for d in docs:
            toks = tokens(d["text"] + (" " + d["title"] + " " + d["section"]) * cfg["title_boost"], self.stop)
            self.tf.append(Counter(toks))
        self.len = [sum(c.values()) for c in self.tf]
        self.avg = (sum(self.len) / len(self.len)) if self.len else 1.0
        df = Counter(t for c in self.tf for t in c)
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def coverage(self, query: str, doc: dict) -> float:
        """Share of the question's content words (numbers aside) that the passage contains."""
        q = {t for t in tokens(query, self.stop) if not t.isdigit() and (self.vocab is None or t in self.vocab)}
        tf = self.tf[self.docs.index(doc)]
        return round(sum(1 for t in q if t in tf) / len(q), 3) if q else 0.0

    def search(self, query: str, k: int) -> list[tuple[dict, float]]:
        q = set(tokens(query, self.stop))
        k1, b = self.cfg["k1"], self.cfg["b"]
        scored = []
        for d, tf, ln in zip(self.docs, self.tf, self.len):
            s = 0.0
            for t in q:
                f = tf.get(t, 0)
                if f:
                    s += self.idf[t] * f * (k1 + 1) / (f + k1 * (1 - b + b * ln / self.avg))
            if s > 0:
                scored.append((d, round(s, 3)))
        scored.sort(key=lambda x: (-x[1], x[0]["id"]))
        return scored[:k]


# ----------------------------------------------------------------------------- routing

def _phrase_regex(phrase: str) -> re.Pattern:
    words = WORD.findall(phrase.lower().replace("'", ""))
    if not words:
        return re.compile(r"$^")
    tail = r"[a-z0-9]*" if phrase.endswith("*") else ""
    return re.compile(r"\b" + r"\s+".join(map(re.escape, words)) + tail + r"\b")


def conduct_topics(question: str, cfg: dict) -> list[str]:
    q = " ".join(WORD.findall(question.lower().replace("'", "")))
    hits = []
    for name, topic in cfg["topics"].items():
        if any(_phrase_regex(p).search(q) for p in topic["phrases"]):
            hits.append(name)
    return hits


def expand(question: str, synonyms: dict) -> str:
    q = question.lower()
    for k, v in synonyms.items():
        if re.search(r"\b" + re.escape(k) + r"\b", q):
            q += " " + v
    return q


REDACTIONS = [
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "[email]"),
    (re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){3,7}(?:\s?[A-Z0-9]{1,4})?\b"), "[iban]"),
    (re.compile(r"\+?\d[\d .-]{6,}\d"), "[number]"),
]


def redact(question: str, vocabulary: set[str]) -> tuple[str, int]:
    """Remove customer data before anything else sees the question: emails, IBANs, long numbers, and
    capitalised words the procedures never use (names, places). Returns the text and the count."""
    n = 0
    for pattern, label in REDACTIONS:
        question, k = pattern.subn(label, question)
        n += k

    def name(m):
        nonlocal n
        word = m.group(0)
        if word.lower() in vocabulary:
            return word
        n += 1
        return "[name]"

    question = re.sub(r"\b[A-Z][a-z]+\b", name, question)
    question = re.sub(r"(\[name\]\s*)+", "[name] ", question).strip()
    return question, n


# Capitalised words that are not names, so redaction keeps them.
COMMON_WORDS = {"what", "which", "who", "whom", "where", "why", "when", "how", "should", "would", "could", "can", "will",
                "may", "might", "must", "shall", "is", "it", "its", "she", "he", "her", "his", "him", "they", "them",
                "their", "we", "i", "you", "a", "an", "the", "this", "that", "these", "those", "there", "here", "do",
                "does", "did", "has", "have", "had", "please", "hi", "hello", "someone", "somebody", "nobody", "our",
                "my", "mr", "mrs", "ms", "dr", "yes", "no", "also", "today", "tomorrow", "yesterday", "after", "before",
                "customer", "client", "caller", "man", "woman", "daughter", "wife", "husband",
                "partner", "mother", "father", "brother", "sister"}


def vocabulary(procs: list[dict]) -> set[str]:
    return {w for p in procs if p.get("status") == "in-force" for w in WORD.findall((p.get("title", "") + " " + p["body"]).lower())}


def ask(question: str, audience: str, procs: list[dict], cfg: dict, as_of: date) -> dict:
    esc, ret = cfg["escalation"], cfg["retrieval"]
    vocab = vocabulary(procs) | set(ret["stopwords"]) | COMMON_WORDS
    question, redacted = redact(question, vocab)
    question_for_search = question.replace("[name]", " ").replace("[iban]", " ").replace("[number]", " ").replace("[email]", " ")
    pool = [p for p in procs if usable(p, audience)]
    by_id = {p["id"]: p for p in pool}
    # Coverage counts every content word of the question: a name the redaction missed can then give
    # "not found" (a safe failure), but a question on a topic with no procedure cannot borrow two
    # common words from an unrelated passage (an unsafe one). Measured on both gold sets.
    index = BM25([x for p in pool for x in passages(p)], ret, vocab=None)
    search_text = expand(question_for_search, cfg.get("synonyms", {}))
    hits = index.search(search_text, ret["top_k"])
    topics = conduct_topics(question_for_search, esc)
    conduct = [t for t in topics if t != "advice"]

    if conduct:
        # Escalation: only the conduct procedures' passages, starting with their steps; unrelated
        # procedures (for example closing an account when the holder has died) are left out.
        keep = {esc["topics"][t]["procedure"] for t in conduct} - {None}
        chosen = []
        for pid in sorted(keep):
            if pid in by_id:
                parts = passages(by_id[pid])
                steps = [x for x in parts if x["section"].lower().startswith(("steps", "escalation", "act fast", "first contact"))]
                chosen += [(x, None) for x in (steps or parts[:1])]
        chosen += [h for h in hits if h[0]["procedure"] in keep and all(h[0]["id"] != c[0]["id"] for c in chosen)]
        hits = chosen
        route, why = "escalate", "conduct-risk topic: " + ", ".join(conduct)
    elif "advice" in topics:
        route, why = "decline-advice", "the question asks for advice, which staff do not give"
    elif (not hits or hits[0][1] < ret["min_score"]
          or index.coverage(search_text, hits[0][0]) < ret["min_coverage"]):
        route = "insufficient"
        why = (f"no in-force procedure for this audience matches the question well enough "
               f"(score {ret['min_score']}, coverage {ret['min_coverage']})")
        hits = []
    else:
        route, why = "answer", "in-force procedure found"

    evidence = []
    for p, score in hits:
        proc = by_id[p["procedure"]]
        overdue = bool(proc.get("review_by")) and proc["review_by"] < as_of.isoformat()
        evidence.append({**p, "score": score, "version": proc.get("version"), "owner": proc.get("owner"),
                         "review_by": proc.get("review_by"), "review_overdue": overdue})
    teams = [esc["topics"][t]["team"] for t in topics if t != "advice" or not conduct]
    if conduct and "advice" in topics:
        teams.append(esc["topics"]["advice"]["team"])
    # Every pack carries the conduct teams, so the answer agent can escalate a conduct case that the
    # phrase lists missed (measured on the staff-wording held-out set; see evals/EVALS.md).
    conduct_teams = [{"topic": n, "team": t["team"], "procedure": t["procedure"]} for n, t in esc["topics"].items()]
    return {
        "meta": {"tool": "bka", "kind": "evidence pack", "as_of": as_of.isoformat()},
        "question": question,
        "redactions": redacted,
        "audience": audience,
        "route": route,
        "route_reason": why,
        "conduct_topics": topics,
        "escalate_to": teams,
        "advice_requested": "advice" in topics,
        "conduct_teams": conduct_teams,
        "evidence": evidence,
    }
