#!/usr/bin/env python3
"""P0 ingest for Grey Star Books 1-4 (structural metadata only) -- shared Wave 2B.

Parses sect*.htm files WITHOUT copying prose. Outputs (per book):
  sections.tsv   id, filename, num_links, has_illustration
  link_graph.tsv from, to, anchor (truncated to 8 words max)
  signals.tsv    id + 0/1 per mechanic signal
  summary.md     totals, fan-out histogram, unresolved, orphans, top signals

Prose-free by design: only section IDs, link targets, keyword presence flags.
Stdlib only. Idempotent: overwrites outputs on each run.

Per-book differences (materials path, SIGNALS keyword lists, word-boundary
signal set, summary title/note) come from bookXX/book.json (data only).
Shared logic == Book 3 implementation (superset: substring mode except the
configured word-boundary set; Books 1/2 configure an empty set so their
outputs reproduce the legacy substring-only behaviour byte-identical).

Usage:
    python tools/ingest.py --book 01|02|03|04   (from the repo root)
    python tools/ingest.py --all
"""
import argparse
import html
import json
import os
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

GS_ROOT = Path(__file__).resolve().parent.parent
BOOKS = ("01", "02", "03", "04")

SECT_RE = re.compile(r"sect(\d+)\.htm$", re.IGNORECASE)
ILLUST_RE = re.compile(r"^(ill|small)\d+\.png$", re.IGNORECASE)


def load_book(book):
    with (GS_ROOT / ("book" + book) / "book.json").open(encoding="utf-8") as f:
        return json.load(f)


def resolve_materials(book_dir):
    env = os.environ.get("GREYSTAR_MATERIALS")
    if env:
        return Path(env)
    # Raw materials live outside this repo; there is no in-repo default.
    raise SystemExit("GREYSTAR_MATERIALS is not set (see TOOLCHAIN.md)")


class SectParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []  # (href, anchor_text)
        self._cur_href = None
        self._cur_text = []
        self.images = []  # img src values
        self.text_parts = []
        self._in_script_style = 0

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        if t in ("script", "style"):
            self._in_script_style += 1
            return
        if t == "a":
            href = dict(attrs).get("href", "")
            self._cur_href = href
            self._cur_text = []
        elif t == "img":
            src = dict(attrs).get("src", "")
            if src:
                self.images.append(src.split("/")[-1])

    def handle_endtag(self, tag):
        t = tag.lower()
        if t in ("script", "style"):
            self._in_script_style = max(0, self._in_script_style - 1)
            return
        if t == "a" and self._cur_href is not None:
            self.links.append((self._cur_href, "".join(self._cur_text)))
            self._cur_href = None
            self._cur_text = []

    def handle_data(self, data):
        if self._in_script_style:
            return
        self.text_parts.append(data)
        if self._cur_href is not None:
            self._cur_text.append(data)


def trunc8(s):
    words = " ".join(s.split()).split(" ")
    words = [w for w in words if w]
    return " ".join(words[:8])


def local_sect_id(href, src_resolved):
    """Sect id for href iff its path stays inside this book's source dir.

    Cross-book hrefs (e.g. sect335 -> ../../lw/02fotw/sect79.htm in B07)
    basename-collided to a local sect before this guard; they are
    cross-references, not local diverts (draft maintext already excludes
    them). Absolute/URL hrefs likewise return None. (B07 xbook-335
    deferred Dec 1-02, closed Dec 11; census B1-B25: 14 such hrefs in
    B07/B10/B15/B16/B17/B19/B20, all footnote-area cross-refs.)
    """
    raw = href.split("#")[0].split("?")[0]
    if not raw or "://" in raw or raw.startswith("/"):
        return None
    tm = SECT_RE.match(raw.split("/")[-1])
    if not tm:
        return None
    try:
        (src_resolved / raw).resolve().relative_to(src_resolved)
    except ValueError:
        return None
    return int(tm.group(1))


def run_book(book):
    cfg = load_book(book)
    book_dir = GS_ROOT / ("book" + book)
    materials = resolve_materials(book_dir)
    src = materials / cfg["materials_dir"] / cfg["source_subdir"]
    src_resolved = src.resolve()
    out = book_dir / "ingest_output"
    signals = [(s["name"], list(s["keywords"])) for s in cfg["signals"]]
    wb = set(s["name"] for s in cfg["signals"] if s.get("word_boundary"))
    sig_res = {
        n: [re.compile(r"\b" + re.escape(k) + r"\b") for k in kws]
        for n, kws in signals if n in wb
    }
    title = cfg.get("summary_title", "Book " + str(int(book)))
    note = cfg.get("signal_method_note")

    out.mkdir(parents=True, exist_ok=True)
    sect_files = sorted(src.glob("sect*.htm"),
                        key=lambda p: int(SECT_RE.search(p.name).group(1)))
    if not sect_files:
        print("ERROR: no sect*.htm in " + str(src), file=sys.stderr)
        return 1

    sections = {}   # id -> dict
    edges = []      # (from, to, anchor)
    for path in sect_files:
        m = SECT_RE.search(path.name)
        sid = int(m.group(1))
        raw = path.read_text(encoding="utf-8", errors="replace")
        p = SectParser()
        p.feed(raw)
        text = html.unescape(" ".join(" ".join(p.text_parts).split())).lower()
        out_links = []
        for href, anchor in p.links:
            tid = local_sect_id(href, src_resolved)
            if tid is not None:
                out_links.append(tid)
                edges.append((sid, tid, trunc8(anchor)))
        has_illust = 1 if any(ILLUST_RE.match(s) for s in p.images) else 0
        flags = {}
        for name, keywords in signals:
            if name in wb:
                flags[name] = 1 if any(rx.search(text) for rx in sig_res[name]) else 0
            else:
                flags[name] = 1 if any(k in text for k in keywords) else 0
        sections[sid] = {"file": path.name, "links": out_links,
                         "illust": has_illust, "flags": flags}

    ids = set(sections)
    incoming = {sid: 0 for sid in ids}
    for _, to, _ in edges:
        if to in incoming:
            incoming[to] += 1
    unresolved = sorted({(a, b) for a, b, _ in edges if b not in ids})
    terminals = sorted(s for s in ids if not sections[s]["links"])

    # Start pointer: first sect link found in title.htm (fallback: sect1).
    start = 1
    title_path = src / "title.htm"
    if title_path.exists():
        tp = SectParser()
        tp.feed(title_path.read_text(encoding="utf-8", errors="replace"))
        for href, _ in tp.links:
            tid = local_sect_id(href, src_resolved)
            if tid is not None:
                start = tid
                break

    death_or_terminal = {s for s in ids
                         if sections[s]["flags"]["death"] or not sections[s]["links"]}
    orphans_raw = sorted(s for s in ids if incoming[s] == 0)
    orphans = sorted(s for s in orphans_raw
                     if s != start and s not in death_or_terminal)

    support = sorted(p.name for p in src.glob("*.htm") if not SECT_RE.match(p.name))

    # --- Write outputs ---
    with (out / "sections.tsv").open("w", encoding="utf-8", newline="\n") as f:
        f.write("id\tfilename\tnum_links\thas_illustration\n")
        for sid in sorted(ids):
            s = sections[sid]
            f.write(str(sid) + "\t" + s["file"] + "\t" + str(len(s["links"])) + "\t" + str(s["illust"]) + "\n")

    with (out / "link_graph.tsv").open("w", encoding="utf-8", newline="\n") as f:
        f.write("from\tto\tanchor\n")
        for a, b, anc in sorted(edges):
            anc = anc.replace("\t", " ").replace("\n", " ")
            f.write(str(a) + "\t" + str(b) + "\t" + anc + "\n")

    with (out / "signals.tsv").open("w", encoding="utf-8", newline="\n") as f:
        f.write("id\t" + "\t".join(n for n, _ in signals) + "\n")
        for sid in sorted(ids):
            f.write(str(sid) + "\t" +
                    "\t".join(str(sections[sid]["flags"][n]) for n, _ in signals) + "\n")

    # Fan-out histogram.
    fan = {}
    for sid in ids:
        fan[len(sections[sid]["links"])] = fan.get(len(sections[sid]["links"]), 0) + 1
    sig_counts = {n: sum(sections[s]["flags"][n] for s in ids) for n, _ in signals}
    sig_ids = {n: sorted(s for s in ids if sections[s]["flags"][n]) for n, _ in signals}

    with (out / "summary.md").open("w", encoding="utf-8", newline="\n") as f:
        f.write("# " + title + " ingest summary (structural metadata, no prose)\n\n")
        f.write("- sections parsed: " + str(len(ids)) + " (ids " + str(min(ids)) + "-" + str(max(ids)) + ")\n")
        f.write("- total sect->sect edges: " + str(len(edges)) + "\n")
        f.write("- start pointer (title.htm): sect" + str(start) + ".htm\n")
        f.write("- terminal sections (0 outgoing): " + str(len(terminals)) + ": "
                + ", ".join(map(str, terminals)) + "\n")
        f.write("- unresolved targets: " + str(len(unresolved)))
        f.write((": " + ", ".join(str(a) + "->" + str(b) for a, b in unresolved)) if unresolved else " (none)")
        f.write("\n")
        f.write("- orphans (raw, 0 incoming): " + str(len(orphans_raw)) + ": "
                + (", ".join(map(str, orphans_raw)) or "none") + "\n")
        f.write("- orphans excl. start/death/terminal: " + str(len(orphans)) + ": "
                + (", ".join(map(str, orphans)) or "none") + "\n")
        if note:
            f.write("- non-sect support files (" + str(len(support)) + "): " + ", ".join(support) + "\n")
            f.write("- signal method: " + note + "\n\n")
        else:
            f.write("- non-sect support files (" + str(len(support)) + "): " + ", ".join(support) + "\n\n")
        f.write("## Fan-out histogram (num_links -> section count)\n\n")
        for k in sorted(fan):
            f.write("- " + str(k) + ": " + str(fan[k]) + "\n")
        f.write("\n## Signal counts\n\n")
        for n, _ in signals:
            f.write("- " + n + ": " + str(sig_counts[n]) + "\n")
        f.write("\n## Signal section-ID lists\n\n")
        for n, _ in signals:
            f.write("- " + n + " (" + str(sig_counts[n]) + "): " + ", ".join(map(str, sig_ids[n])) + "\n")

    print("parsed=" + str(len(ids)) + " edges=" + str(len(edges)) + " unresolved=" + str(len(unresolved)) + " "
          + "orphans_raw=" + str(len(orphans_raw)) + " orphans_filtered=" + str(len(orphans)) + " "
          + "start=sect" + str(start) + ".htm out=" + str(out))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="P0 ingest (shared).")
    ap.add_argument("--book", action="append", choices=list(BOOKS), default=[],
                    help="book number (repeatable)")
    ap.add_argument("--all", action="store_true", help="all books")
    args = ap.parse_args(argv)
    books = list(BOOKS) if args.all else args.book
    if not books:
        ap.error("need --book NN and/or --all")
    for b in books:
        rc = run_book(b)
        if rc:
            return rc
    return 0


if __name__ == "__main__":
    sys.exit(main())
