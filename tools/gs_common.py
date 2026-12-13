#!/usr/bin/env python3
"""Shared harness for the Grey Star enrich/patch pipeline (Wave 2A).

Stdlib only. Single implementation of the chunk/knot loading, knot-span
splitting, idempotent replace-once, marker checks, divert maps and
utf-8 read/write helpers previously copy-pasted into every
``bookXX/tools/enrich_p*.py`` and ``bookXX/tools/p*_toolkit_patch.py``.

Conventions (match the legacy per-book harness behaviour exactly):
- Text files are utf-8 with ``newline="\\n"`` on write (callers that
  historically omitted ``newline`` pass ``newline=None`` explicitly).
- All writes are atomic (temp file in the same directory + os.replace)
  so an interrupted enrich never leaves a half-written chunk.
- ``replace_once`` prints ``ERROR: <label> anchor found Nx (want 1x)``
  to stderr and returns None when the anchor count != 1 (legacy style).

Path layout (book-dir-centric; Wave 3 moves crt/toolkit into engine/
by changing :func:`book_paths` only)::

    Grey Star the Wizard/
      tools/gs_common.py   <- this module
      book01|02|03/
        toolkit.ink  crt.ink
        build/full/sections_*.ink

Per-book scripts bootstrap with::

    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
    from gs_common import split_knots, load_chunks, ...
"""

import json
import os
import re
import tempfile
from pathlib import Path
from types import SimpleNamespace

# Chunk files (Books 1-4 default) making up build/full/sections.
# Book 5+ uses 4 chunks from book.json (see chunk_names_from_ranges);
# book_paths() reads per-book config, DEFAULT stays for B1-4 parity.
DEFAULT_CHUNKS = [
    "sections_001_120.ink",
    "sections_121_240.ink",
    "sections_241_350.ink",
]


def chunk_names_from_ranges(ranges):
    """Derive chunk filenames from book.json ``chunks`` [[lo,hi],...]."""
    return [f"sections_{lo:03d}_{hi:03d}.ink" for lo, hi in ranges]

# Knot header lines: === sect123 === (trailing whitespace tolerated).
KNOT_RE = re.compile(r"^=== sect(\d+) ===\s*$", re.M)

# Divert target: -> sect123 (whitespace after -> tolerated).
DIVERT_RE = re.compile(r"->\s*sect(\d+)")


def strip_ink_comment(line):
    """Return ``line`` cut at the first ``//`` (Ink has no block comments).

    Divert scans must use this: enrich markers like
    ``// P5: danger suffix (->sect267 death)`` contain phantom diverts.
    (Mirror: tools/qa/_common.py carries the same helper for QA scans.)
    """
    i = line.find("//")
    return line[:i] if i >= 0 else line


def book_paths(book_dir):
    """Return path bundle for one book directory.

    Args:
        book_dir: path to ``book01``/``book02``/...

    Returns:
        SimpleNamespace(root, full, toolkit, crt, chunks, engine,
        engine_toolkit, engine_crt, rules) where ``full`` is
        ``<book>/build/full`` and ``chunks`` is derived from
        ``book.json`` ``chunks`` (DEFAULT_CHUNKS fallback for B1-4 parity).
        Wave 3: ``toolkit``/``crt`` point at the shared ``engine/`` files
        (gen_crt writes engine/crt.ink); ``rules`` is the per-book
        ``bookXX/rules.ink``. Per-book ``toolkit.ink``/``crt.ink`` deleted.
    """
    root = Path(book_dir)
    engine = root.parent / "engine"
    chunks = list(DEFAULT_CHUNKS)
    try:
        bj = root / "book.json"
        if bj.exists():
            cfg = json.loads(bj.read_text(encoding="utf-8"))
            rng = cfg.get("chunks")
            if rng:
                chunks = chunk_names_from_ranges(rng)
    except Exception:
        pass
    return SimpleNamespace(
        root=root,
        full=root / "build" / "full",
        toolkit=engine / "toolkit.ink",
        crt=engine / "crt.ink",
        engine=engine,
        engine_toolkit=engine / "toolkit.ink",
        engine_crt=engine / "crt.ink",
        rules=root / "rules.ink",
        chunks=chunks,
    )


def split_knots(text):
    """Split chunk text into (header, [(sid, start, end)]) knot spans.

    Most-used legacy shape: ``head`` is the text before the first knot
    (file comment), ``spans`` covers every ``=== sectN ===`` knot to the
    next knot header (or EOF). Offsets are absolute in ``text``.
    """
    marks = [(int(m.group(1)), m.start()) for m in KNOT_RE.finditer(text)]
    spans = []
    for i, (sid, s) in enumerate(marks):
        e = marks[i + 1][1] if i + 1 < len(marks) else len(text)
        spans.append((sid, s, e))
    head = text[:marks[0][1]] if marks else text
    return head, spans


def knot_spans(text):
    """Split chunk text into [(sid, start, end)] spans (no header).

    Same spans as :func:`split_knots` for callers that only iterate knots
    (legacy spans-only ``split_knots`` variants in book02 p9-p13 etc).
    """
    _, spans = split_knots(text)
    return spans


def read_text(path):
    """Read a utf-8 text file. Legacy shape: ``Path.read_text(utf-8)``."""
    return Path(path).read_text(encoding="utf-8")


def write_text(path, text, newline="\n"):
    """Atomically write utf-8 ``text`` (temp file + os.replace).

    Args:
        newline: passed to the writer; ``"\\n"`` (legacy default) or
            None to preserve the two legacy scripts that omitted it.
    """
    path = Path(path)
    fd, tmp = tempfile.mkstemp(
        dir=str(path.parent), prefix=path.name + ".", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline=newline) as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def missing_chunks(full_dir, chunks=DEFAULT_CHUNKS):
    """Return [paths...] of chunk files absent under ``full_dir``."""
    full_dir = Path(full_dir)
    return [full_dir / fn for fn in chunks if not (full_dir / fn).exists()]


def load_chunks(full_dir, chunks=DEFAULT_CHUNKS):
    """Return {chunk_name: text} for all chunks (utf-8 read)."""
    full_dir = Path(full_dir)
    return {fn: read_text(full_dir / fn) for fn in chunks}


def save_chunks(full_dir, data, newline="\n"):
    """Atomically write every {chunk_name: text} entry (utf-8)."""
    full_dir = Path(full_dir)
    for fn, text in data.items():
        write_text(full_dir / fn, text, newline=newline)


def load_knot_tables(full_dir, chunks=DEFAULT_CHUNKS):
    """Return {fname: (head, spans, {sid: knot_text})} for all chunks."""
    data = {}
    for fname in chunks:
        text = read_text(Path(full_dir) / fname)
        head, spans = split_knots(text)
        knots = {sid: text[s:e] for sid, s, e in spans}
        data[fname] = (head, spans, knots)
    return data


def save_knot_table(full_dir, fname, head, spans, knots, newline="\n"):
    """Atomically rewrite one chunk from head + spans + knot dict."""
    out = [head]
    for sid, _s, _e in spans:
        out.append(knots[sid])
    write_text(Path(full_dir) / fname, "".join(out), newline=newline)


def get_knot_span(data, chunks, sid):
    """Return (chunk_name, start, end) for section ``sid``.

    ``data`` is the {chunk_name: text} mapping from :func:`load_chunks`.
    Returns (None, None, None) when the section is absent (legacy).
    """
    for fn in chunks:
        _, spans = split_knots(data[fn])
        for s, a, b in spans:
            if s == sid:
                return fn, a, b
    return None, None, None


def get_knot_text(data, chunks, sid):
    """Return (chunk_name, knot_text) for ``sid``; (None, None) if absent."""
    fn, a, b = get_knot_span(data, chunks, sid)
    if fn is None:
        return None, None
    return fn, data[fn][a:b]


def replace_knot(data, chunks, sid, new_knot):
    """Splice ``new_knot`` over section ``sid`` in ``data`` (in place).

    Returns True on success, False when the section is absent (legacy
    book02 enrich_p9 helper shape).
    """
    fn, a, b = get_knot_span(data, chunks, sid)
    if fn is None:
        return False
    data[fn] = data[fn][:a] + new_knot + data[fn][b:]
    return True


def inbound_map(data, chunks=DEFAULT_CHUNKS):
    """Return {target_sid: [source_sids...]} divert map over ``data``."""
    inbound = {}
    for fn in chunks:
        _, spans = split_knots(data[fn])
        for sid, s, e in spans:
            knot = data[fn][s:e]
            for ln in knot.splitlines():
                for m in DIVERT_RE.finditer(strip_ink_comment(ln)):
                    inbound.setdefault(int(m.group(1)), []).append(sid)
    return inbound


def inbound_map_files(full_dir, chunks=DEFAULT_CHUNKS):
    """Return the divert map read fresh from chunk files on disk."""
    return inbound_map(load_chunks(full_dir, chunks), chunks)


def assert_single_inbound(inbound, target, expect_src, errors):
    """Append an error unless ``target`` is reached only from ``expect_src``.

    ``inbound`` is a map from :func:`inbound_map` / :func:`inbound_map_files`
    (callers snapshot it once, replacing the legacy recompute-per-assert).
    """
    srcs = sorted(set(inbound.get(target, [])))
    if srcs != [expect_src]:
        errors.append(
            f"sect{target} single-inbound want [{expect_src}] got {srcs}"
        )


def assert_multi_inbound(inbound, target, errors):
    """Append an error unless ``target`` has 2+ distinct inbound sources."""
    srcs = sorted(set(inbound.get(target, [])))
    if len(srcs) < 2:
        errors.append(f"sect{target} multi-inbound want 2+ got {srcs}")


def replace_once(text, old, new, label):
    """Replace exactly one occurrence of ``old`` with ``new``.

    Returns the new text, or None (after printing the legacy
    ``ERROR: <label> anchor found Nx (want 1x)`` to stderr) when the
    anchor count != 1.
    """
    import sys

    n = text.count(old)
    if n != 1:
        print(f"ERROR: {label} anchor found {n}x (want 1x)", file=sys.stderr)
        return None
    return text.replace(old, new, 1)


def has_marker(text, marker):
    """Return True when idempotency ``marker`` is already present."""
    return marker in text
