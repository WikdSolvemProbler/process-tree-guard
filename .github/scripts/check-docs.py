#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Peter Shiller
"""Repository style checker for the documentation set.

Usage, from the repository root:

    python .github/scripts/check-docs.py [--advice] [FILE ...]

With no FILE the script checks every wiki/*.md file, wiki/dictionary.tsv and every
kept documentation file that is not exempt. One line is printed for each finding:

    PATH:LINE: RULE message

The exit status is 1 when any blocking finding exists, and 0 otherwise.

Blocking rules: S1 to S8 and S10 to S14 (style), S11/S12 (frame and fixed headings), B1
(page set and sidebar). Advisory rules A2, A3, A4, A5 and A7 print only with --advice, each
with the confidence of the check. The word budget of a file is a ceiling in this script.

Choices that the checker makes (each can be changed in one place):
  * A bullet item without any sentence-final punctuation is a term and value item and
    is exempt from the sentence rules S1 to S3.
  * Words for the budget (S14) count prose, headings and table cells. Code spans, fenced
    blocks, quoted messages, link targets, Contents lists and back links do not count.
  * Double quoted text is exempt as a program message. With --advice, a quotation that
    does not stand verbatim in the repository sources is reported (rule AQ).
  * A decision record identifier (DESIGN-05) and a file stem (README) are not acronyms.
  * Back links are required on pages that hold a Contents list.
Standard library only.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

PH_CODE, PH_QUOTE, PH_URL = "", "", ""
PH = PH_CODE + PH_QUOTE + PH_URL

SPDX_LINE2 = "<!-- SPDX-License-Identifier: Apache-2.0 -->"
SPDX_LINE3 = "<!-- Copyright 2026 Peter Shiller -->"
BACKLINK = "[↑ Back to Contents](#contents)"
REPO_URL = "https://github.com/WikdSolvemProbler/process-tree-guard"

# ---------------------------------------------------------------- page set
WIKI_BUDGETS = {
    "Home": 700, "Getting-Started": 1600, "Programs-and-Roles": 700,
    "Command-Reference": 1700, "Extendable-Runs": 1300,
    "Extension-Log-and-Holds": 3800, "Approval-Above-the-Cap": 7100,
    "Hook-Integrations": 2300, "Policy-File-and-Layout": 600,
    "Linux-Components": 3200, "Guarantees-and-Limits": 2000,
    "Security-Model": 3000, "Platform-Support": 1500, "Architecture": 900,
    "Source-Tree": 3100, "Dependency-Graph": 3100, "The-Seam-Criterion": 1000,
    "Decision-Records": 4200, "Glossary": 1800, "Testing": 5200,
    "Manual-Prompt-Check": 3600, "Benchmark": 2200, "Measurement": 6200,
    "Building-From-Source": 900, "Contributing-and-Release": 2200,
}
SIDEBAR_GROUPS = [
    ("Use", ["Home", "Getting-Started", "Programs-and-Roles", "Command-Reference",
             "Extendable-Runs", "Extension-Log-and-Holds", "Approval-Above-the-Cap",
             "Hook-Integrations", "Policy-File-and-Layout", "Linux-Components"]),
    ("Understand", ["Guarantees-and-Limits", "Security-Model", "Platform-Support",
                    "Architecture", "Source-Tree", "Dependency-Graph",
                    "The-Seam-Criterion", "Decision-Records", "Glossary"]),
    ("Prove", ["Testing", "Manual-Prompt-Check", "Benchmark", "Measurement"]),
    ("Build", ["Building-From-Source", "Contributing-and-Release"]),
]
SIDEBAR_REPO_FILES = ["README.md", "SECURITY.md", "POLICY.md", "CONTRIBUTING.md",
                      "CHANGELOG.md", "SPEC_Benchmark.md", "CODE_OF_CONDUCT.md",
                      "LICENSE", "NOTICE"]
WIKI_SUPPORT = {"dictionary.tsv", "link-colors.css", "_Sidebar.md", "_Footer.md"}

# ---------------------------------------------------------------- fixed headings
FIXED_HEADINGS = {
    "Extension-Log-and-Holds": [
        "What the log records", "Hold and rate limits", "The reply that is not taken",
        "Library calls inside a run", "Turn-over of the audit file",
        "When the file cannot take lines", "Standard error as the only record",
        "What the file proves", "Known behaviour of the channel"],
    "Approval-Above-the-Cap": [
        "When approval is needed", "What the approval resists",
        "Runs that are refused before any prompt", "Windows Hello",
        "The password check", "The console prompt", "The text of the prompt",
        "Attempts, waits and the retry budget", "The record",
        "The password in memory", "Scope of a vulnerability report"],
    "Manual-Prompt-Check": ["When to run the check", "Steps"],
    "Security-Model": ["Report a vulnerability", "In scope", "Out of scope",
                       "Known behaviour", "Release integrity",
                       "Network use and stored data"],
    "Linux-Components": ["The two components", "Separate service", "Ordinary library",
                         "Administrator installation and enrollment",
                         "Caller requirements", "Outcomes", "Evidence and open points"],
    "Testing": ["The suites", "Run the suites", "Where the suites run",
                "Layout of `tests/`", "The battery", "The campaign tools",
                "Environment variables", "What the tests cover", "Counts"],
    "Contributing-and-Release": ["Requirements", "Rules for changes", "What CI runs",
                                 "Release workflow", "Opt-in Linux archives",
                                 "Publication hygiene"],
}

# ---------------------------------------------------------------- kept files
KEPT_BUDGETS = {
    "README.md": 900, "SECURITY.md": 350, "CONTRIBUTING.md": 300,
    "CODE_OF_CONDUCT.md": 200, "CHANGELOG.md": 1600, "MEASUREMENT.md": 100,
    "src/sys/linux/deployment/README.md": 1300, "assets/sponsors/SOURCES.md": 230,
}
FOLDER_README_BUDGET = 800
EXEMPT_FILES = {"POLICY.md", "NOTICE", "LICENSE", "SPEC_Benchmark.md",
                "wiki/Dependency-Graph.md", "wiki/link-colors.css"}
EXEMPT_PREFIXES = ("tests/benchmark/release-1.0.0/",)
SKIP_DIRS = {".git", "target", "node_modules", "__pycache__"}

ACRO_ALLOW = {"GNU", "PASS", "FAIL", "NOT", "ASSERTED", "MAJOR", "MINOR", "PATCH", "ZIP",
              "README", "LICENSE", "NOTICE", "CHANGELOG", "POLICY", "SECURITY",
              "CONTRIBUTING", "MEASUREMENT", "SOURCES"}
DECISION_PREFIXES = {"DESIGN", "ORG", "SEAM", "SECURITY", "SPEED", "SUITE"}

BLOCKING_RULES = ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S10",
                  "S11", "S12", "S13", "S14", "B1"]


class Finding:
    __slots__ = ("path", "line", "rule", "msg", "blocking")

    def __init__(self, path, line, rule, msg, blocking=True):
        self.path, self.line, self.rule, self.msg, self.blocking = path, line, rule, msg, blocking

    def __str__(self):
        return f"{self.path}:{self.line}: {self.rule} {self.msg}"


class Unit:
    """One prose unit: a paragraph, a list item, a heading or a table cell."""

    def __init__(self, kind, line, raw, numbered=False, section=None):
        self.kind, self.line, self.raw = kind, line, raw
        self.end = line
        self.numbered, self.section = numbered, section
        self.skip = False          # Contents list, back link
        self.acro = True           # takes part in rule S6


class Doc:
    def __init__(self):
        self.lines: list[str] = []
        self.units: list[Unit] = []
        self.headings: list[tuple[int, int, str]] = []   # line, level, raw text
        self.rows: list[tuple[int, list[str]]] = []      # table rows
        self.linkdefs: list[tuple[int, str]] = []
        self.ids: set[str] = set()
        self.fence_lines: set[int] = set()
        self.comment_lines: set[int] = set()


# ================================================================ inline handling
HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)
CODE_RE = re.compile(r"(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.S)
LINK_RE = re.compile(
    r"(!?)\[((?:[^\[\]]|\[[^\[\]]*\])*)\]\(\s*<?([^)\s>]*)>?"
    r"(?:\s+(?:\"[^\"]*\"|'[^']*'))?\s*\)")
AUTOLINK_RE = re.compile(r"<(https?://[^>\s]+)>")
URL_RE = re.compile(r"https?://[^\s<>)\]\"]+")
TAG_RE = re.compile(r"</?[A-Za-z][^>]*>")
QUOTE_RE = re.compile(r"\"[^\"\n]*\"|“[^”]*”")
ATTR_ID_RE = re.compile(r"""(?:id|name)\s*=\s*["']([^"']+)["']""")


def _url_sub(m):
    u = m.group(0)
    tail = ""
    while u and u[-1] in ".,;:!?":
        tail = u[-1] + tail
        u = u[:-1]
    return PH_URL + tail


class Prepared:
    def __init__(self, raw):
        t = HTML_COMMENT.sub(" ", raw)
        t = CODE_RE.sub(PH_CODE, t)
        self.links = [m.group(3) for m in LINK_RE.finditer(t) if m.group(3)]
        t = LINK_RE.sub(lambda m: m.group(2), t)
        t = AUTOLINK_RE.sub(PH_URL, t)
        t = URL_RE.sub(_url_sub, t)
        t = TAG_RE.sub(" ", t)
        self.quotes = [m.group(0)[1:-1] for m in QUOTE_RE.finditer(t)]
        t = QUOTE_RE.sub(PH_QUOTE, t)
        t = re.sub(r"\*\*|__|\*|~~", "", t)
        t = re.sub(r"&[a-z]+;|&#\d+;", " ", t)
        t = re.sub(r"\s+", " ", t).strip()
        self.text = t                       # placeholders stand for one word each
        self.bare = re.sub("[" + PH + "]", "", t)   # placeholders removed


def count_words(t: str) -> int:
    return sum(1 for w in t.split() if re.search(r"\w|[" + PH + "]", w))


ABBR_ALWAYS = ("e.g.", "i.e.", "vs.", "cf.", "viz.", "approx.", "fig.", "al.")
SENT_END = re.compile(r"[.!?]+[\"')\]”]*(?=\s|$)")
NEXT_OK = re.compile(r"[A-Z0-9(\[\"“" + PH + r"]")


def split_sentences(t: str) -> list[str]:
    out, start = [], 0
    for m in SENT_END.finditer(t):
        end = m.end()
        rest = t[end:].lstrip()
        if rest and not NEXT_OK.match(rest):
            continue
        before = t[start:m.start() + 1].split()
        last = before[-1].lower() if before else ""
        if last in ABBR_ALWAYS or re.fullmatch(r"(?:[a-z]\.){1,}", last) or \
                re.fullmatch(r"[a-z]\.", last):
            continue
        if last == "etc." and rest and rest[0].islower():
            continue
        out.append(t[start:end].strip())
        start = end
    tail = t[start:].strip()
    if tail:
        out.append(tail)
    return [s for s in out if count_words(s) > 0]


def slugify(text: str) -> str:
    t = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    t = t.replace("`", "")
    t = re.sub(r"\*+", "", t)
    t = HTML_COMMENT.sub("", t)
    t = t.strip().lower()
    t = re.sub(r"[^\w\s-]", "", t)
    return t.replace(" ", "-")


def heading_slugs(headings: list[tuple[int, int, str]]) -> list[str]:
    seen: dict[str, int] = {}
    out = []
    for _, _, text in headings:
        s = slugify(text)
        n = seen.get(s, 0)
        seen[s] = n + 1
        out.append(s if n == 0 else f"{s}-{n}")
    return out


# ================================================================ markdown parsing
FENCE_OPEN = re.compile(r"^\s*(`{3,}|~{3,})")
HTML_START = re.compile(r"^\s{0,3}<(?!https?://)/?[A-Za-z][\w:-]*(?:\s[^>]*)?/?>")
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
LIST_ITEM = re.compile(r"^(\s*)([-*+]|\d{1,9}[.)])(\s+)(\S.*)?$")
THEMATIC = re.compile(r"^\s*([-*_])(?:\s*\1){2,}\s*$")
LINKDEF = re.compile(r"^\s{0,3}\[[^\]]+\]:\s+(\S+)")


def split_cells(row: str) -> list[str]:
    s = row.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", s)]


def parse_md(text: str) -> Doc:
    doc = Doc()
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    doc.lines = lines
    cur: Unit | None = None
    fence = None
    in_comment = in_html = False
    after_blank = False
    list_indent = None      # content indent of the last list item, None when no list
    list_kind = None
    section = None

    def flush():
        nonlocal cur
        if cur:
            units_append(cur)
            cur = None

    def units_append(u):
        doc.units.append(u)

    for no, line in enumerate(lines, 1):
        s = line.strip()
        if fence:
            doc.fence_lines.add(no)
            if s.startswith(fence[0]) and set(s) == {fence[0]} and len(s) >= len(fence):
                fence = None
            continue
        if in_comment:
            doc.comment_lines.add(no)
            if "-->" in line:
                in_comment = False
            continue
        if in_html:
            if not s:
                in_html = False
                after_blank = True
            else:
                for m in ATTR_ID_RE.finditer(line):
                    doc.ids.add(m.group(1))
            continue
        m = FENCE_OPEN.match(line)
        if m:
            flush()
            fence = m.group(1)
            doc.fence_lines.add(no)
            continue
        if s.startswith("<!--"):
            flush()
            doc.comment_lines.add(no)
            if "-->" not in s:
                in_comment = True
            continue
        if HTML_START.match(line):
            flush()
            in_html = True
            for m2 in ATTR_ID_RE.finditer(line):
                doc.ids.add(m2.group(1))
            continue
        if not s:
            flush()
            after_blank = True
            continue
        if THEMATIC.match(line):
            flush()
            continue
        mh = HEADING.match(line)
        if mh:
            flush()
            level, htext = len(mh.group(1)), mh.group(2)
            doc.headings.append((no, level, htext))
            if level == 2:
                section = htext
            u = Unit("heading", no, htext, section=section)
            u.skip = htext == "Contents"
            doc.units.append(u)
            list_indent = None
            after_blank = False
            continue
        md = LINKDEF.match(line)
        if md:
            flush()
            doc.linkdefs.append((no, md.group(1)))
            continue
        if s.startswith("|"):
            flush()
            after_blank = False
            list_indent = None
            if re.match(r"^\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$", s):
                continue
            cells = split_cells(s)
            doc.rows.append((no, cells))
            for c in cells:
                if c:
                    u = Unit("cell", no, c, section=section)
                    doc.units.append(u)
            continue
        ml = LIST_ITEM.match(line)
        if ml:
            flush()
            indent, marker, gap, rest = ml.group(1), ml.group(2), ml.group(3), ml.group(4) or ""
            numbered = marker[0].isdigit()
            cur = Unit("step" if numbered else "item", no, rest, numbered=numbered,
                       section=section)
            list_indent = len(indent) + len(marker) + len(gap)
            list_kind = (cur.kind, numbered)
            after_blank = False
            continue
        # paragraph text or continuation
        body = re.sub(r"^\s*>+\s?", "", line) if s.startswith(">") else s
        if cur is not None and not after_blank:
            cur.raw += " " + body
            cur.end = no
        else:
            indent = len(line) - len(line.lstrip())
            flush()
            if after_blank and list_indent is not None and indent >= list_indent:
                cur = Unit(list_kind[0], no, body, numbered=list_kind[1], section=section)
            else:
                list_indent = None
                cur = Unit("para", no, body, section=section)
        after_blank = False
    flush()

    for u in doc.units:
        if u.kind in ("item", "step") and u.section == "Contents":
            u.skip = True
        if u.raw.strip() == BACKLINK:
            u.skip = True
    for u in doc.units:
        u.end = max(u.end, u.line)
    return doc


# ================================================================ rule patterns
EM_DASH, EN_DASH = "—", "–"
MONTHS = ("January|February|March|April|May|June|July|August|September|October|"
          "November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept|Sep|Oct|Nov|Dec")
DATE_ISO = re.compile(r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)")
DATE_SLASH = re.compile(r"(?<![\d/])(?:\d{1,2}/\d{1,2}/\d{2,4}|\d{4}/\d{1,2}/\d{1,2})(?![\d/])")
DATE_WORD1 = re.compile(r"\b(?:" + MONTHS + r")\.?\s+(?:\d{1,2}(?:st|nd|rd|th)?,?\s+)?(?:19|20)\d{2}\b")
DATE_WORD2 = re.compile(r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:" + MONTHS + r")\.?,?\s+(?:19|20)\d{2}\b")
DATE_COMPACT = re.compile(r"(?<![\w])\d{1,2}[A-Za-z]{3}\d{4}(?![\w])")
DATE_COMPACT_OK = re.compile(r"\d{2}(?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)\d{4}")

CONTRACTIONS = [
    re.compile(r"\b\w+n['’]t\b", re.I),
    re.compile(r"\b(?:I|you|we|they|he|she|it|that|there|here|what|who|where|how|let)['’]s\b", re.I),
    re.compile(r"\b\w+['’](?:re|ll|ve|d|m)\b", re.I),
]
ACRO_RE = re.compile(
    r"(?<![\w/.-])([A-Z](?=[A-Z0-9]*[A-Z])[A-Z0-9]+)(s?)(?![\w])")


def acronym_uses(t: str):
    """Yield (token, is_definition) for each acronym in masked text t."""
    for m in ACRO_RE.finditer(t):
        tok = m.group(1)
        if tok in ACRO_ALLOW:
            continue
        after = t[m.end():]
        if tok in DECISION_PREFIXES and re.match(r"-\d", after):
            continue
        if re.match(r"\.[A-Za-z]", after):        # a file name such as README.md
            continue
        before = t[:m.start()]
        if tok == "AD" and before.endswith("Azure "):   # the product name Azure AD
            continue
        is_def = (before.endswith("(") and bool(re.search(r"[A-Za-z+#]\s*\($", before))
                  and re.match(r"(?:-\d+)?s?\)", after) is not None)
        # A term whose spelled-out form starts with the acronym itself, such as
        # "GNU is Not Unix (GNU)": the definition follows within the same phrase.
        if not is_def and re.match(r"[^.;:()]{1,60}\(" + re.escape(tok) + r"\)", after):
            is_def = True
        yield tok, is_def


def date_problems(t: str) -> list[str]:
    out = []
    if DATE_ISO.search(t):
        out.append("ISO date; write ddMMMyyyy, for example 12DEC2026")
    if DATE_SLASH.search(t):
        out.append("numeric date with slashes; write ddMMMyyyy")
    if DATE_WORD1.search(t) or DATE_WORD2.search(t):
        out.append("month name with a year; write ddMMMyyyy")
    for m in DATE_COMPACT.finditer(t):
        if not DATE_COMPACT_OK.fullmatch(m.group(0)):
            out.append("date not in the form ddMMMyyyy with capital month")
            break
    return out


PASSIVE_RE = re.compile(
    r"\b(?:is|are|was|were|be|been|being)\s+(?:(?:not|also|only|then|always|never|still)\s+)?"
    r"([a-z]+(?:ed|en)|written|run|made|shown|set|read|held|kept|sent|built|found|given|"
    r"known|taken|done|put|left|lost|bound|paid|told|got|seen|begun)\b", re.I)
PASSIVE_NOT = {"open", "often", "even", "seven", "eleven", "then", "ten", "token", "tokens",
               "green", "listen", "between", "need", "needed_", "indeed", "speed", "feed",
               "seed", "red", "need", "bed", "hundred", "second", "ahead", "instead"}
PROGRESSIVE_RE = re.compile(
    r"\b(?:is|are|was|were|be|been|being)\s+(?:(?:not|also|only|always|never|still)\s+)?([a-z]+ing)\b", re.I)
PROGRESSIVE_NOT = {"nothing", "something", "anything", "everything", "thing", "string",
                   "during", "ring", "king", "spring", "morning", "evening", "ceiling"}


# ================================================================ the checker
class Checker:
    def __init__(self, root: Path = ROOT):
        self.root = root
        self.findings: list[Finding] = []
        self._doc_cache: dict[str, Doc | None] = {}
        self._slug_cache: dict[str, set[str]] = {}
        self.dictionary: list[tuple[str, str, str, str]] | None = None
        self.corpus: str | None = None
        self.docfreq: Counter | None = None

    # ------------------------------------------------------------ plumbing
    def add(self, path, line, rule, msg, blocking=True):
        self.findings.append(Finding(path, line, rule, msg, blocking))

    @staticmethod
    def is_exempt(rel: str) -> bool:
        return rel in EXEMPT_FILES or rel.startswith(EXEMPT_PREFIXES)

    def read(self, rel: str) -> str | None:
        p = self.root / rel
        try:
            return p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return None

    def doc_of(self, rel: str) -> Doc | None:
        if rel not in self._doc_cache:
            t = self.read(rel)
            self._doc_cache[rel] = parse_md(t) if t is not None else None
        return self._doc_cache[rel]

    def slugs_of(self, rel: str) -> set[str] | None:
        if rel not in self._slug_cache:
            d = self.doc_of(rel)
            if d is None:
                return None
            self._slug_cache[rel] = set(heading_slugs(d.headings)) | d.ids
        return self._slug_cache[rel]

    def load_dictionary(self):
        if self.dictionary is None:
            self.dictionary = []
            t = self.read("wiki/dictionary.tsv")
            if t:
                for i, ln in enumerate(t.replace("\r\n", "\n").split("\n")):
                    if i == 0 or not ln.strip():
                        continue
                    c = ln.split("\t")
                    c += [""] * (4 - len(c))
                    self.dictionary.append((c[0], c[1], c[2], c[3]))
        return self.dictionary

    # ------------------------------------------------------------ one markdown file
    def check_markdown(self, rel: str, text: str | None = None, advice=False):
        if self.is_exempt(rel):
            return
        if text is None:
            text = self.read(rel)
            if text is None:
                self.add(rel, 0, "B1", "file cannot be read")
                return
        doc = parse_md(text)
        self._doc_cache[rel] = doc
        is_wiki_page = rel.startswith("wiki/") and rel.endswith(".md") and "/" not in rel[5:] \
            and not Path(rel).name.startswith("_")
        self.check_units(rel, doc, advice, sentence_rules=True)
        self.check_links(rel, doc)
        if is_wiki_page:
            self.check_frame(rel, doc)
        self.check_budget(rel, doc)
        if advice:
            self.check_advice(rel, doc)

    def check_units(self, rel, doc: Doc, advice, sentence_rules=True):
        seen_acro: set[str] = set()
        for u in doc.units:
            if u.skip:
                continue
            p = Prepared(u.raw)
            t = p.text
            # S5 dashes
            if EM_DASH in t or EN_DASH in t:
                self.add(rel, self.where(doc, u, re.compile("[–—]")), "S5",
                         "dash used as punctuation (em dash or en dash); use a comma, colon, semicolon or a new sentence")
            elif re.search(r"(?<=\S) - (?=\S)", t):
                self.add(rel, self.where(doc, u, re.compile(r" - ")), "S5",
                         "hyphen with a space on each side; use a comma, colon, semicolon or a new sentence")
            # S7 dates
            for msg in date_problems(t):
                self.add(rel, u.line, "S7", msg)
            # S8 contractions
            for rx in CONTRACTIONS:
                if rx.search(t):
                    self.add(rel, self.where(doc, u, rx), "S8", "contraction; write the full words")
                    break
            # S6 acronyms
            if u.acro:
                for tok, is_def in acronym_uses(t):
                    if tok in seen_acro:
                        continue
                    seen_acro.add(tok)
                    if not is_def:
                        self.add(rel, u.line, "S6",
                                 f"acronym {tok} is not spelled out at its first use on this page; "
                                 f"write the full term with {tok} in parentheses after it")
            # sentence rules
            # A paragraph or item right after a line "<!-- pinned -->" that holds a string which
            # tests/battery.rs requires word for word: rules S1 to S4 give way to the test for
            # that unit only. The marker has no effect on any other unit.
            pinned = (u.line >= 2
                      and re.fullmatch(r"\s*<!--\s*pinned\s*-->\s*", doc.lines[u.line - 2]) is not None
                      and self.holds_pinned_string("\n".join(doc.lines[u.line - 1:u.end])))
            if sentence_rules and not pinned and u.kind in ("para", "item", "step"):
                self.check_sentences(rel, u, p)

    def pinned_strings(self):
        """The required strings of DOCUMENT_PINS in tests/battery.rs, folded to lower case."""
        if getattr(self, "_pins", None) is None:
            src = self.read("tests/battery.rs") or ""
            start = src.find("const DOCUMENT_PINS")
            end = src.find("\n];", start) if start >= 0 else -1
            pins = []
            if start >= 0 and end > start:
                for arr in re.finditer(r"present:\s*&\[(.*?)\]", src[start:end], re.S):
                    for lit in re.finditer(r'"((?:[^"\\]|\\.)*)"', arr.group(1)):
                        txt = re.sub(r"\\\n\s*", "", lit.group(1))
                        txt = txt.replace('\\"', '"').replace("\\\\", "\\")
                        pins.append(" ".join(txt.lower().split()))
            self._pins = [p for p in pins if p]
        return self._pins

    def holds_pinned_string(self, raw: str) -> bool:
        text = " ".join(raw.lower().split())
        return any(p in text for p in self.pinned_strings())

    def where(self, doc, u, rx):
        for ln in range(u.line, min(u.end, len(doc.lines)) + 1):
            if rx.search(doc.lines[ln - 1]):
                return ln
        return u.line

    def check_sentences(self, rel, u: Unit, p: Prepared):
        t = p.text
        sents = split_sentences(t)
        if u.kind == "item":
            if not re.search(r"[.!?](?:[\"')\]]*)(?:\s|$)", t.replace("e.g.", "").replace("i.e.", "")):
                return          # a term and value item has no sentence
        limit = 20 if u.numbered else 25
        rule = "S1" if u.numbered else "S2"
        for s in sents:
            n = count_words(s)
            if n > limit:
                head = " ".join(s.split()[:6])
                self.add(rel, u.line, rule,
                         f"sentence has {n} words, limit {limit}"
                         f"{' in a procedure' if u.numbered else ''}; starts: {self.clean(head)}")
        if len(sents) > 6:
            self.add(rel, u.line, "S3", f"paragraph has {len(sents)} sentences, limit 6")
        if u.numbered:
            if ";" in t:
                self.add(rel, u.line, "S4", "numbered step holds a semicolon; one instruction per sentence")
            if re.search(r"\band then\b", t, re.I):
                self.add(rel, u.line, "S4", "numbered step holds the words 'and then'; split into two steps")

    @staticmethod
    def clean(s):
        return re.sub("[" + PH + "]", "...", s)

    # ------------------------------------------------------------ S10 links
    def check_links(self, rel, doc: Doc):
        in_wiki = rel.startswith("wiki/")
        fdir = os.path.dirname(rel)
        for u in doc.units:
            if u.skip and u.section != "Contents":
                continue
            for tgt in Prepared(u.raw).links:
                self.check_link(rel, in_wiki, fdir, u.line, tgt)
        for ln, tgt in doc.linkdefs:
            self.check_link(rel, in_wiki, fdir, ln, tgt)

    def anchor_ok(self, page_rel: str, frag: str) -> bool:
        sl = self.slugs_of(page_rel)
        return sl is not None and frag in sl

    def check_link(self, rel, in_wiki, fdir, line, tgt):
        tgt = tgt.strip()
        if tgt.startswith("../") or tgt.startswith("..\\"):
            self.add(rel, line, "S10", "link begins with ../; use the absolute address of the repository file")
            return
        murl = re.match(r"^https://github\.com/WikdSolvemProbler/process-tree-guard/wiki(?:/([^#?]*))?(?:#(.*))?$", tgt)
        if murl:
            page, frag = murl.group(1) or "Home", murl.group(2)
            prel = f"wiki/{page}.md"
            if not (self.root / prel).exists() and not (self.root / "wiki" / page).exists():
                self.add(rel, line, "S10", f"link to wiki page {page} that does not exist in wiki/")
            elif frag and prel and (self.root / prel).exists() and not self.anchor_ok(prel, frag):
                self.add(rel, line, "S10", f"anchor #{frag} does not exist on page {page}")
            return
        if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", tgt):
            mb = re.match(r"^https://github\.com/WikdSolvemProbler/process-tree-guard/blob/main/([^#?]+)", tgt)
            if mb and not (self.root / mb.group(1)).exists():
                self.add(rel, line, "AL", f"advice (confidence high): repository path {mb.group(1)} "
                         "is not in the worktree", blocking=False)
            return
        path, _, frag = tgt.partition("#")
        if not path:
            if frag and not self.anchor_ok(rel, frag) and rel.endswith(".md"):
                self.add(rel, line, "S10", f"anchor #{frag} does not exist in this file")
            return
        if in_wiki:
            dest = os.path.normpath(os.path.join("wiki", path)).replace("\\", "/")
            if not dest.startswith("wiki/") or not (self.root / dest).is_file():
                self.add(rel, line, "S10",
                         f"relative link {path} does not resolve to a file in wiki/; "
                         "a link to a repository file must be absolute")
                return
        else:
            dest = os.path.normpath(os.path.join(fdir, path)).replace("\\", "/")
            if dest.startswith("wiki/"):
                self.add(rel, line, "S10", "link to a wiki page must use the absolute wiki address")
                return
            if not (self.root / dest).exists():
                self.add(rel, line, "S10", f"relative link {path} does not resolve to a file")
                return
        if frag and dest.endswith(".md") and not self.anchor_ok(dest, frag):
            self.add(rel, line, "S10", f"anchor #{frag} does not exist on page {path}")

    # ------------------------------------------------------------ S11, S12
    def check_frame(self, rel, doc: Doc):
        stem = Path(rel).stem
        L = doc.lines
        want = "# " + stem.replace("-", " ")
        if not L or L[0].strip() != want:
            self.add(rel, 1, "S11", f"line 1 must be '{want}'")
        if len(L) < 3 or L[1].strip() != SPDX_LINE2 or L[2].strip() != SPDX_LINE3:
            self.add(rel, 2, "S11", "lines 2 and 3 must be the two SPDX comment lines")
        h2 = [(ln, tx) for ln, lv, tx in doc.headings if lv == 2]
        others = [(ln, tx) for ln, tx in h2 if tx != "Contents"]
        has_contents = any(tx == "Contents" for _, tx in h2)
        if len(others) >= 4 and not has_contents:
            self.add(rel, 1, "S11", f"page has {len(others)} second-level headings and no Contents list")
        if has_contents:
            self.check_contents(rel, doc, others)
            self.check_backlinks(rel, doc, h2)
        want_heads = FIXED_HEADINGS.get(stem)
        if want_heads:
            have = {tx for _, tx in h2}
            for w in want_heads:
                if w not in have:
                    self.add(rel, 1, "S12", f"fixed second-level heading missing: {w}")

    def check_contents(self, rel, doc: Doc, others):
        cl = next(ln for ln, lv, tx in doc.headings if lv == 2 and tx == "Contents")
        nxt = min([ln for ln, lv, tx in doc.headings if ln > cl and lv <= 2] + [len(doc.lines) + 1])
        items = []
        for ln in range(cl + 1, nxt):
            if ln in doc.fence_lines or ln in doc.comment_lines:
                continue
            m = re.match(r"^[-*]\s+\[(.*)\]\(#([^)]*)\)\s*$", doc.lines[ln - 1])
            if m:
                items.append((ln, m.group(1), m.group(2)))
        h2s = [(ln, lv, tx) for ln, lv, tx in doc.headings if lv == 2 and tx != "Contents"]
        slugs = dict(zip([h[0] for h in doc.headings], heading_slugs(doc.headings)))
        want = [(tx, slugs[ln]) for ln, lv, tx in h2s]
        have = [(t, a) for _, t, a in items]
        if want != have:
            for i in range(max(len(want), len(have))):
                w = want[i] if i < len(want) else None
                h = have[i] if i < len(have) else None
                if w != h:
                    where = items[i][0] if i < len(items) else cl
                    self.add(rel, where, "S11",
                             f"Contents entry {i + 1} differs from the second-level headings "
                             f"(expected {w[0] if w else 'nothing'}, found {h[0] if h else 'nothing'})")
                    break

    def check_backlinks(self, rel, doc: Doc, h2):
        total = len(doc.lines)
        for ln, tx in h2:
            if tx == "Contents":
                continue
            nxt = min([b for b in [ln2 for ln2, lv, _ in doc.headings if lv <= 2] if b > ln] + [total + 1])
            last = None
            for k in range(nxt - 1, ln, -1):
                if k in doc.comment_lines:
                    continue
                if doc.lines[k - 1].strip():
                    last = k
                    break
            if last is None or doc.lines[last - 1].strip() != BACKLINK:
                self.add(rel, last or ln, "S11", f"section '{tx}' does not end with the back link line")

    # ------------------------------------------------------------ S14
    def budget_words(self, doc: Doc) -> int:
        n = 0
        for u in doc.units:
            if u.skip or (u.kind == "heading" and u.raw == "Contents"):
                continue
            n += count_words(Prepared(u.raw).bare)
        return n

    def budget_of(self, rel: str):
        if rel.startswith("wiki/") and rel.endswith(".md") and "/" not in rel[5:]:
            return WIKI_BUDGETS.get(Path(rel).stem)
        return KEPT_BUDGETS.get(rel)

    def check_budget(self, rel, doc: Doc):
        b = self.budget_of(rel)
        if b is None:
            return
        n = self.budget_words(doc)
        if n > b:
            self.add(rel, 1, "S14", f"{n} words against a budget of {b}")

    # ------------------------------------------------------------ dictionary, S13
    def check_dictionary(self, advice=False):
        rel = "wiki/dictionary.tsv"
        t = self.read(rel)
        if t is None:
            self.add(rel, 0, "B1", "file is missing")
            return
        seen: set[str] = set()
        for i, ln in enumerate(t.replace("\r\n", "\n").split("\n"), 1):
            if i == 1 or not ln.strip():
                continue
            cols = ln.split("\t")
            for ci, c in enumerate(cols):
                p = Prepared(c)
                tx = p.text
                if EM_DASH in tx or EN_DASH in tx:
                    self.add(rel, i, "S5", "dash used as punctuation (em dash or en dash)")
                elif re.search(r"(?<=\S) - (?=\S)", tx):
                    self.add(rel, i, "S5", "hyphen with a space on each side")
                for m in date_problems(tx):
                    self.add(rel, i, "S7", m)
                for rx in CONTRACTIONS:
                    if rx.search(tx):
                        self.add(rel, i, "S8", "contraction; write the full words")
                        break
                if ci == 2:
                    for tok, is_def in acronym_uses(tx):
                        if tok in seen:
                            continue
                        seen.add(tok)
                        if not is_def:
                            self.add(rel, i, "S6", f"acronym {tok} is not spelled out at its first use in this file")

    def check_glossary_sync(self):
        rel = "wiki/Glossary.md"
        d = self.doc_of(rel)
        t = self.read("wiki/dictionary.tsv")
        if d is None or t is None:
            return
        g = {}
        for ln, cells in d.rows:
            if len(cells) >= 3 and cells[0] != "Approved word":
                g[cells[0]] = (ln, norm_ws(cells[1]), norm_ws(cells[2]))
        dic = {}
        for i, row in enumerate(t.replace("\r\n", "\n").split("\n"), 1):
            if i == 1 or not row.strip():
                continue
            c = row.split("\t")
            c += [""] * (4 - len(c))
            dic[c[0]] = (i, norm_ws(c[2]), norm_ws(c[3]))
        for term, (ln, mean, dnu) in dic.items():
            if term not in g:
                self.add("wiki/dictionary.tsv", ln, "S13", f"term '{term}' is missing from the Glossary table")
            else:
                if g[term][1] != mean:
                    self.add(rel, g[term][0], "S13", f"meaning of '{term}' differs from wiki/dictionary.tsv line {ln}")
                if g[term][2] != dnu:
                    self.add(rel, g[term][0], "A3", f"advice (confidence high): do-not-use column of '{term}' "
                             f"differs from wiki/dictionary.tsv line {ln}", blocking=False)
        for term, (ln, _, _) in g.items():
            if term not in dic:
                self.add(rel, ln, "S13", f"term '{term}' is missing from wiki/dictionary.tsv")

    # ------------------------------------------------------------ B1: page set, sidebar
    def check_page_set(self, wiki_files: list[str]):
        names = {Path(f).stem for f in wiki_files if f.endswith(".md") and not Path(f).name.startswith("_")}
        for stem in WIKI_BUDGETS:
            if stem not in names:
                self.add(f"wiki/{stem}.md", 0, "B1", "page of the page set is missing")
        for stem in sorted(names - set(WIKI_BUDGETS)):
            self.add(f"wiki/{stem}.md", 0, "B1", "page is not in the page set")
        for need in sorted(WIKI_SUPPORT):
            if not (self.root / "wiki" / need).exists():
                self.add(f"wiki/{need}", 0, "B1", "support file of the wiki is missing")
        self.check_sidebar()

    def check_sidebar(self):
        rel = "wiki/_Sidebar.md"
        d = self.doc_of(rel)
        if d is None:
            return
        want = [(h, [f"{p}.md" for p in pages]) for h, pages in SIDEBAR_GROUPS]
        want.append(("Repository", [f"{REPO_URL}/blob/main/{f}" for f in SIDEBAR_REPO_FILES]))
        have, cur = [], None
        for ln, line in enumerate(d.lines, 1):
            if ln in d.fence_lines or ln in d.comment_lines:
                continue
            m = re.match(r"^##\s+(.*?)\s*$", line)
            if m:
                cur = (m.group(1), [])
                have.append(cur)
                continue
            m = re.match(r"^\s*[-*]\s+\[[^\]]*\]\(([^)\s]+)\)", line)
            if m and cur is not None:
                cur[1].append(m.group(1).split("#")[0])
        if [(h, l) for h, l in have] != want:
            for (h, l), (wh, wl) in zip(have + [("", [])] * len(want), want):
                if (h, l) != (wh, wl):
                    self.add(rel, 1, "B1", f"sidebar group '{wh}' differs from the page map")
                    break
            else:
                self.add(rel, 1, "B1", "sidebar groups differ from the page map")

    # ------------------------------------------------------------ advice
    def load_corpus(self):
        if self.corpus is None:
            parts = []
            for top in ("src", "tests", "integrations", ".github"):
                base = self.root / top
                for dp, dn, fn in os.walk(base):
                    dn[:] = [d for d in dn if d not in SKIP_DIRS and d != "release-1.0.0"]
                    for f in fn:
                        if f.endswith((".rs", ".py", ".json", ".ps1", ".sh", ".yml", ".toml")):
                            try:
                                parts.append((Path(dp) / f).read_text(encoding="utf-8", errors="ignore"))
                            except OSError:
                                pass
            for f in ("install.ps1", "uninstall.ps1", "build.rs", "Cargo.toml", "POLICY.md"):
                t = self.read(f)
                if t:
                    parts.append(t)
            c = "\n".join(parts)
            self.corpus = c.replace('\\"', '"')
        return self.corpus

    def load_docfreq(self, files):
        if self.docfreq is None:
            self.docfreq = Counter()
            for f in files:
                t = self.read(f) or ""
                for w in set(re.findall(r"[a-z]{5,}", CODE_RE.sub(" ", t).lower())):
                    self.docfreq[w] += 1
        return self.docfreq

    def check_advice(self, rel, doc: Doc):
        dic = self.load_dictionary()
        dnu = []
        for word, _, _, bad in dic:
            for b in re.split(r"[;]", bad):
                b = re.sub(r"\(.*?\)", "", b).strip().lower()
                if b and b != "none":
                    dnu.append((b, word))
        dnu_re = [(re.compile(r"\b" + re.escape(b) + r"\b", re.I), b, w) for b, w in dnu]
        corpus = None
        for u in doc.units:
            if u.skip:
                continue
            p = Prepared(u.raw)
            t = p.text
            if u.kind in ("para", "item", "step"):
                for m in PASSIVE_RE.finditer(t):
                    if m.group(1).lower() in PASSIVE_NOT:
                        continue
                    self.add(rel, u.line, "A2", f"advice (confidence medium): possible passive voice: "
                             f"'{m.group(0)}'", blocking=False)
                for m in PROGRESSIVE_RE.finditer(t):
                    if m.group(1).lower() in PROGRESSIVE_NOT:
                        continue
                    self.add(rel, u.line, "A5", f"advice (confidence low): progressive form: "
                             f"'{m.group(0)}'; use the simple present", blocking=False)
                for m in re.finditer(r"\b(?:will|would)\b", t, re.I):
                    self.add(rel, u.line, "A5", "advice (confidence low): future or conditional tense; "
                             "use the simple present", blocking=False)
                    break
                for m in re.finditer(r"\bshould\b", t, re.I):
                    self.add(rel, u.line, "A7", "advice (confidence high): 'should' is not used; "
                             "write 'must' for an obligation", blocking=False)
                for m in re.finditer(r"\bmay\b", t, re.I):
                    self.add(rel, u.line, "A7", "advice (confidence medium): 'may' states only a possibility "
                             "that the guard does not control; a pinned phrase that holds it stays", blocking=False)
                for rx, b, w in dnu_re:
                    if rx.search(t):
                        self.add(rel, u.line, "A3", f"advice (confidence low): '{b}' is in the do-not-use "
                                 f"column for the term '{w}'; check the meaning", blocking=False)
            for q in Prepared(u.raw).quotes:
                if len(q) >= 4:
                    if corpus is None:
                        corpus = self.load_corpus()
                    if q not in corpus:
                        self.add(rel, u.line, "AQ", "advice (confidence medium): quoted text does not stand "
                                 f"verbatim in the repository sources: {q[:60]}", blocking=False)

    def advice_unknown_words(self, rel, doc: Doc, files):
        freq = self.load_docfreq(files)
        known = set()
        for word, _, _, _ in self.load_dictionary():
            known.update(re.findall(r"[a-z]+", word.lower()))
        words = Counter()
        for u in doc.units:
            if u.skip:
                continue
            for w in re.findall(r"[a-z]{5,}", Prepared(u.raw).bare.lower()):
                words[w] += 1
        unk = sorted(w for w in words if freq[w] <= 1 and w not in known and w.rstrip("s") not in known)
        if unk:
            self.add(rel, 1, "A4", f"advice (confidence low): {len(unk)} words that no other file holds "
                     f"and that are outside wiki/dictionary.tsv, for a reader to judge: "
                     + ", ".join(unk[:40]) + (" ..." if len(unk) > 40 else ""), blocking=False)


def norm_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("\\|", "|")).strip()


# ================================================================ file sets and main
def default_files(root: Path):
    wiki = sorted(p.name for p in (root / "wiki").glob("*") if p.is_file())
    wiki_md = [f"wiki/{n}" for n in wiki if n.endswith(".md")]
    kept = [f for f in KEPT_BUDGETS if (root / f).exists()]
    folders = []
    for top in ("src", "tests", "integrations"):
        for dp, dn, fn in os.walk(root / top):
            dn[:] = sorted(d for d in dn if d not in SKIP_DIRS)
            rel_dir = os.path.relpath(dp, root).replace("\\", "/")
            if rel_dir.startswith(EXEMPT_PREFIXES[0].rstrip("/")):
                dn[:] = []
                continue
            if "README.md" in fn:
                r = f"{rel_dir}/README.md"
                if r not in KEPT_BUDGETS:
                    folders.append(r)
    return wiki, wiki_md, kept, sorted(folders)


def run(root: Path, files: list[str], advice: bool) -> Checker:
    ck = Checker(root)
    explicit = bool(files)
    if not explicit:
        wiki, wiki_md, kept, folders = default_files(root)
        files = wiki_md + kept + folders
        ck.check_page_set(wiki_md)
    allfiles = list(files)
    if explicit:
        _, d_md, d_kept, d_folders = default_files(root)
        allfiles = d_md + d_kept + d_folders
    for rel in files:
        rel = rel.replace("\\", "/")
        if rel.startswith("./"):
            rel = rel[2:]
        if ck.is_exempt(rel):
            continue
        if rel == "wiki/dictionary.tsv":
            ck.check_dictionary(advice)
            continue
        if rel.endswith(".md"):
            ck.check_markdown(rel, advice=advice)
            if advice:
                d = ck.doc_of(rel)
                if d is not None:
                    ck.advice_unknown_words(rel, d, allfiles)
    if not explicit:
        ck.check_dictionary(advice)
    if not explicit or any(f.replace("\\", "/") in ("wiki/dictionary.tsv", "wiki/Glossary.md") for f in files):
        ck.check_glossary_sync()
    if not explicit:
        total = 0
        for rel in folders:
            d = ck.doc_of(rel)
            if d is not None:
                total += ck.budget_words(d)
        if total > FOLDER_README_BUDGET:
            ck.add("(folder README files)", 0, "S14",
                   f"the folder README files hold {total} words against a budget of {FOLDER_README_BUDGET}")
    return ck


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Documentation style checker")
    ap.add_argument("--advice", action="store_true", help="also print advisory findings")
    ap.add_argument("files", nargs="*", metavar="FILE")
    a = ap.parse_args(argv)
    ck = run(ROOT, a.files, a.advice)
    fs = sorted(ck.findings, key=lambda f: (f.path, f.line, f.rule))
    shown = [f for f in fs if f.blocking or a.advice or f.rule == "S14"]
    for f in shown:
        print(f)
    cnt = Counter(f.rule for f in fs if f.blocking)
    order = BLOCKING_RULES
    parts = [f"{r}={cnt[r]}" for r in order if cnt[r]]
    nblock = sum(cnt.values())
    print(f"blocking findings: {nblock}" + (f" ({', '.join(parts)})" if parts else ""), file=sys.stderr)
    adv = Counter(f.rule for f in fs if not f.blocking)
    if adv:
        print("advice findings: " + ", ".join(f"{k}={v}" for k, v in sorted(adv.items())), file=sys.stderr)
    return 1 if nblock else 0


if __name__ == "__main__":
    sys.exit(main())
