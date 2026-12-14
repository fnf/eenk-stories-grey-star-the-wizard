#!/usr/bin/env python3
"""Full-book auto-draft for Grey Star Books 1-4 to Ink (structural, stdlib only) -- shared Wave 2B.

Parses div.maintext only. Emits Ink draft with prose passthrough at
runtime. This script contains only code, regexes and templates.
No book sentences are embedded. Idempotent: overwrites outputs.

Shared engine == Book 3 implementation (superset). All Book 2/3 extensions
(signpost divs, zero-link choices, RNT modifiers, validate-before-emit,
special foe 3-way, negation fallback, generalized dash ranges) are verified
no-ops for the other books (no triggering input in their raws), so no
per-book hook modules are needed. Per-book paths/titles/includes come from
bookXX/book.json (data only). INCLUDE strings stay config constants so a
later engine/ move is a one-line config change.

Usage:
    python tools/draft.py --book 01|02|03|04 [--force]   (from the repo root)
    python tools/draft.py --all [--force]
"""
import argparse
import html
import json
import os
import re
import shutil
import sys
from html.parser import HTMLParser
from pathlib import Path

GS_ROOT = Path(__file__).resolve().parent.parent
BOOKS = ("01", "02", "03", "04")

# Per-book config (set by configure(); module globals so the shared emit
# engine below stays identical to the legacy per-book scripts).
CFG = {}
BOOK_ID = None
SRC = None
OUT = None
COVER_SRC = None
COVER_EPUB = None
COVER_NAME = "cover.jpg"
MAIN_NAME = None
BOOK_TITLE = None
BOOK_AUTHOR = ""
INCLUDES = ["../../../engine/crt.ink", "../../../engine/toolkit.ink", "../../rules.ink"]


def load_book(book):
    """Load bookXX/book.json (data only)."""
    with (GS_ROOT / ("book" + book) / "book.json").open(encoding="utf-8") as f:
        return json.load(f)


def resolve_materials(book_dir):
    env = os.environ.get("GREYSTAR_MATERIALS")
    if env:
        return Path(env)
    # Default: the gitignored ./Materials dir filled by download_books.sh.
    return GS_ROOT / "Materials"


def configure(book):
    """Set module globals (paths/titles/includes) for one book."""
    global CFG, BOOK_ID, SRC, OUT, COVER_SRC, COVER_EPUB, MAIN_NAME
    global BOOK_TITLE, BOOK_AUTHOR, INCLUDES
    CFG = load_book(book)
    BOOK_ID = book
    book_dir = GS_ROOT / ("book" + book)
    materials = resolve_materials(book_dir)
    SRC = materials / CFG["materials_dir"] / CFG["source_subdir"]
    OUT = book_dir / "build" / "full"
    COVER_SRC = materials / CFG["materials_dir"] / CFG["cover_src"]
    COVER_EPUB = materials / CFG["materials_dir"] / CFG["cover_epub"]
    COVER_NAME = CFG.get("cover_name", "cover.jpg")
    MAIN_NAME = "book%s_full.ink" % book
    BOOK_TITLE = CFG["title"]
    BOOK_AUTHOR = CFG.get("author", "")
    INCLUDES = list(CFG.get("includes", ["../../../engine/crt.ink", "../../../engine/toolkit.ink", "../../rules.ink"]))


SECT_RE = re.compile(r"sect(\d+)\.htm$", re.IGNORECASE)
SECT_HREF_RE = re.compile(r'href="sect(\d+)\.htm"', re.IGNORECASE)
SECT_LINK_RE = re.compile(
    r'<a\s+[^>]*href="sect(\d+)\.htm"[^>]*>(.*?)</a>(.*)',
    re.IGNORECASE | re.DOTALL,
)
SUP_RE = re.compile(r"<sup.*?</sup>", re.IGNORECASE | re.DOTALL)
SMALLCAPS_RE = re.compile(
    r'<span[^>]*class="smallcaps"[^>]*>(.*?)</span>',
    re.IGNORECASE | re.DOTALL,
)
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")

MAGIC_MAP = {
    "sorcery": "Sorcery",
    "enchantment": "Enchantment",
    "elementalism": "Elementalism",
    "alchemy": "Alchemy",
    "prophecy": "Prophecy",
    "psychomancy": "Psychomancy",
    "evocation": "Evocation",
}
HIGHER_MAGIC_MAP = {
    "thaumaturgy": "Thaumaturgy",
    "telergy": "Telergy",
    "physiurgy": "Physiurgy",
    "theurgy": "Theurgy",
    "visionary": "Visionary",
    "necromancy": "Necromancy",
}
ALL_MAGIC_MAP = dict(MAGIC_MAP)
ALL_MAGIC_MAP.update(HIGHER_MAGIC_MAP)


def magic_predicate(name):
    """Ink possession predicate for a Magick name (Book 4 aware).

    Higher Magicks live in the separate engine HigherMagicks LIST,
    so they must be gated with has_higher_magic(), never has_magic()
    (which only searches the Lesser LIST). Lesser names return the
    legacy has_magic() form unchanged, so Books 1-3 draft output is
    byte-identical.
    """
    if name in HIGHER_MAGIC_MAP.values():
        return "has_higher_magic(%s)" % name
    return "has_magic(%s)" % name


# P8: DISC_RE removed (unused; magic_of uses MAGIC_MAP direct).
# P8: evaded/evading forms (Book1 0 new).
EVADE_RE = re.compile(r"\bevade[sd]?\b|\bevading\b", re.IGNORECASE)
WIN_RE = re.compile(r"if you (win|kill)\b", re.IGNORECASE)
# P8: allow "you lose N" prefix (Book1 0 new).
LOSE_CHOICE_RE = re.compile(r"^\s*(you\s+)?lose\s+\d+\s+endurance\b", re.IGNORECASE)
BARE_RE = re.compile(
    r"^\s*(now\s+)?(turn to|go to)\s*\d+\s*[\.\?]*\s*$", re.IGNORECASE
)
LOSE_N_RE = re.compile(
    r"\b(lose|loses|lost|deduct)\b[^\d]{0,24}(\d+)\s+endurance\b",
    re.IGNORECASE,
)
TEMP_CS_RE = re.compile(
    r"\b(deduct|reduce|add|increase)\b.{0,80}\bcombat skill\b",
    re.IGNORECASE | re.DOTALL,
)
IMMUNE_RE = re.compile(r"immune to\b", re.IGNORECASE)
IMMUNE_MB_RE = re.compile(r"immune to[^.]*combat_spell", re.IGNORECASE)
MEAL_MUST_RE = re.compile(r"\bmust\s+(eat|stop to eat)\b", re.IGNORECASE)
MEAL_WORD_RE = re.compile(r"\bmeals?\b", re.IGNORECASE)
EAT_WORD_RE = re.compile(r"\beat\b", re.IGNORECASE)
# Meal-restore instruction form: meal word near restore+ENDURANCE in either
# order (Book 1 sects 43/161/215; no other Book 1 paragraph matches).
MEAL_RESTORE_RE = re.compile(
    r"\bmeals?\b[^.]{0,80}?\brestor\w*\b[^.]{0,24}?\bendurance\b"
    r"|\brestor\w*\b[^.]{0,24}?\bendurance\b[^.]{0,80}?\bmeals?\b",
    re.IGNORECASE,
)
# Currency detector: the source currency word is nobles (engine var nobles).
NOBLES_RE = re.compile(r"\bnobles?\b", re.IGNORECASE)
BACKPACK_RE = re.compile(r"\bbackpacks?\b", re.IGNORECASE)
ACTION_RE = re.compile(r"\baction chart\b", re.IGNORECASE)
ITEM_WORD_RE = re.compile(
    r"\b(potion|scroll|gem|tinderbox|herbs?|rope|flask|ticket|"
    r"crystal|firesphere|map|medallion|ring|statuette|orb|pendant)\b",  # P8: +pendant (349 only)
    re.IGNORECASE,
)
KEY_RE = re.compile(r"\b(g[o]lden|silver)\s+key\b", re.IGNORECASE)  # key items (adjective class-spelled)
TORCH_RE = re.compile(r"\btorch\b", re.IGNORECASE)
# P8: WEAPON_RE/WEAPON_VERB_RE removed (unused; WEAPON_CLOSE_RE is wired).
WEAPON_CLOSE_RE = re.compile(
    r"\bweapons?\b[^.]{0,48}?\b(take|keep|lose|lost|erase|mark|drop|discard)\b"
    r"|\b(take|keep|lose|lost|erase|mark|drop|discard)\b[^.]{0,48}?\bweapons?\b",
    re.IGNORECASE,
)
ITEM_GATE_RE = re.compile(
    r"\b(possess|have)\b[^,.;]{0,28}?\b("
    r"nobles?|gem|key|torch|rope|potion|scroll|tinderbox|herbs?|flask|"
    r"ticket|crystal|firesphere|map|medallion|ring|statuette|orb|"
    r"backpack|weapons?)\b",
    re.IGNORECASE,
)
# P7: weapon-name regex for pipeline robustness (defined, not wired to
# TODO(mech-item) for Book 1: bare names FP on enemy armament 29/34/97/
# 171/283/342 and would newly flag pickups 197/255/267/319/346 handled
# explicitly in P4/P6/P9 (B1 FP sweep verified Dec 11:
# enemy-armament sects carry no take, pickup sects coded, TODO-mech-item-less; sect212/350 FP-marked in P4); kept for future verb-gated use).
WEAPON_NAME_RE = re.compile(
    r"\b(sword|spear|mace|dagger|warhammer|quarterstaff|broadsword|axe)\b",
    re.IGNORECASE,
)
# P7: explicit CS/EN regexes for parse_combat (replaces last-two-numbers).
CS_RE = re.compile(r"COMBAT\s+SKILL\s+(\d+)", re.IGNORECASE)
# B6 P0: allow parenthetical qualifier (TARGET/RESISTANCE points at 26/156); B1-5 no-op (no ENDURANCE ().
EN_RE = re.compile(r"ENDURANCE\s*(?:\([^)]*\)\s*)?(\d+)", re.IGNORECASE)
_DASH_CHARS = "\u2013\u2014-"
RANGE_DASH_RE = re.compile("([0-9]{1,2})\\s*[" + _DASH_CHARS + "]\\s*([0-9]{1,2})")  # Book2: +N totals (12: 7-11)
OR_LOWER_RE = re.compile(r"(\d)\s+or\s+(lower|less)\b", re.IGNORECASE)
OR_HIGHER_RE = re.compile(r"(\d)\s+or\s+(higher|above|more)\b", re.IGNORECASE)
BELOW_RE = re.compile(r"below\s+(\d)", re.IGNORECASE)
ABOVE_RE = re.compile(r"above\s+(\d)", re.IGNORECASE)
# P8: OR_LESS_RE removed (subset of OR_LOWER_RE).
AFTER_ROUNDS_RE = re.compile(
    r"after\s+(?:the\s+)?(\d+|first|one|two|three|four|five|six|seven|eight|nine|ten)\s+rounds?\b",
    re.IGNORECASE,
)
# P7: WITHIN word-numbers parity with AFTER (Book 1 uses digit 4 only).
WITHIN_ROUNDS_RE = re.compile(
    r"within\s+(\d+|first|one|two|three|four|five|six|seven|eight|nine|ten)\s+rounds?\b",
    re.IGNORECASE,
)
STILL_RE = re.compile(r"still fighting after", re.IGNORECASE)
ANYTIME_RE = re.compile(
    r"at any (time|stage)|during the fight", re.IGNORECASE
)
END_WORD_RE = re.compile(r"\bendurance\b", re.IGNORECASE)
NUM_RE = re.compile(r"\d+")

WORD_NUM = {
    "first": 1,
    "one": 1,
    "1": 1,
    "two": 2,
    "2": 2,
    "three": 3,
    "3": 3,
    "four": 4,
    "4": 4,
    "five": 5,
    "5": 5,
    "six": 6,
    "6": 6,
    # P8: 7+ (Book1 unused).
    "seven": 7,
    "7": 7,
    "eight": 8,
    "8": 8,
    "nine": 9,
    "9": 9,
    "ten": 10,
    "10": 10,
}

CHUNKS = [
    ("sections_001_120.ink", 1, 120),
    ("sections_121_240.ink", 121, 240),
    ("sections_241_350.ink", 241, 350),
]


def active_chunks():
    """Chunk (fname,lo,hi) list for current CFG (B5=4 chunks from book.json)."""
    rng = CFG.get("chunks")
    if rng:
        out = []
        for lo, hi in rng:
            out.append((f"sections_{lo:03d}_{hi:03d}.ink", int(lo), int(hi)))
        return out
    return CHUNKS
# MAIN_NAME is set by configure() (bookNN_full.ink).
# P11-proto: illustration support (Gary Chalk B&W line art, Project Aon
# personal-use only — keep in build/, never commit). Source ill*.png are
# 386px wide 4-bit, packed by eenky imagePacker to 1-bit ENKM .media.
# Media round: Grey Star sects carry art in div.illustration table
# frames (illN.png full-page + smallN.png spot art), not <figure>.
ILL_RE = re.compile(r"(?:ill|small)\d+\.png$", re.IGNORECASE)


class MaintextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_main = False
        self.depth = 0
        self.in_p = False
        self.cur_class = ""
        self.cur_html = ""
        self.paras = []
        # P10: signpost divs in order (0 sect-links, text-only bodies).
        self.signposts = []
        self.in_sign = False
        self.cur_sign_html = ""
        self.in_fig = 0
        self.cur_fig_src = None
        self.in_sup = 0
        self.h3_text = ""
        # Dec 11: <ul>/<ol> outside <p> capture (was dropped entirely;
        # B24/B25 had book-local restores). One __list__ para per list.
        self.in_list = False
        self.list_items = []
        self.in_li = False
        self.cur_li_html = ""

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == "div" and "maintext" in d.get("class", ""):
            self.in_main = True
            self.depth = 1
            return
        if not self.in_main:
            return
        # P10: signpost div capture in order (leaf text, 0 sect-links).
        if tag == "div" and "signpost" in d.get("class", ""):
            self.in_sign = True
            self.cur_sign_html = ""
            self.depth += 1
            return
        if tag == "div":
            self.depth += 1
        if tag == "figure":
            self.in_fig += 1
            self.cur_fig_src = None
            return
        if tag == "sup":
            self.in_sup += 1
            return
        if self.in_fig > 0:
            # P11-proto: capture <img src="illN.png"> inside <figure>.
            # HTMLParser calls this for <img/> via handle_startendtag.
            if tag == "img" and self.cur_fig_src is None:
                src = d.get("src", "").strip()
                # Keep basename only; OUT + .ink live in same dir so
                # "# IMAGE: illN.png" resolves for imagePacker.
                base = src.split("/")[-1].split("\\")[-1]
                if base and ILL_RE.search(base):
                    self.cur_fig_src = base
            return
        if self.in_sup > 0:
            return
        if tag == "img" and not self.in_p and not self.in_sign and not self.in_list:
            # Media round: div.illustration art (illN/smallN only, so the
            # frame's border tiles and other decorative chrome in the same
            # table never match). Not inside a <p> in GS sources, so the
            # marker keeps exact source position among the paras.
            _base = d.get("src", "").strip().split("/")[-1].split("\\")[-1]
            if _base and ILL_RE.search(_base):
                self.paras.append(("__ill__", _base))
            return
        if self.in_sign:
            attr_s = "".join(f' {k}="{html.escape(v, quote=True)}"' for k, v in attrs)
            self.cur_sign_html += f"<{tag}{attr_s}>"
            return
        if tag in ("ul", "ol") and not self.in_p and not self.in_list:
            self.in_list = True
            self.list_items = []
            return
        if self.in_list:
            if tag == "li" and not self.in_p and not self.in_li:
                self.in_li = True
                self.cur_li_html = ""
            elif self.in_li:
                attr_s = "".join(f' {k}="{html.escape(v, quote=True)}"' for k, v in attrs)
                self.cur_li_html += f"<{tag}{attr_s}>"
            return
        if tag == "p":
            self.in_p = True
            self.cur_class = d.get("class", "")
            self.cur_html = ""
        elif tag == "h3":
            self.in_p = True
            self.cur_class = "__h3__"
            self.cur_html = ""
        elif self.in_p:
            attr_s = "".join(f' {k}="{html.escape(v, quote=True)}"' for k, v in attrs)  # P8: escape
            self.cur_html += f"<{tag}{attr_s}>"

    def handle_endtag(self, tag):
        if tag == "div" and self.in_main:
            if self.in_sign:
                self.signposts.append(self.cur_sign_html)
                self.in_sign = False
                self.cur_sign_html = ""
                self.depth -= 1
                if self.depth <= 0:
                    self.in_main = False
                return
            self.depth -= 1
            if self.depth <= 0:
                self.in_main = False
            return
        if not self.in_main:
            return
        if tag == "figure":
            # P11-proto: emit figure position as ordered para marker.
            if self.cur_fig_src:
                self.paras.append(("__ill__", self.cur_fig_src))
                self.cur_fig_src = None
            self.in_fig = max(0, self.in_fig - 1)
            return
        if tag == "sup":
            self.in_sup = max(0, self.in_sup - 1)
            return
        if self.in_fig > 0 or self.in_sup > 0:
            return
        if self.in_sign:
            self.cur_sign_html += f"</{tag}>"
            return
        if self.in_list:
            if tag == "li" and self.in_li:
                self.list_items.append(self.cur_li_html)
                self.in_li = False
                self.cur_li_html = ""
            elif tag in ("ul", "ol"):
                if self.list_items:
                    self.paras.append(("__list__", "\x1f".join(self.list_items)))
                self.in_list = False
                self.list_items = []
            elif self.in_li:
                self.cur_li_html += f"</{tag}>"
            return
        if tag in ("p", "h3") and self.in_p:
            if self.cur_class == "__h3__":
                self.h3_text = self.cur_html
            else:
                self.paras.append((self.cur_class, self.cur_html))
            self.in_p = False
            self.cur_html = ""
        elif self.in_p:
            self.cur_html += f"</{tag}>"

    def handle_data(self, data):
        if not self.in_main or self.in_fig > 0 or self.in_sup > 0:
            return
        if self.in_sign:
            self.cur_sign_html += data
            return
        if self.in_list:
            if self.in_li:
                self.cur_li_html += data
            return
        if self.in_p:
            self.cur_html += data


def upper_smallcaps(h):
    def _up(m):
        inner = re.sub(r"<[^>]+>", "", m.group(1))
        inner = html.unescape(inner)
        return inner.upper()

    return SMALLCAPS_RE.sub(_up, h)


def to_text(h):
    h = SUP_RE.sub("", h)
    h = upper_smallcaps(h)
    h = re.sub(r"<[^>]+>", " ", h)
    h = html.unescape(h)
    h = h.replace("\xa0", " ").replace("\u2009", " ").replace("\u200a", " ")
    h = h.replace("\u200b", "")
    h = WS_RE.sub(" ", h).strip()
    h = re.sub(r"\s+([.,;!?%:])", r"\1", h)
    h = re.sub(r"\(\s+", "(", h)
    h = re.sub(r"\s+\)", ")", h)
    h = WS_RE.sub(" ", h).strip()
    return h


def ink_escape_body(s):
    s = s.replace("[", "(").replace("]", ")")
    s = s.replace("{", "(").replace("}", ")")
    s = s.replace("#", "\\#")
    stripped = s.lstrip()
    if stripped.startswith(
        ("*", "+", "-", "=", "~", "|", ">", "<", "/", "\\")
    ):
        idx = len(s) - len(stripped)
        s = s[:idx] + "\\" + s[idx:]
    # P8: dead {} branch removed ({/} folded to () above).
    return s


def ink_escape_label(s):
    s = s.replace("[", "(").replace("]", ")")
    s = s.replace("{", "(").replace("}", ")")
    s = s.replace("#", "\\#")
    s = s.replace("->", "-")
    return s.strip()


def parse_combat(inner):
    txt = to_text(inner)
    parts = txt.split(":", 1)
    name = parts[0].strip() if len(parts) > 1 else txt.strip()
    name = WS_RE.sub(" ", name).strip()
    # P7: explicit CS/EN regexes (fail-loud, no last-two-numbers guess).
    m_cs = CS_RE.search(txt)
    m_en = EN_RE.search(txt)
    assert m_cs and m_en, "parse_combat: missing COMBAT SKILL/ENDURANCE"
    cs = int(m_cs.group(1))
    en = int(m_en.group(1))
    disp = txt
    return {"name": name, "cs": cs, "end": en, "disp": disp}


def parse_choice(inner):
    has_rnd = "random.htm" in inner.lower()
    # P8: fail-loud if 2+ sect links per choice (Book1 has 1).
    assert len(SECT_HREF_RE.findall(inner)) <= 1, f"parse_choice: multi-link"
    m = SECT_LINK_RE.search(inner)
    if not m:
        # Book3 P1: zero-link p.choice (61 fail-leaf, 94 RNT death-leg).
        # Preserve as target None, never drop (decisions.log zero-link-choice).
        full_z = to_text(inner)
        return {
            "target": None,
            "pre": full_z,
            "anchor": "",
            "post": "",
            "full": full_z,
            "has_rnd": has_rnd,
        }
    tgt = int(m.group(1))
    anchor = to_text(m.group(2))
    post_html = m.group(3)
    pre_html = inner[: m.start()]
    pre = to_text(pre_html)
    post = to_text(post_html)
    full = to_text(inner)
    return {
        "target": tgt,
        "pre": pre,
        "anchor": anchor,
        "post": post,
        "full": full,
        "has_rnd": has_rnd,
    }


def magic_of(text):
    low = text.lower()
    # Book 4 only: Higher Magick names join the search vocabulary.
    # Books 1-3 keep the Lesser-only map, so their draft output is
    # unchanged even where a Higher name occurs as an ordinary word.
    _map = ALL_MAGIC_MAP if BOOK_ID == "04" else MAGIC_MAP
    if "lesser magick" not in low and "higher magick" not in low:
        for k in sorted(_map.keys(), key=len, reverse=True):
            if re.search(r"\b" + re.escape(k) + r"\b", low):
                # require discipline context to avoid false hits
                if "magick" in low or "spell" in low:
                    return _map[k]
                # Possession template: possess/have ... of <discipline>
                # (Book 1 choice form; the magick/spell gate missed it).
                if re.search(
                    r"\b(?:possess\w*|have)\b[^.]{0,48}?\bof\s+"
                    + re.escape(k)
                    + r"\b",
                    low,
                ):
                    return _map[k]
        return None
    for k in sorted(_map.keys(), key=len, reverse=True):
        if re.search(r"\b" + re.escape(k) + r"\b", low):
            return _map[k]
    return None


def is_bare(full):
    return bool(BARE_RE.match(full))


def trailing_post(post):
    p = post.strip()
    if p in ("", ".", "?", "!", "'"):
        return False
    if re.match(r"^[\s\.\?\!\'\"\u2018\u2019\u201c\u201d\-\u2013\u2014:;, \(\)]*$", p):
        return False
    return bool(re.search(r"[A-Za-z]{2,}", p))


def make_label(pre, post):
    s = pre.strip()
    s = re.sub(r"\s*if\s+so,?\s*$", "", s, flags=re.IGNORECASE)
    for _ in range(3):
        ns = re.sub(
            r"\s*(,?\s*by\s*|\s+and\s*|,\s*then\s*|\s+then\s*|,\s*)$",
            "",
            s,
            flags=re.IGNORECASE,
        )
        if ns == s:
            break
        s = ns.strip()
    s = re.sub(r"^or\s+", "", s, flags=re.IGNORECASE)
    # P5: generalize leading-subordinator strip.
    s = re.sub(r"^(if|when|after|before|while|unless|since)\b[^,]+,\s*", "", s, flags=re.IGNORECASE)
    s = re.sub(r"^or\s+", "", s, flags=re.IGNORECASE)
    m_if = re.match(r"^if\s+you\s+", s, flags=re.IGNORECASE)
    if m_if:
        s = s[m_if.end():]
        m2 = re.match(
            r"^(wish\s+to\s+|want\s+to\s+|would\s+rather\s+|"
            r"would\s+prefer\s+to\s+|would\s+|decide\s+to\s+|"
            r"choose\s+to\s+|possess\s+and\s+wish\s+to\s+use\s+|"
            r"possess\s+|have\s+|are\s+going\s+to\s+|are\s+|"
            r"will\s+|feel\s+that\s+you\s+|feel\s+)",
            s,
            flags=re.IGNORECASE,
        )
        if m2:
            s = s[m2.end():]
    else:
        m_ifn = re.match(r"^if\s+not,?\s*", s, flags=re.IGNORECASE)
        if m_ifn:
            s = s[m_ifn.end():]
    s = re.sub(
        r"^(will\s+you\s+|do\s+you\s+|you\s+can\s+(now\s+)?|"
        r"you\s+may\s+|you\s+must\s+|now\s+)",
        "",
        s,
        flags=re.IGNORECASE,
    )
    if not re.search(r"\bdo not\s+(wish|want)\s+to\b", s, flags=re.IGNORECASE):
        m_w = re.search(
            r"\b(wish|want|decide|choose)\s+to\b", s, flags=re.IGNORECASE
        )
        if m_w:
            s = s[m_w.end():].strip()
        else:
            m_ym = re.search(r",\s*you\s+(may|can|will|must|should)\s+", s, flags=re.IGNORECASE)
            if m_ym:
                s = s[m_ym.end():].strip()
    m_win = re.match(r"^(win|kill)[^,]*,\s*you\s+(can|may)\s+", s, flags=re.IGNORECASE)
    if m_win:
        s = s[m_win.end():].strip()
    m_win2 = re.match(r"^(win|kill)[^,]*,\s*", s, flags=re.IGNORECASE)
    if m_win2 and re.match(r"^you\s+(can|may)\s+", s[m_win2.end():], flags=re.IGNORECASE):
        s = re.sub(r"^you\s+(can|may)\s+", "", s[m_win2.end():], flags=re.IGNORECASE).strip()
    s = re.sub(r"\s*(,?\s*by\s*|\s+and\s*|,\s*then\s*|\s+then\s*|,\s*)$", "", s, flags=re.IGNORECASE).strip()
    s = s.strip(" ,;:")
    if not s:
        return ""
    s = s[0].upper() + s[1:] if len(s) > 1 else s.upper()
    s = re.sub(r"[\?\!]+$", "", s).strip()
    if not s.endswith("."):
        s = s + "."
    # P6: e-ink shortening to <=85 (smart cuts + hard truncate).
    s = shorten_label(s, 85)
    # P6: label quote hygiene only (body keeps UTF-8).
    # Fold curly single quotes to ASCII, drop unbalanced quotes
    # (keep intra-word apostrophes), collapse space, fallback if empty.
    s = s.replace("\u2019", "'").replace("\u2018", "'")
    s = re.sub(r"(?<!\w)'|'(?!\w)", "", s)
    s = WS_RE.sub(" ", s).strip()
    s = re.sub(r",\s*\.", ".", s)
    s = re.sub(r"\.\.+", ".", s)
    s = s.strip()
    tmp = re.sub(r"[\s\.\?\!\,\;\:\'\"\-\(\)]", "", s)
    if len(s) < 3 or not tmp or not re.search(r"[A-Za-z0-9]{2,}", s):
        s = "Continue."
    elif not s.endswith("."):
        s = s + "."
    s = ink_escape_label(s)
    return s


def format_choice(cond, label, target):
    """P8: button normal, transcript bold — `+ {cond}[Label] **Label**<br> -> sectN` (book01 P10 parity).

    cond: "" or "{...} " (with trailing space). label: make_label() output.
    Keeps gating/diverts unchanged; only splits display vs transcript.
    The trailing <br> ends the echoed choice line on eenk: without it
    the bold choice glues onto the next paragraph.
    """
    return f"+ {cond}[{label}] **{label}**<br> -> sect{target}"


# P6: trailing filler words stripped after any label cut (articles,
# possessives, prepositions). No book text.
_STRIP_WORDS = frozenset({
    "the", "a", "an",
    "your", "this", "that", "these", "those", "his", "her",
    "their", "its", "our", "my",
    "in", "on", "at", "to", "of", "for", "with", "without",
    "from", "into", "over", "under", "through", "using",
    "among", "across", "around", "behind", "beyond",
    "against", "between", "upon", "onto", "toward", "towards",
})


def _strip_trailing_fillers(s):
    """Strip trailing filler words iteratively. Returns text w/o period."""
    s = s.strip()
    if s.endswith("."):
        s = s[:-1]
    for _ in range(8):
        s2 = re.sub(r"[,;:]+$", "", s.strip()).strip()
        m = re.search(r"\s+([A-Za-z']+)$", s2)
        if not m:
            s = s2
            break
        last = m.group(1).lower().strip("'")
        if last in _STRIP_WORDS:
            s = s2[:m.start()].strip()
            s = re.sub(r"[,;:]+$", "", s).strip()
            continue
        s = s2
        break
    s = re.sub(r"[,;:]+$", "", s.strip()).strip()
    return s


def _fallback_word_truncate(orig, n):
    """Original truncated at word boundary (guaranteed >=10 if orig long)."""
    body = orig[:-1] if orig.endswith(".") else orig
    cut = body[: n - 1]
    sp = cut.rfind(" ")
    if sp >= 20:
        cut = cut[:sp]
    cut = re.sub(r"[,;:]+$", "", cut).strip()
    if len(cut) < 10:
        cut = body[: n - 1].strip()
    return cut + "."


def shorten_label(s, n=85):
    """Generic length cap, no book text."""
    orig = s
    if len(s) <= n:
        return s
    s2 = re.sub(r"\s*\([^)]+\)", "", s)
    s2 = s2.strip()
    if len(s2) >= 10:
        cleaned = _strip_trailing_fillers(s2)
        if len(cleaned) >= 10:
            if not cleaned.endswith("."):
                cleaned = cleaned + "."
            s = cleaned
            if len(s) <= n:
                return s
        # else too short: keep original s for next stage
    if len(s) > n and re.search(r"\s+and\s+", s, flags=re.IGNORECASE):
        s2 = re.split(r"\s+and\s+", s, flags=re.IGNORECASE, maxsplit=1)[0]
        cleaned = _strip_trailing_fillers(s2)
        if len(cleaned) >= 10:
            s = cleaned + "."
            if len(s) <= n:
                return s
        # else too short: keep s for next stage
    if len(s) > n:
        s2 = re.sub(
            r"\s+(over|using|in|among|through|across|around|behind|beyond|against|under|between|upon|onto|toward|towards|from|into|with|without)\b.+",
            "",
            s,
            flags=re.IGNORECASE,
        )
        s2 = s2.strip()
        if s2 and s2 != s.strip():
            cleaned = _strip_trailing_fillers(s2)
            if len(cleaned) >= 10:
                s = cleaned + "."
                if len(s) <= n:
                    return s
            # else too short: keep s for hard truncate
    if len(s) > n:
        body = s[:-1] if s.endswith(".") else s
        cut = body[: n - 1]
        sp = cut.rfind(" ")
        if sp >= 20:
            cut = cut[:sp]
        cleaned = _strip_trailing_fillers(cut)
        if len(cleaned) >= 10:
            s = cleaned + "."
        else:
            s = _fallback_word_truncate(orig, n)
    return s


def rnt_range_from_pre(pre):
    m = RANGE_DASH_RE.search(pre)
    if m:
        a = int(m.group(1))
        b = int(m.group(2))
        if 0 <= a <= 20 and 0 <= b <= 20:  # Book2: +N totals
            return (min(a, b), max(a, b))
    m = OR_LOWER_RE.search(pre)
    if m:
        v = int(m.group(1))
        if 0 <= v <= 9:
            return (0, v)
    m = OR_HIGHER_RE.search(pre)
    if m:
        v = int(m.group(1))
        if 0 <= v <= 9:
            return (v, 9)
    # P8: OR_LESS folded into OR_LOWER above.
    m = BELOW_RE.search(pre)
    if m and "or above" not in pre.lower() and "or higher" not in pre.lower():
        v = int(m.group(1))
        if 1 <= v <= 9:
            return (0, v - 1)
    # P8: wire ABOVE_RE (bare "above N" -> N+1..9; Book1 21 hand-only).
    m = ABOVE_RE.search(pre)
    if m:
        v = int(m.group(1))
        if 0 <= v <= 8:
            return (v + 1, 9)
    digs = re.findall(r"\b(\d)\b", pre)
    if len(digs) == 1:
        v = int(digs[0])
        return (v, v)
    if len(digs) >= 1:
        for tok in digs:
            v = int(tok)
            if 0 <= v <= 9:
                return (v, v)
    return None

# Book2: RNT total modifiers ("add N to ...", e.g. 12 conditional +2
# with Sixth Sense, 116 unconditional +5). Searched in RNT prompt
# bodies only.
RNT_MOD_RE = re.compile(r"\badd\s+(\d+)\s+to\b", re.IGNORECASE)


def rnt_modifier(bodies):
    # Book3 P1: search ALL bodies (96 has modifier in separate para, not RNT prompt).
    # Returns (amt, disc, needs_todo): needs_todo flags multi-OR/item-conditional/END-mods for enrich.
    for b in bodies:
        m = RNT_MOD_RE.search(b["text"])
        if m:
            amt = int(m.group(1))
            dtxt = b["text"]
            disc = magic_of(dtxt)
            low = dtxt.lower()
            WB = chr(92) + "b"  # word-boundary backslash-b (avoid literal backslash)
            _mm = ALL_MAGIC_MAP if BOOK_ID == "04" else MAGIC_MAP
            n_magic = sum(1 for k in _mm if re.search(WB + re.escape(k) + WB, low))
            multi = n_magic > 1
            item_cond = (disc is None and "if" in low and "endurance" not in low)
            end_mod = "endurance" in low
            todo = bool(multi or item_cond or end_mod)
            return (amt, disc, todo)
    return (0, None, False)


def emit_rnt_roll(L, mod_amt, mod_magic, indent="", silent=False):
    if mod_amt == 0:
        L.append(f"{indent}~ temp roll = roll_rnt()")
    elif mod_magic is None:
        L.append(f"{indent}~ temp roll = roll_rnt() + {mod_amt}")
    else:
        L.append(f"{indent}~ temp roll = roll_rnt()")
        L.append(f"{indent}{{ {magic_predicate(mod_magic)}:")
        L.append(f"{indent}    ~ roll = roll + {mod_amt}")
        L.append(f"{indent}}}")
    if silent:
        # Silent-boring RNT: no roll text, divert only (presentation-only).
        L.append(f"{indent}// silent RNT (boring turn-to, no stakes text)")
    else:
        # NOTE: bare ** here is intentional (enrich anchors match bare draft).
        # tools/fix_bold_cond.py (required pipeline step) guards ALL ** before compile.
        # See phantom-choice bug: bare ** at line start => Ink * flg-18 choice.
        L.append(f"{indent}**You pick {{roll}}.**")


def emit_rnt_branches(L, diverts, items, indent=""):
    # items: sorted [(range, lose_or_None, tgt)]. Generic N-way; for
    # 2-way and 3-way output matches the old Book1 shapes exactly.
    ranges = [r for r, _, _ in items]
    loses = [x for _, x, _ in items]
    tgts = [t for _, _, t in items]

    def _lose(i, ind):
        if loses[i] is not None:
            L.append(f"{ind}~ gs_end = gs_end - {loses[i]}")
            # Issue #3 follow-up: loud RNT END-loss feedback (presentation-only,
            # bare ** intentional — fix_bold_cond guards before compile).
            L.append(f"{ind}**You lose {loses[i]} END. (END: {{gs_end}})**")
            L.append(f"{ind}~ check_death()")
            L.append(f"{ind}{{gs_dead:")
            L.append(f"{ind}    -> game_over")
            L.append(f"{ind}}}")

    def _divert(i, ind):
        # Book3 P1: None tgt = zero-link death-leg -> game_over, no sect divert.
        if tgts[i] is None:
            L.append(f"{ind}-> game_over")
        else:
            L.append(f"{ind}-> sect{tgts[i]}")
            diverts.append(tgts[i])

    if len(items) == 2:
        L.append(f"{indent}{{roll <= {ranges[0][1]}:")
        _lose(0, indent + "    ")
        _divert(0, indent + "    ")
        L.append(f"{indent}- else:")
        _lose(1, indent + "    ")
        _divert(1, indent + "    ")
        L.append(f"{indent}}}")
    else:
        L.append(f"{indent}{{")
        for i in range(len(items) - 1):
            L.append(f"{indent}- roll <= {ranges[i][1]}:")
            _lose(i, indent + "    ")
            _divert(i, indent + "    ")
        L.append(f"{indent}- else:")
        _lose(len(items) - 1, indent + "    ")
        _divert(len(items) - 1, indent + "    ")
        diverts.append(tgts[-1])
        L.append(f"{indent}}}")
def evade_rounds(text):
    m = AFTER_ROUNDS_RE.search(text)
    if m:
        key = m.group(1).lower()
        return WORD_NUM.get(key, 0)
    if ANYTIME_RE.search(text):
        return 0
    if EVADE_RE.search(text):
        return 0
    return 0


# P7: WITHIN cap parser with word-number support (parity with AFTER).
# Unused for Book 1 draft (caps hardcoded in P2) but available for QA.
def within_rounds(text):
    m = WITHIN_ROUNDS_RE.search(text)
    if m:
        key = m.group(1).lower()
        return WORD_NUM.get(key, 0)
    return 0


def esc_ink_str(s):
    return s.replace("\\", "\\\\").replace('"', '\\"')


def build_sections():
    files = sorted(
        SRC.glob("sect*.htm"),
        key=lambda p: int(SECT_RE.search(p.name).group(1)),
    )
    out = {}
    for path in files:
        sid = int(SECT_RE.search(path.name).group(1))
        raw = path.read_text(encoding="utf-8", errors="replace")
        pr = MaintextParser()
        pr.feed(raw)
        pr.close()  # P8: flush buffered data
        bodies = []
        combats = []
        choices = []
        dead = []
        for cls, inner in pr.paras:
            if cls == "__ill__":
                # P11-proto: ordered illustration marker (inner = illN.png).
                bodies.append({"text": "", "has_rnd": False, "raw": "", "ill": inner})
                continue
            if cls == "__list__":
                # Dec 11: source list as ONE comma-joined body line, no
                # numbering/bullets (mirrors shipped B24/B25 local form).
                # Separator is ", " unless previous item ends sentence-like.
                _items = [to_text(x) for x in inner.split("\x1f")]
                _items = [x for x in _items if x]
                if _items:
                    _txt = _items[0]
                    for _it in _items[1:]:
                        _txt += (" " if _txt.endswith((".", "!", "?", ":", ";")) else ", ") + _it
                    if not _txt.endswith((".", "!", "?", ":", ";")):
                        _txt += "."  # B24/B25 local form: line ends as a sentence
                    bodies.append({"text": _txt, "has_rnd": False, "raw": inner})
                continue
            # P8: class membership (Book1 single-class; multi-class future-proof).
            _cls = set(cls.split())
            if "combat" in _cls:
                c = parse_combat(inner)
                if c:
                    combats.append(c)
            elif "choice" in _cls:
                ch = parse_choice(inner)
                if ch:
                    choices.append(ch)
            elif "deadend" in _cls:
                dead.append(to_text(inner))
            else:
                txt = to_text(inner)
                if not txt:
                    continue
                has_rnd = "random.htm" in inner.lower()
                bodies.append({"text": txt, "has_rnd": has_rnd, "raw": inner})
        # Book9 P1: prompt-in-choice (sect314): p.choice with random.htm but
        # 0 sect links is an RNT prompt paragraph, not a divert choice.
        # Promote to bodies (preserves prose + graph); only mixed case.
        # B01-B08 safe: only B09 314 has zero+has_rnd (B03 61/94 zeros are
        # has_rnd False, B01/B05/B06 random choices are linked).
        _linked_n = sum(1 for c in choices if c["target"] is not None)
        _prompt_z = [c for c in choices if c["target"] is None and c.get("has_rnd")]
        if _linked_n and _prompt_z:
            for _pz in _prompt_z:
                _ptxt = (_pz.get("full") or "").strip()
                if _ptxt:
                    bodies.append({"text": _ptxt, "has_rnd": True, "raw": ""})
            choices = [c for c in choices if not (c["target"] is None and c.get("has_rnd"))]
        has_prompt = any(b["has_rnd"] for b in bodies)
        # P10: signposts in order, 0 sect-links (link graph unchanged).
        signposts = []
        for raw_sign in pr.signposts:
            assert not SECT_HREF_RE.search(raw_sign), f"sect{sid} signpost has sect-link"
            txt = to_text(raw_sign)
            if txt:
                signposts.append(txt)
        out[sid] = {
            "bodies": bodies,
            "combats": combats,
            "choices": choices,
            "dead": dead,
            "has_prompt": has_prompt,
            "signposts": signposts,
        }
    return out


def detect_flags(sid, sec):
    bodies = sec["bodies"]
    combats = sec["combats"]
    choices = sec["choices"]
    has_combat = len(combats) > 0
    n = len(choices)
    is_rnt = sec["has_prompt"]
    evades = [c for c in choices if EVADE_RE.search(c["full"])]
    gated = []
    for c in choices:
        d = magic_of(c["full"])
        if d:
            gated.append((c, d))
    wins = [c for c in choices if WIN_RE.search(c["full"])]
    lose_single = n == 1 and bool(LOSE_CHOICE_RE.search(choices[0]["full"])) if n == 1 else False
    bare_single = n == 1 and is_bare(choices[0]["full"]) if n == 1 else False
    win_single = (
        n == 1 and has_combat and bool(WIN_RE.search(choices[0]["full"]))
        if n == 1
        else False
    )
    other_single = (
        n == 1
        and not lose_single
        and not bare_single
        and not win_single
        and not is_rnt
    )
    dup_targets = len({c["target"] for c in choices}) < len(choices) if n > 1 else False
    hand_complex = is_rnt and n == 3 and dup_targets
    single_cost = is_rnt and n == 1
    rnt2 = is_rnt and n == 2
    rnt3 = is_rnt and n == 3 and not dup_targets
    lose_check = False
    if has_combat and n == 2:
        t0 = choices[0]["full"].lower()
        t1 = choices[1]["full"].lower()
        if ("lose any" in t0 and "without losing" in t1) or (
            "lose any" in t1 and "without losing" in t0
        ):
            lose_check = True
    rounds_rule = False
    if has_combat and n == 3:
        blob = " ".join(c["full"] for c in choices)
        if WITHIN_ROUNDS_RE.search(blob) and STILL_RE.search(blob):
            rounds_rule = True
    end_thresh = False
    if not has_combat and not is_rnt and n == 2:
        if all(END_WORD_RE.search(c["full"]) for c in choices):
            if all(NUM_RE.search(c["pre"]) for c in choices):
                end_thresh = True
    mandatory = None
    if not has_combat and not is_rnt and n == 2:
        d0 = magic_of(choices[0]["full"])
        t1 = choices[1]["full"]
        if d0 and re.match(
            r"^\s*if (you do not|not)\b", t1, flags=re.IGNORECASE
        ):
            if not re.search(r"\bwish\b|\bwant\b|\bmay\b", t1, flags=re.IGNORECASE):
                if not re.search(
                    r"\bwish\b|\bmay\b", choices[0]["full"], flags=re.IGNORECASE
                ) or "possess and wish" not in choices[0]["full"].lower():
                    low = t1.lower()
                    if "or if you do not wish" not in low and "or if you do not want" not in low:
                        mandatory = d0
    nobles_gate = False
    nobles_thr = None
    if not has_combat and not is_rnt and n == 2:
        c0 = choices[0]
        c1 = choices[1]
        if NOBLES_RE.search(c0["full"]) and NOBLES_RE.search(c1["full"]):
            if re.search(r"\bhave\b", c0["full"], flags=re.IGNORECASE):
                m = NUM_RE.search(c0["pre"])
                if m:
                    try:
                        nobles_thr = int(m.group(0))
                    except ValueError:
                        nobles_thr = None
                    nobles_gate = nobles_thr is not None
    immune = any(IMMUNE_RE.search(b["text"]) for b in bodies)
    immune_mb = any(IMMUNE_MB_RE.search(b["text"]) for b in bodies)
    temp = False
    if has_combat:
        temp = any(TEMP_CS_RE.search(b["text"]) for b in bodies)
    meal = False
    nobles_b = False
    item_b = False
    for b in bodies:
        t = b["text"]
        if NOBLES_RE.search(t):
            nobles_b = True
        if BACKPACK_RE.search(t) or ACTION_RE.search(t) or ITEM_WORD_RE.search(t) or KEY_RE.search(t) or TORCH_RE.search(t):
            item_b = True
        if WEAPON_CLOSE_RE.search(t):
            item_b = True
        if MEAL_WORD_RE.search(t):
            if (
                MEAL_MUST_RE.search(t)
                or LOSE_N_RE.search(t)
                or EAT_WORD_RE.search(t)
                or MEAL_RESTORE_RE.search(t)
            ):
                meal = True
    nav_mech = False
    if end_thresh or nobles_gate or lose_check:
        nav_mech = True
    if lose_single:
        nav_mech = True
    for c in choices:
        if KEY_RE.search(c["full"]):
            nav_mech = True
    if not has_combat and not is_rnt:
        for c in choices:
            if NOBLES_RE.search(c["full"]) and "have" not in c["full"].lower():
                if "offer" in c["full"].lower():
                    nav_mech = True
    if not has_combat and not is_rnt:
        for c in choices:
            if magic_of(c["full"]) is None:
                if ITEM_GATE_RE.search(c["full"]):
                    nav_mech = True
    trail = any(trailing_post(c["post"]) for c in choices)
    ev_rounds = False
    if has_combat and evades:
        blob = " ".join(c["full"] for c in choices)
        if AFTER_ROUNDS_RE.search(blob) or WITHIN_ROUNDS_RE.search(blob) or STILL_RE.search(blob):
            ev_rounds = True
    ev_deferred = (not has_combat) and len(evades) > 0 and not is_rnt
    return {
        "has_combat": has_combat,
        "n": n,
        "is_rnt": is_rnt,
        "evades": evades,
        "gated": gated,
        "wins": wins,
        "lose_single": lose_single,
        "bare_single": bare_single,
        "win_single": win_single,
        "other_single": other_single,
        "hand_complex": hand_complex,
        "single_cost": single_cost,
        "rnt2": rnt2,
        "rnt3": rnt3,
        "lose_check": lose_check,
        "rounds_rule": rounds_rule,
        "end_thresh": end_thresh,
        "mandatory": mandatory,
        "nobles_gate": nobles_gate,
        "nobles_thr": nobles_thr,
        "immune": immune,
        "immune_mb": immune_mb,
        "temp": temp,
        "meal": meal,
        "nobles_b": nobles_b,
        "item_b": item_b,
        "nav_mech": nav_mech,
        "trail": trail,
        "ev_rounds": ev_rounds,
        "ev_deferred": ev_deferred,
    }


def rnt_prose(pre, post):
    s = pre.strip()
    s = re.sub(r"\s*(,?\s*by\s*|\s+and\s*)$", "", s, flags=re.IGNORECASE).strip()
    s = re.sub(r",\s*$", "", s).strip()
    p = post.strip()
    if s.endswith(".") and p == ".":
        out = s
    elif s.endswith(".") and p == "":
        out = s
    elif not s.endswith(".") and p == ".":
        out = s + "."
    elif p and p not in (".", "?", "!"):
        out = (s + " " + p).strip()
        if not out.endswith((".", "?", "!")):
            out = out + "."
    else:
        out = s if s.endswith((".", "?", "!")) else (s + ".")
    out = re.sub(r",\s*\.", ".", out)
    out = re.sub(r"\.\.+", ".", out)
    out = out.strip()
    if out and out[0].islower():
        out = out[0].upper() + out[1:]
    return out


# Silent-boring RNT design rule (Dec 4): boring = pure range + turn-to,
# no outcome text, no END loss, no post text. Conservative: anything
# ambiguous returns interesting (False) to avoid hiding stakes.
def is_boring_rnt_choice(pre, post):
    # Interesting if END loss in branch.
    if LOSE_N_RE.search(pre) or LOSE_N_RE.search(post):
        return False
    # Interesting if post has trailing meaningful text.
    if trailing_post(post):
        return False
    rp = rnt_prose(pre, post)
    # Interesting if comma + outcome (e.g. "If ... 0-4, you have fallen.").
    if "," in rp:
        after = rp.split(",", 1)[1]
        if re.search(r"[A-Za-z]{2,}", after):
            return False
    # Interesting if multiple sentences.
    core = rp.strip()
    if core.endswith((".", "!", "?")):
        inner = core[:-1]
        if "." in inner or "!" in inner or "?" in inner:
            return False
    low = rp.lower()
    # Interesting if outcome clause ("then you ...").
    if re.search(r"\bthen\b", low):
        return False
    # Strip generic condition phrases, then check for remaining outcome words.
    tmp = low
    tmp = re.sub(r"your (total|score|current)(\s+score)?(\s+is)?(\s+now)?", " ", tmp)
    tmp = re.sub(r"numbers? you have (picked|chosen)", " ", tmp)
    tmp = re.sub(r"you have (picked|chosen)( a number)?", " ", tmp)
    tmp = re.sub(r"you (pick|choose|have picked|have chosen)", " ", tmp)
    tmp = re.sub(r"numbers? (picked|chosen)", " ", tmp)
    tmp = re.sub(r"total (score )?(is )?(now )?", " ", tmp)
    if re.search(r"\b(you|they|we|he|she|your|their|our)\b", tmp):
        return False
    # Interesting if long (boring are short range-only, <70 chars).
    if len(rp) > 70:
        return False
    return True


# Prompt/modifier sentences to strip for boring (silent) knots.
# Story sentences are kept. All regexes are generic, no book text.
_PROMPT_SENT_RES = [
    re.compile(r"\bpick a number from the random number table\b", re.IGNORECASE),
    re.compile(r"\bpick another number\b", re.IGNORECASE),
    re.compile(r"\bto see if\b.*\bpick a number\b", re.IGNORECASE),
    re.compile(r"^\s*if not,?\s+pick\b", re.IGNORECASE),
    re.compile(r"^\s*otherwise,?\s+pick\b", re.IGNORECASE),
    re.compile(r"\bif you\b.*\bpick a number\b", re.IGNORECASE),
    re.compile(r"\badd\s+\d+\s+to\b.*\bnumber\b", re.IGNORECASE),
    re.compile(r"\bdeduct\s+\d+\s+from\b", re.IGNORECASE),
    re.compile(r"\bif you (have|possess)\b.*\badd\s+\d+\b", re.IGNORECASE),
    re.compile(r"\bif your\b.*\b(add|deduct)\s+\d+\b", re.IGNORECASE),
    re.compile(r"\bif at any time\b.*\badd\s+\d+\b", re.IGNORECASE),
    re.compile(r"\bif you have reached\b.*\badd\s+\d+\b", re.IGNORECASE),
]


def strip_rnt_prompt_sentences(text):
    # Split on sentence boundaries, drop prompt/modifier sentences, keep story.
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    kept = []
    for sent in parts:
        is_prompt = False
        for rx in _PROMPT_SENT_RES:
            if rx.search(sent):
                is_prompt = True
                break
        if not is_prompt and re.match(r"^\s*pick\b.*\brandom number table\b", sent, re.IGNORECASE):
            is_prompt = True
        if not is_prompt:
            kept.append(sent)
    out = " ".join(kept).strip()
    out = WS_RE.sub(" ", out).strip()
    return out


def emit_knot(sid, sec, fl):
    L = []
    L.append(f"=== sect{sid} ===")
    # All books auto: upstream @autocheckpoint firmware owns the unnamed slot;
    # emit no manual CHECKPOINT. Future books opt in explicitly.
    if BOOK_ID not in ("01", "02", "03", "04"):
        L.append("# CHECKPOINT")
    has_combat = fl["has_combat"]
    # Section numbers are internal graph addressing only: NEVER print
    # them (no "Section N" heading) — readers must not see them.
    # Silent-boring RNT: compute early so prompt bodies can be stripped.
    # Boring = all plain RNT branches pure range + turn-to. single_cost
    # never silent (cost in bodies, always interesting).
    _silent_rnt = False
    try:
        _ch_early = sec.get("choices", [])
        if fl.get("hand_complex") and _ch_early:
            if all(is_boring_rnt_choice(c["pre"], c["post"]) for c in _ch_early):
                _silent_rnt = True
        elif fl.get("is_rnt") and fl.get("n", 0) >= 2 and not fl.get("single_cost"):
            _plain_early = []
            for _cc in _ch_early:
                _dd = magic_of(_cc["full"])
                _rr = rnt_range_from_pre(_cc["pre"])
                if _dd is not None and _rr is None:
                    continue
                if _rr is not None:
                    _plain_early.append(_cc)
            if len(_plain_early) >= 2 and all(is_boring_rnt_choice(c["pre"], c["post"]) for c in _plain_early):
                _silent_rnt = True
    except Exception:
        _silent_rnt = False
    pre_bodies = []
    post_bodies = []
    if has_combat:
        for b in sec["bodies"]:
            if b["has_rnd"] or WIN_RE.search(b["text"]):
                post_bodies.append(b)
            else:
                pre_bodies.append(b)
    else:
        pre_bodies = sec["bodies"]
    for b in pre_bodies:
        if b.get("ill"):
            # P11-proto: eenk inline image (FW ImageWidget + ENKM .media).
            L.append(f"# IMAGE: {b['ill']}")
            continue
        _btxt = b["text"]
        if _silent_rnt:
            _btxt = strip_rnt_prompt_sentences(_btxt)
            if not _btxt.strip():
                continue
        t = ink_escape_body(_btxt)
        if t:
            L.append(t)
    # P10: signposts as ink-escaped body lines (0 sect-links, graph unchanged).
    for s in sec.get("signposts", []):
        t = ink_escape_body(s)
        if t:
            L.append(chr(42)*2 + "Signpost: " + t + chr(42)*2)
    for c in sec["combats"]:
        t = ink_escape_body(c["disp"])
        if t:
            L.append(chr(42)*2 + t + chr(42)*2)
    for d in sec["dead"]:
        t = ink_escape_body(d)
        if t:
            L.append(t)
    todos = []
    if fl["temp"]:
        todos.append("// TODO(temp-mods)")
    if fl["immune"]:
        todos.append("// TODO(immunity)")
    if fl["meal"]:
        todos.append("// TODO(mech-meal)")
    if fl["nobles_b"]:
        todos.append("// TODO(mech-nobles)")
    if fl["item_b"]:
        todos.append("// TODO(mech-item)")
    if fl["nav_mech"]:
        todos.append("// TODO(nav-mech)")
    if fl["trail"]:
        todos.append("// TODO(trailing)")
    if fl["hand_complex"] or fl["single_cost"]:
        todos.append("// TODO(hand-rnt)")
    if fl["other_single"]:
        todos.append("// TODO(1-link-other)")
    if fl["ev_rounds"]:
        todos.append("// TODO(evade-rounds)")
    if fl["ev_deferred"]:
        todos.append("// TODO(evade-deferred)")
    for t in todos:
        L.append(t)
    diverts = []

    def add_lose_code(n):
        L.append(f"~ gs_end = gs_end - {n}")
        # Loud feedback for every state change (series hard rule);
        # matches the RNT-branch loss line in emit_rnt_branches.
        L.append(f"**You lose {n} END. (END: {{gs_end}})**")
        L.append("~ check_death()")
        L.append("{gs_dead:")
        L.append("    -> game_over")
        L.append("}")

    def add_combat_post(has_evade, ev_tgt):
        L.append("~ check_death()")
        L.append("{gs_dead:")
        L.append("    -> game_over")
        L.append("}")
        L.append("{")
        L.append('- combat_result == "dead":')
        L.append("    -> game_over")
        if has_evade and ev_tgt is not None:
            L.append('- combat_result == "evaded":')
            L.append(f"    -> sect{ev_tgt}")
            diverts.append(ev_tgt)
        L.append("}")

    def emit_post_bodies():
        for b in post_bodies:
            if b.get("ill"):
                L.append(f"# IMAGE: {b['ill']}")
                continue
            _btxt2 = b["text"]
            if _silent_rnt:
                _btxt2 = strip_rnt_prompt_sentences(_btxt2)
                if not _btxt2.strip():
                    continue
            t = ink_escape_body(_btxt2)
            if t:
                L.append(t)

    def emit_seq(combats, allow, rounds_list, imm, ev_tgt):
        for idx, c in enumerate(combats):
            last = idx == len(combats) - 1
            nm = esc_ink_str(c["name"])
            ar = allow
            er = rounds_list[idx] if idx < len(rounds_list) else 0
            L.append(f'-> combat("{nm}", {c["cs"]}, {c["end"]}, {ar}, {er}, {imm}) ->')
            if not last:
                L.append("{")
                L.append('- combat_result == "dead" or gs_dead:')
                L.append("    -> game_over")
                if allow and ev_tgt is not None:
                    L.append('- combat_result == "evaded":')
                    L.append(f"    -> sect{ev_tgt}")
                    diverts.append(ev_tgt)
                L.append("}")

    n = fl["n"]
    choices = sec["choices"]
    combats = sec["combats"]
    imm = 1 if fl["immune_mb"] else 0

    if n == 0:
        if sec["dead"]:
            L.append("-> game_over")
        else:
            # P6: terminal victory cue (generic, no book text).
            # NOTE: bare ** intentional (fix_bold_cond guards before compile).
            L.append("**Press BACK: Save & exit, Rewind, or Restart.**")
            L.append("-> END")
        return L, diverts, todos

    # Book3 P1: zero-link handling (61 fail-leaf, 94 death-leg). Never drop.
    _linked = [c for c in choices if c["target"] is not None]
    _zero = [c for c in choices if c["target"] is None]
    if _zero and not _linked:
        # All-zero terminal (61 fail-leaf). Emit prose + game_over, never END.
        for c in _zero:
            _rpz = ink_escape_body(rnt_prose(c["pre"], c["post"]))
            if _rpz:
                L.append(_rpz)
        # Suppress 1-link-other TODO (fail-leaf fully encoded, not a gap).
        todos = [t for t in todos if "1-link-other" not in t]
        L = [ln for ln in L if "TODO(1-link-other)" not in ln]
        L.append("-> game_over")
        return L, diverts, todos
    if _zero and _linked:
        # Mixed linked + zero-link (94 RNT death-leg). Must be RNT; else fail-loud.
        assert fl["is_rnt"], f"sect{sid} mixed zero-link without RNT prompt"
        # Fall through to RNT generic below (None handled via emit_rnt_branches).

    if fl["hand_complex"]:
        thrs = []
        for c in choices:
            digs = [int(x) for x in re.findall(r"\b(\d)\b", c["pre"])]
            uniq = sorted(set(digs))
            thrs.append(uniq[0] if uniq else 9)
        while len(thrs) < 3:
            thrs.append(9)
        t0, t1, t2 = thrs[0], thrs[1], thrs[2]
        tgts = [c["target"] for c in choices]
        while len(tgts) < 3:
            tgts.append(tgts[-1] if tgts else 1)
        # Silent-boring RNT: hand_complex silent only if all boring
        # (in practice always interesting, keep verbatim + loud).
        _hand_silent = False
        try:
            if choices and all(is_boring_rnt_choice(c["pre"], c["post"]) for c in choices):
                _hand_silent = True
        except Exception:
            _hand_silent = False
        if _hand_silent:
            L.append("// silent hand_complex (boring turn-to, no stakes text)")
        else:
            # Issue #3 follow-up: present 3-roll chain choices verbatim so stakes
            # are visible before auto-rolls (presentation-only, no logic change).
            for c in choices:
                _rh = ink_escape_body(rnt_prose(c["pre"], c["post"]))
                if _rh:
                    L.append(_rh)
        L.append("~ temp roll = roll_rnt()")
        if _hand_silent:
            L.append("// silent RNT (boring turn-to, no stakes text)")
        else:
            L.append("**You pick {roll}.**")
        L.append(f"{{roll >= {t0}:")
        L.append(f"    -> sect{tgts[0]}")
        diverts.append(tgts[0])
        L.append("- else:")
        L.append("    ~ temp roll2 = roll_rnt()")
        if _hand_silent:
            L.append("    // silent RNT (boring turn-to, no stakes text)")
        else:
            L.append("    **You pick {roll2}.**")
        L.append(f"    {{roll2 > {t1}:")
        L.append(f"        -> sect{tgts[1]}")
        diverts.append(tgts[1])
        L.append("    - else:")
        L.append("        ~ temp roll3 = roll_rnt()")
        if _hand_silent:
            L.append("        // silent RNT (boring turn-to, no stakes text)")
        else:
            L.append("        **You pick {roll3}.**")
        L.append(f"        {{roll3 == {t2}:")
        L.append(f"            -> sect{tgts[2]}")
        diverts.append(tgts[2])
        L.append("        - else:")
        L.append("            -> game_over")
        L.append("        }")
        L.append("    }")
        L.append("}")
        return L, diverts, todos

    if fl["single_cost"]:
        tgt = choices[0]["target"]
        # Book3 P1: single_cost with combat (88 venom foe RNT-per-hit). Emit combat first
        # (RNT-per-hit detail deferred to enrich; P1 keeps combat + heal1 + TODO).
        if has_combat:
            emit_seq(combats, 0, [0] * len(combats), imm, None)
            add_combat_post(False, None)
            emit_post_bodies()
        bodies = sec["bodies"]
        rng_bodies = []
        for b in bodies:
            if RANGE_DASH_RE.search(b["text"]):
                m = RANGE_DASH_RE.search(b["text"])
                lo = int(m.group(1))
                hi = int(m.group(2))
                lm = LOSE_N_RE.search(b["text"])
                ln = int(lm.group(2)) if lm else None
                has_pack = bool(BACKPACK_RE.search(b["text"]))
                rng_bodies.append((lo, hi, ln, has_pack))
        _mod_amt, _mod_magic, _mod_todo = rnt_modifier(sec["bodies"])
        emit_rnt_roll(L, _mod_amt, _mod_magic)
        if len(rng_bodies) >= 2:
            # P7: predicate selection by content (pack vs END), not sort
            # position. Byte-identical for Book 1 (158 end-upper, 188
            # pack-lower + end-upper); fail-loud on ambiguous branches.
            _packs = [e for e in rng_bodies if e[3] and e[2] is None]
            _ends = [e for e in rng_bodies if e[2] is not None]
            assert len(_packs) <= 1, f"sect{sid} single_cost ambiguous pack"
            assert len(_ends) <= 1, f"sect{sid} single_cost ambiguous END"
            _pack = _packs[0] if _packs else None
            _end = _ends[0] if _ends else None
            if _pack is not None and _end is not None:
                # 188-style pack vs END; threshold direction from ranges.
                assert _pack[1] < _end[0] or _end[1] < _pack[0], f"sect{sid} single_cost overlap"
                if _pack[1] < _end[0]:
                    L.append(f"{{roll <= {_pack[1]}:")
                    L.append("    // TODO(mech-item)")
                    L.append("- else:")
                    L.append(f"    ~ gs_end = gs_end - {_end[2]}")
                    L.append(f"    **You lose {_end[2]} END. (END: {{gs_end}})**")
                    L.append("    ~ check_death()")
                    L.append("    {gs_dead:")
                    L.append("        -> game_over")
                    L.append("    }")
                    L.append("}")
                else:
                    L.append(f"{{roll >= {_pack[0]}:")
                    L.append("    // TODO(mech-item)")
                    L.append("- else:")
                    L.append(f"    ~ gs_end = gs_end - {_end[2]}")
                    L.append(f"    **You lose {_end[2]} END. (END: {{gs_end}})**")
                    L.append("    ~ check_death()")
                    L.append("    {gs_dead:")
                    L.append("        -> game_over")
                    L.append("    }")
                    L.append("}")
            elif _pack is None and _end is not None:
                # 158-style END-only; upper (roll>=lo) vs lower (roll<=hi).
                if _end[0] == 0:
                    L.append(f"{{roll <= {_end[1]}:")
                else:
                    L.append(f"{{roll >= {_end[0]}:")
                L.append(f"    ~ gs_end = gs_end - {_end[2]}")
                L.append(f"    **You lose {_end[2]} END. (END: {{gs_end}})**")
                L.append("    ~ check_death()")
                L.append("    {gs_dead:")
                L.append("        -> game_over")
                L.append("    }")
                L.append("}")
            elif _pack is not None and _end is None:
                # Pack-only (no END branch in Book 1); gate pack range.
                # TODO-only conditional: inklecate rejects a conditional whose
                # only content is a comment; emit the TODO unwrapped (enrich codes it).
                L.append("// TODO(mech-item)")
            else:
                # TODO-only conditional: see pack-only note above.
                L.append("// TODO(hand-rnt)")
        elif len(rng_bodies) == 1:
            lo, hi, ln, hp = rng_bodies[0]
            if ln is not None:
                L.append(f"{{roll >= {lo}:")
                L.append(f"    ~ gs_end = gs_end - {ln}")
                L.append(f"    **You lose {ln} END. (END: {{gs_end}})**")
                L.append("    ~ check_death()")
                L.append("    {gs_dead:")
                L.append("        -> game_over")
                L.append("    }")
                L.append("}")
        L.append(f"-> sect{tgt}")
        diverts.append(tgt)
        return L, diverts, todos

    # Book2: generalized RNT (N-way incl 5-way 300; +N modifier 12/116;
    # gated+RNT mix 122; game-loop skip 238). For plain 2/3-way 0-9 the
    # emitted Ink matches the old shapes exactly.
    if fl["is_rnt"] and n >= 2 and not fl["hand_complex"]:
        _rnt_valid = []
        _gated_idx = []
        for _i, c in enumerate(choices):
            _d = magic_of(c["full"])
            _r = rnt_range_from_pre(c["pre"])
            if _d is not None and _r is None:
                _gated_idx.append(_i)
                _rnt_valid.append(None)
            else:
                _rnt_valid.append(_r)
        _plain_idx = [i for i in range(n) if i not in _gated_idx]
        _plain_ok = bool(_plain_idx) and all(
            _rnt_valid[i] is not None for i in _plain_idx
        )
        if _gated_idx and _plain_ok and not has_combat:
            # 122-style: discipline bypass first, RNT on the rest.
            # Book3 P1: validate BEFORE emitting (END-mods fall through to generic).
            _mod_amt, _mod_magic, _mod_todo = rnt_modifier(sec["bodies"])
            _pr = [_rnt_valid[i] for i in _plain_idx]
            _pl = []
            for i in _plain_idx:
                _lm = LOSE_N_RE.search(choices[i]["pre"])
                _pl.append(int(_lm.group(2)) if _lm else None)
            _pt = [choices[i]["target"] for i in _plain_idx]
            _items = sorted(zip(_pr, _pl, _pt), key=lambda x: x[0][0])
            _exp = 0
            _ok = True
            for (lo, hi), _, _ in _items:
                if lo != _exp or not (0 <= lo <= hi <= 9 + _mod_amt):
                    _ok = False
                    break
                _exp = hi + 1
            if _exp != 10 + _mod_amt:
                _ok = False
            if _ok:
                # Silent-boring RNT: keep gate prose, silence boring RNT part only.
                try:
                    _plain_boring_g = all(is_boring_rnt_choice(choices[i]["pre"], choices[i]["post"]) for i in _plain_idx)
                except Exception:
                    _plain_boring_g = False
                for _ci, c in enumerate(choices):
                    if _ci in _gated_idx:
                        rp = ink_escape_body(rnt_prose(c["pre"], c["post"]))
                        if rp:
                            L.append(rp)
                    else:
                        if not _plain_boring_g:
                            rp = ink_escape_body(rnt_prose(c["pre"], c["post"]))
                            if rp:
                                L.append(rp)
                if _plain_boring_g:
                    L.append("// silent RNT plain branches (boring turn-to, no stakes text)")
                _g = choices[_gated_idx[0]]
                _gd = magic_of(_g["full"])
                L.append(f"{{{magic_predicate(_gd)}:")
                L.append(f"    -> sect{_g['target']}")
                diverts.append(_g["target"])
                L.append("- else:")
                emit_rnt_roll(L, _mod_amt, _mod_magic, indent="    ", silent=_plain_boring_g)
                emit_rnt_branches(L, diverts, _items, indent="    ")
                L.append("}")
                if _mod_todo and "// TODO(hand-rnt)" not in todos:
                    todos.append("// TODO(hand-rnt)")
                    L.append("// TODO(hand-rnt)")
                return L, diverts, todos
            # else fall through to generic + TODO (155/211/284-class).
        if not _gated_idx and len(_plain_idx) >= 2 and _plain_ok:
            # Book3 P1: validate BEFORE emitting (END-mods/negative fall through).
            _mod_amt, _mod_magic, _mod_todo = rnt_modifier(sec["bodies"])
            ranges = [_rnt_valid[i] for i in _plain_idx]
            loses = []
            for i in _plain_idx:
                m = LOSE_N_RE.search(choices[i]["pre"])
                loses.append(int(m.group(2)) if m else None)
            tgts = [choices[i]["target"] for i in _plain_idx]
            items = sorted(zip(ranges, loses, tgts), key=lambda x: x[0][0])
            _exp = 0
            _ok = True
            for (lo, hi), _, _ in items:
                if lo != _exp or not (0 <= lo <= hi <= 9 + _mod_amt):
                    _ok = False
                    break
                _exp = hi + 1
            if _exp != 10 + _mod_amt:
                _ok = False
            if _ok:
                if has_combat:
                    ev = None
                    allow = 0
                    rlist = [0] * len(combats)
                    emit_seq(combats, allow, rlist, imm, ev)
                    add_combat_post(False, None)
                    emit_post_bodies()
                # Silent-boring RNT: all boring -> silent roll + diverts only.
                try:
                    _plain_boring = all(is_boring_rnt_choice(choices[i]["pre"], choices[i]["post"]) for i in _plain_idx)
                except Exception:
                    _plain_boring = False
                if _plain_boring:
                    L.append("// silent RNT (boring turn-to, no stakes text)")
                else:
                    for c in choices:
                        rp = rnt_prose(c["pre"], c["post"])
                        rp = ink_escape_body(rp)
                        if rp:
                            L.append(rp)
                        lm = LOSE_N_RE.search(c["pre"])
                        if lm:
                            pass
                emit_rnt_roll(L, _mod_amt, _mod_magic, silent=_plain_boring)
                emit_rnt_branches(L, diverts, items)
                if _mod_todo and "// TODO(hand-rnt)" not in todos:
                    todos.append("// TODO(hand-rnt)")
                    L.append("// TODO(hand-rnt)")
                return L, diverts, todos
            # else fall through to generic + TODO (155/211/284-class).
        # 238-style game-loop: RNT prompt but the choices are not RNT
        # branches (no ranges). Fall through to generic choices; flag
        # the loop mechanic for enrich.
        if "// TODO(hand-rnt)" not in todos:
            todos.append("// TODO(hand-rnt)")
            L.append("// TODO(hand-rnt)")

    if has_combat and fl["lose_check"]:
        c0 = choices[0]
        c1 = choices[1]
        if "without losing" in c0["full"].lower():
            win_c = c0
            lose_c = c1
        else:
            win_c = c1
            lose_c = c0
        L.append("~ temp start_end = gs_end")
        emit_seq(combats, 0, [0] * len(combats), imm, None)
        L.append("~ temp lost = 0")
        L.append("{gs_end < start_end:")
        L.append("    ~ lost = 1")
        L.append("}")
        L.append("~ check_death()")
        L.append("{gs_dead:")
        L.append("    -> game_over")
        L.append("}")
        L.append("{")
        L.append('- combat_result == "dead":')
        L.append("    -> game_over")
        L.append("}")
        emit_post_bodies()
        L.append("{lost == 1:")
        L.append(f"    -> sect{lose_c['target']}")
        diverts.append(lose_c["target"])
        L.append("- else:")
        L.append(f"    -> sect{win_c['target']}")
        diverts.append(win_c["target"])
        L.append("}")
        return L, diverts, todos

    if has_combat and fl["rounds_rule"]:
        ev_c = None
        win_c = None
        still_c = None
        for c in choices:
            low = c["full"].lower()
            if "evade" in low:
                ev_c = c
            elif "within" in low and "rounds" in low:
                win_c = c
            elif "still fighting" in low:
                still_c = c
        er = evade_rounds(ev_c["full"]) if ev_c else 0
        emit_seq(combats, 1, [er] * len(combats), imm, ev_c["target"] if ev_c else None)
        L.append("~ check_death()")
        L.append("{gs_dead:")
        L.append("    -> game_over")
        L.append("}")
        L.append("{")
        L.append('- combat_result == "dead":')
        L.append("    -> game_over")
        if ev_c:
            L.append('- combat_result == "evaded":')
            L.append(f"    -> sect{ev_c['target']}")
            diverts.append(ev_c["target"])
        L.append("}")
        emit_post_bodies()
        if win_c and still_c:
            # P1: win-within-N vs still-after-N needs max-rounds; draft as 2 choices for reachability
            labs = []
            for cc in (win_c, still_c):
                lbx = make_label(cc["pre"], cc["post"])
                if not lbx:
                    lbx = "Continue."
                labs.append(lbx)
            if labs[0] == labs[1]:
                labs[1] = labs[1][:-1] + " (2)."
            L.append(format_choice("", labs[0], win_c['target']))
            diverts.append(win_c["target"])
            L.append(format_choice("", labs[1], still_c['target']))
            diverts.append(still_c["target"])
        elif win_c:
            L.append('{combat_result == "win":')
            L.append(f"    -> sect{win_c['target']}")
            diverts.append(win_c["target"])
            L.append("}")
        elif still_c:
            L.append(f"-> sect{still_c['target']}")
            diverts.append(still_c["target"])
        return L, diverts, todos

    if has_combat and n == 3:
        # Book3 P1: special foe flawless + evade (138/263): lose-any-even-evading + flawless + true evade.
        _lose_any = [c for c in choices if "lose any" in c["full"].lower()]
        _flawless = [c for c in choices if "without losing" in c["full"].lower()]
        _true_ev = [c for c in choices if EVADE_RE.search(c["full"]) and "lose any" not in c["full"].lower()]
        if len(_lose_any) == 1 and len(_flawless) == 1 and len(_true_ev) == 1:
            _ev_c = _true_ev[0]
            _lose_c = _lose_any[0]
            _win_c = _flawless[0]
            _er = evade_rounds(_ev_c["full"])
            # Custom sequential combat: EVERY evade checks lost flag (lose-any-even-evading ->66).
            # (emit_seq would emit simple evaded->277 for intermediates, missing the lost check.)
            L.append("~ temp start_end = gs_end")
            for _c in combats:
                _nm = esc_ink_str(_c["name"])
                L.append(f'-> combat("{_nm}", {_c["cs"]}, {_c["end"]}, 1, {_er}, {imm}) ->')
                L.append("{")
                L.append('- combat_result == "dead" or gs_dead:')
                L.append("    -> game_over")
                L.append('- combat_result == "evaded":')
                L.append("    {gs_end < start_end:")
                L.append(f"        -> sect{_lose_c['target']}")
                diverts.append(_lose_c["target"])
                L.append("    - else:")
                L.append(f"        -> sect{_ev_c['target']}")
                diverts.append(_ev_c["target"])
                L.append("    }")
                L.append("}")
            L.append("~ check_death()")
            L.append("{gs_dead:")
            L.append("    -> game_over")
            L.append("}")
            L.append("{")
            L.append('- combat_result == "dead":')
            L.append("    -> game_over")
            L.append("}")
            emit_post_bodies()
            L.append("~ temp lost = 0")
            L.append("{gs_end < start_end:")
            L.append("    ~ lost = 1")
            L.append("}")
            L.append("{lost == 1:")
            L.append(f"    -> sect{_lose_c['target']}")
            diverts.append(_lose_c["target"])
            L.append("- else:")
            L.append(f"    -> sect{_win_c['target']}")
            diverts.append(_win_c["target"])
            L.append("}")
            return L, diverts, todos

    if has_combat and fl["evades"] and n == 2:
        ev_c = fl["evades"][0]
        other = [c for c in choices if c is not ev_c][0]
        er = evade_rounds(ev_c["full"])
        emit_seq(combats, 1, [er] * len(combats), imm, ev_c["target"])
        add_combat_post(True, ev_c["target"])
        emit_post_bodies()
        L.append(f"-> sect{other['target']}")
        diverts.append(other["target"])
        return L, diverts, todos

    if has_combat and n >= 1 and not fl["evades"] and not fl["lose_check"] and not fl["rounds_rule"]:
        if n == 1:
            emit_seq(combats, 0, [0] * len(combats), imm, None)
            add_combat_post(False, None)
            emit_post_bodies()
            L.append(f"-> sect{choices[0]['target']}")
            diverts.append(choices[0]["target"])
            return L, diverts, todos
        emit_seq(combats, 0, [0] * len(combats), imm, None)
        add_combat_post(False, None)
        emit_post_bodies()
        labels = []
        for c in choices:
            lb = make_label(c["pre"], c["post"])
            if not lb:
                lb = "Continue."
            labels.append(lb)
        seen = {}
        for i, lb in enumerate(labels):
            if lb in seen:
                seen[lb] += 1
                labels[i] = lb[:-1] + f" ({seen[lb]})."
            else:
                seen[lb] = 1
        for c, lb in zip(choices, labels):
            d = magic_of(c["full"])
            if d:
                # Book3 P1: negation fallback (36/290 "do not possess/have X" -> not-gated, no softlock).
                _low1 = c["full"].lower()
                if "do not" in _low1 and ("possess" in _low1 or "have" in _low1):
                    L.append(format_choice(f"{{not {magic_predicate(d)}}} ", lb, c['target']))
                else:
                    L.append(format_choice(f"{{{magic_predicate(d)}}} ", lb, c['target']))
            else:
                L.append(format_choice("", lb, c['target']))
            diverts.append(c["target"])
        return L, diverts, todos

    if fl["end_thresh"]:
        for b in sec["bodies"]:
            m = LOSE_N_RE.search(b["text"])
            if m and "meal" not in b["text"].lower():
                add_lose_code(int(m.group(2)))
        c0 = choices[0]
        c1 = choices[1]
        m0 = NUM_RE.search(c0["pre"])
        thr = int(m0.group(0)) if m0 else 10
        first_more = bool(
            re.search(r"or more", c0["full"], flags=re.IGNORECASE)
        )
        if first_more:
            L.append(f"{{gs_end >= {thr}:")
            L.append(f"    -> sect{c0['target']}")
            diverts.append(c0["target"])
            L.append("- else:")
            L.append(f"    -> sect{c1['target']}")
            diverts.append(c1["target"])
            L.append("}")
        else:
            L.append(f"{{gs_end < {thr}:")
            L.append(f"    -> sect{c0['target']}")
            diverts.append(c0["target"])
            L.append("- else:")
            L.append(f"    -> sect{c1['target']}")
            diverts.append(c1["target"])
            L.append("}")
        return L, diverts, todos

    if fl["mandatory"]:
        d = fl["mandatory"]
        L.append(f"{{{magic_predicate(d)}:")
        L.append(f"    -> sect{choices[0]['target']}")
        diverts.append(choices[0]["target"])
        L.append("- else:")
        L.append(f"    -> sect{choices[1]['target']}")
        diverts.append(choices[1]["target"])
        L.append("}")
        return L, diverts, todos

    if n == 1:
        c = choices[0]
        if fl["win_single"]:
            emit_seq(combats, 0, [0] * len(combats), imm, None)
            add_combat_post(False, None)
            L.append(f"-> sect{c['target']}")
            diverts.append(c["target"])
            return L, diverts, todos
        if fl["lose_single"]:
            rp = rnt_prose(c["pre"], c["post"])
            rp = ink_escape_body(rp)
            if rp and rp.lower() not in ("turn to.", "."):
                if len(rp) > 4:
                    L.append(rp)
            m = LOSE_N_RE.search(c["full"])
            if m:
                add_lose_code(int(m.group(2)))
            L.append(f"-> sect{c['target']}")
            diverts.append(c["target"])
            return L, diverts, todos
        if fl["bare_single"]:
            if not fl["is_rnt"]:
                for b in sec["bodies"]:
                    if "meal" in b["text"].lower() and "lose" in b["text"].lower():
                        continue
                    m = LOSE_N_RE.search(b["text"])
                    if m:
                        add_lose_code(int(m.group(2)))
            # P7: also scan choice full for LOSE_N (no-op Book 1, none hit).
            m = LOSE_N_RE.search(c["full"])
            if m:
                add_lose_code(int(m.group(2)))
            L.append(f"-> sect{c['target']}")
            diverts.append(c["target"])
            return L, diverts, todos
        if fl["other_single"]:
            rp = rnt_prose(c["pre"], c["post"])
            rp = ink_escape_body(rp)
            low = rp.lower().strip()
            if rp and low not in ("turn to.", ".", "turn to", ""):
                if len(rp) > 4 and not BARE_RE.match(c["full"]):
                    L.append(rp)
            for b in sec["bodies"]:
                if "meal" in b["text"].lower() and "lose" in b["text"].lower():
                    continue
                m = LOSE_N_RE.search(b["text"])
                if m:
                    add_lose_code(int(m.group(2)))
            # P7: also scan choice full for LOSE_N (no-op Book 1, none hit).
            m = LOSE_N_RE.search(c["full"])
            if m:
                add_lose_code(int(m.group(2)))
            L.append(f"-> sect{c['target']}")
            diverts.append(c["target"])
            return L, diverts, todos
        L.append(f"-> sect{c['target']}")
        diverts.append(c["target"])
        return L, diverts, todos

    for b in sec["bodies"]:
        if "meal" in b["text"].lower() and "lose" in b["text"].lower():
            continue
        m = LOSE_N_RE.search(b["text"])
        if m and not fl["is_rnt"]:
            add_lose_code(int(m.group(2)))
    labels = []
    for c in choices:
        lb = make_label(c["pre"], c["post"])
        if not lb:
            lb = "Continue."
        labels.append(lb)
    seen = {}
    for i, lb in enumerate(labels):
        if lb in seen:
            seen[lb] += 1
            labels[i] = lb[:-1] + f" ({seen[lb]})."
        else:
            seen[lb] = 1
    for c, lb in zip(choices, labels):
        d = magic_of(c["full"])
        cond = ""
        if d:
            # Book3 P1: negation fallback (36/290 "do not possess/have X" -> not-gated, no softlock).
            _low2 = c["full"].lower()
            if "do not" in _low2 and ("possess" in _low2 or "have" in _low2):
                cond = f"{{not {magic_predicate(d)}}} "
            else:
                cond = f"{{{magic_predicate(d)}}} "
        elif fl["nobles_gate"] and c is choices[0] and fl["nobles_thr"] is not None:
            cond = f"{{nobles >= {fl['nobles_thr']}}} "
        L.append(format_choice(cond, lb, c['target']))
        diverts.append(c["target"])
    return L, diverts, todos


# No-wipe guard markers (superset over all books; Book 1's legacy guard only
# checked P2-P6 but Book 1 also has enrich_p9, so the superset is a fix).
GUARD_MARKERS = ("// P1:", "// P2:", "// P3:", "// P4:", "// P5:", "// P5-DONE", "// P6:",
                 "// P7:", "// P8:", "// P9:", "// P10", "// P11",
                 "// P12", "// P13", "// P14")


def extract_title_intro():
    """Parse title.htm frontmatter blurb (shared, stdlib only).

    Returns (h1, h2, paras) or None when title.htm is missing/unparsed.
    Generic: paras before the author-bio paragraph (first para starting
    with the book's configured author name from book.json). Re-verify
    against each book's actual title.htm at scaffold time. No book text
    embedded.
    """
    t_p = SRC / "title.htm"
    if not t_p.exists():
        print(f"WARN: missing {t_p}, skipping intro", file=sys.stderr)
        return None
    try:
        raw = t_p.read_text(encoding="utf-8", errors="replace")
    except Exception as e:
        print(f"WARN: title.htm read failed: {e}, skipping intro", file=sys.stderr)
        return None
    h1 = h2 = ""
    try:
        m1 = re.search(r"<h1[^>]*>(.*?)</h1>", raw, re.DOTALL | re.IGNORECASE)
        m2 = re.search(r"<h2[^>]*>(.*?)</h2>", raw, re.DOTALL | re.IGNORECASE)
        if m1:
            h1 = to_text(m1.group(1))
        if m2:
            h2 = to_text(m2.group(1))
    except Exception:
        h1 = h2 = ""
    try:
        parser = MaintextParser()
        parser.feed(raw)
        texts = []
        for _cls, _html in parser.paras:
            if _cls == "__ill__":
                continue
            if _cls == "__list__":
                _html = ", ".join(_html.split("\x1f"))
            t = to_text(_html)
            if t:
                texts.append(t)
    except Exception as e:
        print(f"WARN: title.htm parse failed: {e}, skipping intro", file=sys.stderr)
        return None
    cut = None
    for i, t in enumerate(texts):
        if BOOK_AUTHOR and t.startswith(BOOK_AUTHOR):
            cut = i
            break
    if cut is None:
        print(f"WARN: no author-bio cut in {t_p}, skipping intro", file=sys.stderr)
        return None
    blurb = [t for t in texts[:cut] if t]
    if not blurb:
        print(f"WARN: empty blurb in {t_p}, skipping intro", file=sys.stderr)
        return None
    if len(blurb) > 5:
        print(f"WARN: blurb {len(blurb)} paras in {t_p}, truncating to 5", file=sys.stderr)
        blurb = blurb[:5]
    return (h1, h2, blurb)


def extract_story_so_far():
    """Parse tssf.htm 'The Story So Far' recap (shared, stdlib only).

    Returns the maintext paras (prose only, no headings) or None when
    tssf.htm is missing/unparsed/empty. Project Aon tssf files are linear
    prose: 0 figures, 0 signposts, 0 section links in books 1-14, so no
    choice/divert handling is needed; figure paras, if ever present, are
    skipped with a WARN (never silently dropped). No book text embedded.
    """
    t_p = SRC / "tssf.htm"
    if not t_p.exists():
        print(f"WARN: missing {t_p}, skipping story-so-far", file=sys.stderr)
        return None
    try:
        raw = t_p.read_text(encoding="utf-8", errors="replace")
        parser = MaintextParser()
        parser.feed(raw)
    except Exception as e:
        print(f"WARN: tssf.htm read failed: {e}, skipping story-so-far", file=sys.stderr)
        return None
    texts = []
    n_ill = 0
    for _cls, _html in parser.paras:
        if _cls == "__ill__":
            n_ill += 1
            continue
        if _cls == "__list__":
            _html = ", ".join(_html.split("\x1f"))
        t = to_text(_html)
        if t:
            texts.append(t)
    if n_ill:
        print(f"WARN: tssf.htm {n_ill} figure(s) skipped in {t_p}", file=sys.stderr)
    if not texts:
        print(f"WARN: empty story-so-far in {t_p}, skipping", file=sys.stderr)
        return None
    # Series hard rule: section numbers are never printed; drop a
    # trailing "turn to Section N" navigation instruction.
    texts[-1] = re.sub(r",?\s+turn to Section \d+\.?\s*$", ".", texts[-1].strip(), flags=re.I)
    return texts


def tssf_pages(paras, limit=1600):
    """Group recap paras into pages (<=limit chars/page, split between
    paras only) so long recaps (B9-B13 ~1400-2300 words) paginate with
    [Continue.] instead of one over-long knot. ~1600 chars stays well
    under the 40-wrapped-line readability ceiling (2400 chars)."""
    pages = []
    cur = []
    cur_len = 0
    for pa in paras:
        n = len(pa) + 1
        if cur and cur_len + n > limit:
            pages.append(cur)
            cur = []
            cur_len = 0
        cur.append(pa)
        cur_len += n
    if cur:
        pages.append(cur)
    return pages


def run_book(book, force):
    configure(book)
    if not SRC.exists():
        print(f"ERROR: missing {SRC}", file=sys.stderr)
        return 1
    # No-wipe guard -- draft overwrites enrich output; require --force if enriched.
    if not force:
        for _fn, _, _ in active_chunks():
            _p = OUT / _fn
            if _p.exists():
                _txt = _p.read_text(encoding="utf-8")
                if any(m in _txt for m in GUARD_MARKERS):
                    _steps = " ".join(s for s in CFG.get("pipeline", []) if s.startswith("enrich_"))
                    print(f"ERROR: {_p.name} contains enrich markers; run {_steps} after draft, or re-run with --force", file=sys.stderr)
                    return 1
    OUT.mkdir(parents=True, exist_ok=True)
    secs = build_sections()
    _want = int(CFG.get("section_count", 350))
    if len(secs) != _want:
        print(f"WARN: sections={len(secs)} want={_want}", file=sys.stderr)
    flags = {}
    knots = {}
    all_divs = []
    for sid in sorted(secs):
        fl = detect_flags(sid, secs[sid])
        flags[sid] = fl
        ink_lines, divs, _ = emit_knot(sid, secs[sid], fl)
        knots[sid] = ink_lines
        all_divs.extend([(sid, d) for d in divs])
    # P6: long-knot pagination survey (no Ink change; QA verification only).
    # Bodies emit as separate lines so no concatenation surprise; long knots
    # with 0 choices (auto-divert) and with choices both keep link graph.
    for sid in sorted(secs):
        body_len = sum(len(b["text"]) for b in secs[sid]["bodies"])
        if body_len > 1200:
            nch = len(secs[sid]["choices"])
            print(f"long-knot sect{sid} body={body_len} choices={nch}")
    for fname, lo, hi in active_chunks():
        p = OUT / fname
        with p.open("w", encoding="utf-8", newline="\n") as f:
            f.write(f"// {fname} — auto-draft chunk {lo}-{hi}\n")
            for sid in range(lo, hi + 1):
                if sid in knots:
                    for ln in knots[sid]:
                        f.write(ln + "\n")
                    f.write("\n")
    # Cover: 480x800 fullscreen for eenky @cover/@thumbnail (gitignored build/).
    # Why: eenky imagePacker only downscales (never upscales) + FW ImageWidget
    # never scales. 247x402 small JPG (EPUB cover.jpg preferred) -> small
    # centered. EPUB cover.jpg is 600x800 -> cover-fit to 480x800 fullscreen.
    # Fallback chain: EPUB cover.jpg -> loose cover_src (the real front
    # cover fetched into Materials by tools/download_materials.py).
    # Interior art is NEVER substituted as the cover.
    try:
        OUT.mkdir(parents=True, exist_ok=True)
        cover_bytes = None
        cover_label = ""
        # Prefer EPUB 600x800 cover.jpg (stdlib zipfile, no dep).
        try:
            import zipfile as _zf
            if COVER_EPUB.exists():
                with _zf.ZipFile(COVER_EPUB) as _z:
                    try:
                        cover_bytes = _z.read("cover.jpg")
                        cover_label = f"{COVER_EPUB}!cover.jpg"
                    except KeyError:
                        pass
        except Exception as e:
            print(f"WARN: EPUB cover extract failed: {e}", file=sys.stderr)
        if cover_bytes is None and COVER_SRC.exists():
            cover_bytes = COVER_SRC.read_bytes()
            cover_label = str(COVER_SRC)
        if cover_bytes is None:
            print(f"WARN: missing cover {COVER_EPUB}!cover.jpg + {COVER_SRC}; run tools/download_materials.py --covers-only", file=sys.stderr)
            # Drop any stale cover from an earlier build so a rebuild
            # without a cover source cannot silently reuse old art.
            (OUT / COVER_NAME).unlink(missing_ok=True)
        else:
            out_p = OUT / COVER_NAME
            try:
                # Cover-fit to 480x800 if PIL available (upscale or downscale).
                from PIL import Image as _Im, ImageEnhance as _Enh
                import io as _io
                _im = _Im.open(_io.BytesIO(cover_bytes)).convert("RGB")
                _tw, _th = 480, 800
                _sw, _sh = _im.size
                _sc = max(_tw / _sw, _th / _sh)
                _nw, _nh = int(round(_sw * _sc)), int(round(_sh * _sc))
                _im = _im.resize((_nw, _nh), _Im.LANCZOS)
                _l, _t = (_nw - _tw) // 2, (_nh - _th) // 2
                _im = _im.crop((_l, _t, _l + _tw, _t + _th))
                _im = _Enh.Contrast(_im).enhance(1.15)
                _im = _Enh.Brightness(_im).enhance(1.03)
                _im.save(out_p, "JPEG", quality=92)
                print(f"cover={cover_label} -> {out_p} 480x800", file=sys.stderr)
            except ImportError:
                out_p.write_bytes(cover_bytes)
                print(f"WARN: PIL missing, copied raw cover (may stay small if <480x800): {cover_label}", file=sys.stderr)
    except Exception as e:
        print(f"WARN: cover copy failed: {e}", file=sys.stderr)
    # P11-proto: copy ill*.png alongside .ink so imagePacker can resolve
    # "# IMAGE: illN.png" (same dir as chunks). 386px source stays 386px
    # (packer downscales only, FW centers). Maps still skipped in v1.
    try:
        ills = sorted(SRC.glob("ill*.png")) + sorted(SRC.glob("small*.png"))
        n_ill = 0
        for ill_p in ills:
            if not ILL_RE.search(ill_p.name):
                continue
            shutil.copy2(ill_p, OUT / ill_p.name)
            n_ill += 1
        print(f"ills+smalls={n_ill} -> {OUT}", file=sys.stderr)
    except Exception as e:
        print(f"WARN: ill copy failed: {e}", file=sys.stderr)
    # Title-page intro (shared): h1/h2 + blurb paras before author bio.
    # Linear, no CHECKPOINT, prose plain, choice **bold** per bold-rule.
    intro = extract_title_intro()
    tssf = extract_story_so_far() if intro is not None else None
    main_p = OUT / MAIN_NAME
    with main_p.open("w", encoding="utf-8", newline="\n") as f:
        # All books auto: opt into upstream firmware auto-checkpoint (FW StoryMetadata
        # FLAG_AUTO_CHECKPOINT bit1; package_media bakes flags from this tag).
        # Future books opt in explicitly.
        if BOOK_ID in ("01", "02", "03", "04"):
            f.write("/*\n  @title %s\n  @author %s\n  @cover %s\n  @thumbnail %s\n  @autocheckpoint\n*/\n" % (BOOK_TITLE, BOOK_AUTHOR, COVER_NAME, COVER_NAME))
        else:
            f.write("/*\n  @title %s\n  @author %s\n  @cover %s\n  @thumbnail %s\n*/\n" % (BOOK_TITLE, BOOK_AUTHOR, COVER_NAME, COVER_NAME))
        f.write("// Auto-draft full book — local only\n")
        for _inc in INCLUDES:
            f.write("INCLUDE %s\n" % _inc)
        for fname, _, _ in active_chunks():
            f.write(f"INCLUDE {fname}\n")
        if intro is None:
            f.write("\n-> start\n\n")
            f.write("=== start ===\n")
            f.write("-> new_character ->\n")
            f.write("-> sect1\n")
        else:
            _h1, _h2, _paras = intro
            f.write("\n-> book_intro\n\n")
            f.write("=== book_intro ===\n")
            # Grey Star title pages carry no <h1>; fall back to the
            # book.json title so the first-page bold title prints.
            _title = _h1 or BOOK_TITLE
            if _title:
                # Design rule: first-page book title is bold so it stands
                # out (headings are not prose; bold rule exempts them).
                # Line-start ** needs the {""} guard (fix_bold_cond only
                # scans chunks/toolkit, not this main file).
                f.write(chr(123) + chr(34) * 2 + chr(125) + "**" + ink_escape_body(_title) + "**\n")
            if _h2:
                f.write(ink_escape_body(_h2) + "\n")
            if _title or _h2:
                f.write("\n")
            for _pa in _paras:
                f.write(ink_escape_body(_pa) + "\n\n")
            # Design rule: The Story So Far sits after the intro blurb and
            # before character creation (start -> wizard -> sect1).
            _pages = tssf_pages(tssf) if tssf else []
            if _pages:
                # Not a choice to press: divert straight in (intro +
                # TSSF page 1 stays <40 wrapped lines); the only choices
                # here are [Continue.] page-turns and [Begin your journey.].
                f.write("-> story_so_far\n\n")
                for _i, _page in enumerate(_pages):
                    _name = "story_so_far" if _i == 0 else "story_so_far_%d" % (_i + 1)
                    f.write("=== %s ===\n" % _name)
                    if _i == 0:
                        f.write(chr(123) + chr(34) * 2 + chr(125) + "**The Story So Far**\n\n")
                    for _pa in _page:
                        f.write(ink_escape_body(_pa) + "\n\n")
                    if _i + 1 < len(_pages):
                        # <br> = newline in eenk: without it the choice
                        # output glues onto the next page's first paragraph.
                        f.write("+ [Continue.] **Continue.**<br> -> story_so_far_%d\n\n" % (_i + 2))
                    else:
                        f.write("+ [Begin your journey.] **Begin your journey.**<br> -> start\n\n")
            else:
                f.write("+ [Begin your journey.] **Begin your journey.**<br> -> start\n\n")
            f.write("=== start ===\n")
            f.write("-> new_character ->\n")
            f.write("-> sect1\n")
        # Terminal stub for the -> game_over diverts emitted throughout
        # the chunks (no knot defined one; 110 missing-target errors).
        # Phase 4/5 may replace this with a richer death flow.
        f.write("\n=== game_over ===\n-> END\n")
    n_div = len(all_divs)
    print(f"sections={len(secs)} diverts={n_div} out={OUT}")
    return 0


def main(argv=None):
    """CLI: --book 01|02|03|04 (repeatable) or --all, with --force."""
    ap = argparse.ArgumentParser(description="Full-book auto-draft (shared).")
    ap.add_argument("--book", action="append", choices=list(BOOKS), default=[],
                    help="book number (repeatable)")
    ap.add_argument("--all", action="store_true", help="all books")
    ap.add_argument("--force", action="store_true",
                    help="overwrite enriched chunks (draft wipes enrich markers)")
    args = ap.parse_args(argv)
    books = list(BOOKS) if args.all else args.book
    if not books:
        ap.error("need --book NN and/or --all")
    for b in books:
        rc = run_book(b, args.force)
        if rc:
            return rc
    return 0


if __name__ == "__main__":
    sys.exit(main())
