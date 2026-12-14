#!/usr/bin/env python3
"""Build .media sidecar + 128B .bin header + optional .eenk ZIP — Python port of eenky packaging.

Replicates eenky 0.2.5 ``main-process/imagePacker.js`` (``packImages`` +
``processImage``), the 128B ``StoryMetadata`` header prepend from
``main-process/eenkCompiler.js``, and the ZIP writer from
``main-process/eenkPackage.js`` — so ``tools/build.py`` can produce
device-ready ``.bin`` + ``.media`` (+ ``.eenk``) without opening the eenky GUI.

Format recap (must stay in sync with eenky + FW ``ImageWidget``):
    .media = "ENKM" + u32LE count + count * 20B entries
             (hash u32LE, offset u32LE, size u32LE, w u32LE, h u32LE)
             + concatenated 1-bit blobs (1=white, 0=black, MSB leftmost,
               rows padded to whole bytes; width padded up to a multiple of 8).
    hashes = FNV-1a 32 of the IMAGE path string as it appears in the
             compiled JSON (``ill1.png`` etc.), ``@cover`` and ``@thumbnail``.
    images = Floyd-Steinberg dithered greyscale; regular images fit inside
             440x760 (downscale only), cover cover-fits 480x800, thumbnail
             cover-fits 152x152 (eenky code value; docs say 156 but pack 152).
    .bin   = 128B eenk header (title/author/flags bit0=has_media bit1=auto_checkpoint) + raw inkcpp.
    .eenk  = standard ZIP (``.bin`` + ``.media``) readable after rename to .zip.

Usage:
    python tools/package_media.py --book 01 [--cover PATH] [--thumbnail PATH]
                                  [--with-eenk] [--output-dir DIR]
    python tools/package_media.py --all [--with-eenk]

    python tools/package_media.py --book 01 --header-only
    (stamp title header only; run automatically by tools/build.py after
    every inkcpp_cl compile so plain rebuilds keep correct titles)

    --cover PATH      optional cover image override (JPG/PNG, any size).
                      Implies a media build. Without it, the cover is read
                      from the ``@cover`` tag in ``bookNN_full.ink`` (written
                      by draft.py, usually ``cover.jpg`` in build/full/).
    --thumbnail PATH  optional thumbnail override. Without it, ``@thumbnail``
                      from the .ink header, else the cover file is reused
                      (same fallback as eenky).
    --with-eenk       also write ``bookNN_full.eenk`` ZIP (.bin + .media).
    --output-dir DIR  write .media/.eenk beside the .bin here instead of
                      build/full/ (default: build/full/). The .bin header is
                      still updated in place in build/full/.
    --check           dry run: report what would be packed, write nothing
                      (.bin-free); exit 1 if any local inline IMAGE is missing.

Requires Pillow (``pip install -r requirements.txt``). Inline ``# IMAGE:``
paths come from the compiled ``.json`` (same regex as eenky); URLs
(http/https) are rejected with a clear error (eenky downloads them, this
script does not — keep images local for reproducible builds).
"""

import argparse
import json
import os
import re
import struct
import sys
import time
import zipfile
from pathlib import Path

GS_ROOT = Path(__file__).resolve().parent.parent
BOOKS = ("01", "02", "03", "04")

# Device story cache limit (~3.375MB): a packaged .bin (128B header
# included) must never exceed this (review round (k)).
MAX_BIN_BYTES = 3375000


def _source_date_epoch():
    """$SOURCE_DATE_EPOCH as int, or None (unset/invalid).

    Review round 2: an invalid value used to fall back to the wall
    clock silently, losing byte-identical rebuilds without a word;
    warn on stderr instead (still non-fatal, eenky parity)."""
    _sde = os.environ.get("SOURCE_DATE_EPOCH", "").strip()
    if not _sde:
        return None
    try:
        return int(_sde)
    except ValueError:
        print("WARN: SOURCE_DATE_EPOCH %r is not an integer; ignoring it"
              % _sde, file=sys.stderr)
        return None


def _bin_payload_len(bin_path):
    """Packaged .bin size without writing: raw size, or raw+128 when
    the 128B eenk header is not already present (mirrors
    update_bin_header). None when the file cannot be sized."""
    try:
        raw = bin_path.read_bytes()[:8]
        size = bin_path.stat().st_size
    except OSError:
        return None
    if len(raw) >= 8 and struct.unpack_from("<I", raw, 0)[0] == EENK_MAGIC \
            and struct.unpack_from("<H", raw, 4)[0] == 1:
        return size
    return size + 128


def _bin_size_error(bin_path):
    """Error string when the packaged .bin would exceed the device
    cache limit (review round 2: enforceable on --check and before
    any .media is written), else None."""
    n = _bin_payload_len(bin_path)
    if n is None or n <= MAX_BIN_BYTES:
        return None
    return ("packaged .bin is %d bytes, over the %d-byte device cache "
            "limit (%s)" % (n, MAX_BIN_BYTES, bin_path))

# eenky imagePacker.js processImage() defaults.
REGULAR_MAX_W, REGULAR_MAX_H = 440, 760
COVER_W, COVER_H = 480, 800
THUMB_W, THUMB_H = 152, 152

# Same regex as eenky: tags appear in JSON as "^IMAGE: path" or "IMAGE: path".
IMAGE_RE = re.compile(r'"\^?IMAGE:\s*([^"\\]+)"', re.IGNORECASE)
META_RE = {
    "title": re.compile(r"@title(?::|\s)\s*([^\n\r*]+)", re.IGNORECASE),
    "author": re.compile(r"@author(?::|\s)\s*([^\n\r*]+)", re.IGNORECASE),
    "font": re.compile(r"@font(?::|\s)\s*([^\n\r*]+)", re.IGNORECASE),
    "cover": re.compile(r"@cover(?::|\s)\s*([^\n\r*]+)", re.IGNORECASE),
    "thumbnail": re.compile(r"@thumbnail(?::|\s)\s*([^\n\r*]+)", re.IGNORECASE),
}

# Bare opt-in tag (no value, eenky/WritingForEenk parity): @autocheckpoint.
AUTOCHECKPOINT_RE = re.compile(r"@autocheckpoint\b", re.IGNORECASE)
FONT_SUFFIX_RE = re.compile(
    r"-(regular|regula|bold|italic|bolditalic|medium)$", re.IGNORECASE)
EENK_MAGIC = 0x6B6E6565  # "eenk" little-endian


def fnv1a_32(s):
    """FNV-1a 32 over the string (ASCII paths: identical to eenky JS + FW)."""
    h = 2166136261
    for ch in s:
        h ^= ord(ch) & 0xFF
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def load_book(book):
    with (GS_ROOT / ("book" + book) / "book.json").open(encoding="utf-8") as f:
        return json.load(f)


def parse_ink_meta(ink_path):
    """Read @title/@author/@font/@cover/@thumbnail + @autocheckpoint bool."""
    text = ink_path.read_text(encoding="utf-8")[:4000]
    out = {}
    for key, rx in META_RE.items():
        m = rx.search(text)
        out[key] = m.group(1).strip() if m else ""
    out["autocheckpoint"] = bool(AUTOCHECKPOINT_RE.search(text))
    return out


def scan_json_images(json_path):
    """Ordered unique IMAGE paths from compiled JSON (eenky insertion order)."""
    content = json_path.read_text(encoding="utf-8")
    seen = {}
    for m in IMAGE_RE.finditer(content):
        p = m.group(1).strip()
        if p and p not in seen:
            seen[p] = True
    return list(seen)


def process_image(src_path, max_w, max_h, cover):
    """Dither one image to 1-bit blob. Returns (bytes, width_padded, height).

    Mirrors eenky processImage(): downscale-only, cover-fit vs fit-inside,
    greyscale + Floyd-Steinberg, MSB-first 1=white/0=black, width padded to 8.
    """
    from PIL import Image
    im = Image.open(src_path).convert("RGB")
    sw, sh = im.size
    if sw > max_w or sh > max_h:
        if cover:
            # Jimp.cover: scale to fill, then center-crop.
            scale = max(max_w / sw, max_h / sh)
            nw, nh = int(round(sw * scale)), int(round(sh * scale))
            im = im.resize((nw, nh), Image.LANCZOS)
            left, top = (nw - max_w) // 2, (nh - max_h) // 2
            im = im.crop((left, top, left + max_w, top + max_h))
        else:
            # Jimp.scaleToFit: scale down to fit inside, keep aspect.
            scale = min(max_w / sw, max_h / sh)
            nw, nh = max(1, int(round(sw * scale))), max(1, int(round(sh * scale)))
            im = im.resize((nw, nh), Image.LANCZOS)
    gray = im.convert("L")
    w, h = gray.size
    px = gray.load()
    padded_w = (w + 7) // 8 * 8
    width_bytes = padded_w // 8
    out = bytearray(b"\xff" * (width_bytes * h))
    errors = [0.0] * (w * h)
    for y in range(h):
        for x in range(w):
            idx = y * w + x
            old = px[x, y] + errors[idx]
            new = 0 if old < 128 else 255
            if new == 0:
                out[y * width_bytes + x // 8] &= ~(1 << (7 - (x % 8)))
            err = old - new
            if x + 1 < w:
                errors[idx + 1] += err * 7 / 16
            if y + 1 < h:
                if x > 0:
                    errors[idx + w - 1] += err * 3 / 16
                errors[idx + w] += err * 5 / 16
                if x + 1 < w:
                    errors[idx + w + 1] += err * 1 / 16
    return bytes(out), padded_w, h


def build_media_blob(entries):
    """Assemble ENKM sidecar from [(hash, blob, w, h)] in pack order."""
    n = len(entries)
    header = bytearray(8 + n * 20)
    header[0:4] = b"ENKM"
    struct.pack_into("<I", header, 4, n)
    offset = 8 + n * 20
    blobs = []
    for i, (h, blob, w, hh) in enumerate(entries):
        struct.pack_into("<5I", header, 8 + i * 20, h, offset, len(blob), w, hh)
        blobs.append(blob)
        offset += len(blob)
    return bytes(header) + b"".join(blobs)


def build_eenk_header(title, author, font_stem, has_media, auto_checkpoint=False):
    """128B StoryMetadata header (eenky eenkCompiler.js layout + FW bit1)."""
    header = bytearray(128)
    struct.pack_into("<I", header, 0, EENK_MAGIC)
    struct.pack_into("<H", header, 4, 1)    # version
    struct.pack_into("<H", header, 6, 128)  # headerSize
    header[8:72] = b"\x00" * 64
    header[8:8 + min(63, len(title.encode("utf-8")))] = title.encode("utf-8")[:63]
    header[72:104] = b"\x00" * 32
    header[72:72 + min(31, len(author.encode("utf-8")))] = author.encode("utf-8")[:31]
    # Deterministic builds: $SOURCE_DATE_EPOCH pins the timestamp so two
    # consecutive builds are byte-identical (else wall-clock, eenky parity).
    _epoch = _source_date_epoch()
    _ts = _epoch if _epoch is not None else int(time.time())
    struct.pack_into("<I", header, 104, _ts)
    flags = (1 if has_media else 0) | (2 if auto_checkpoint else 0)
    struct.pack_into("<I", header, 108, flags)
    font_bytes = font_stem.encode("utf-8")[:15]
    while len(font_bytes) > 15:
        font_bytes = font_bytes[:-1]
    header[112] = len(font_bytes)
    header[113:128] = b"\x00" * 15
    header[113:113 + len(font_bytes)] = font_bytes
    return bytes(header)


def update_bin_header(bin_path, title, author, font_stem, has_media, auto_checkpoint=False):
    """Prepend 128B header to raw .bin, or refresh it if already present."""
    raw = bin_path.read_bytes()
    if len(raw) >= 8 and struct.unpack_from("<I", raw, 0)[0] == EENK_MAGIC \
            and struct.unpack_from("<H", raw, 4)[0] == 1:
        body = raw[128:]  # already packaged: replace stale header
        replaced = True
    else:
        body = raw
        replaced = False
    header = build_eenk_header(title, author, font_stem, has_media, auto_checkpoint)
    payload = header + body
    if len(payload) > MAX_BIN_BYTES:
        raise SystemExit(
            "ERROR: packaged .bin is %d bytes, over the %d-byte device "
            "cache limit; refusing to write %s" % (len(payload), MAX_BIN_BYTES, bin_path))
    bin_path.write_bytes(payload)
    return replaced


def write_eenk_zip(eenk_path, files):
    """Minimal .eenk ZIP (deflate-9 else store), eenkPackage.js compatible."""
    _epoch = _source_date_epoch()
    with zipfile.ZipFile(eenk_path, "w") as z:
        for arcname, src in files:
            data = Path(src).read_bytes()
            comp = zipfile.ZIP_DEFLATED if len(
                __import__("zlib").compress(data, 9)) < len(data) \
                else zipfile.ZIP_STORED
            if _epoch is None:
                z.writestr(arcname, data, compress_type=comp,
                           compresslevel=9 if comp == zipfile.ZIP_DEFLATED else None)
            else:
                # Deterministic: fixed date_time from $SOURCE_DATE_EPOCH.
                # ZIP cannot encode pre-1980 dates; clamp (build.py
                # defaults to epoch 0 when git is unavailable).
                _dt = max(time.gmtime(int(_epoch))[:6], (1980, 1, 1, 0, 0, 0))
                _zi = zipfile.ZipInfo(arcname, date_time=_dt)
                _zi.compress_type = comp
                _zi.compress_level = 9 if comp == zipfile.ZIP_DEFLATED else None
                z.writestr(_zi, data)


def package_header_only(book):
    """Stamp 128B title header on .bin without needing Pillow/media.

    Used automatically after every inkcpp_cl run so plain rebuilds keep
    correct titles. has_media = .media sidecar already exists, auto = @autocheckpoint.
    Tolerant of missing .bin (inkcpp optional) — WARNs, never fails build.
    """
    cfg = load_book(book)
    full = GS_ROOT / ("book" + book) / "build" / "full"
    base = "book%s_full" % book
    ink_path = full / (base + ".ink")
    bin_path = full / (base + ".bin")
    media_path = full / (base + ".media")
    if not ink_path.exists() or not bin_path.exists():
        print("WARN: header-only skipped (missing %s or %s)"
              % (ink_path.name, bin_path.name), file=sys.stderr)
        return 0
    meta = parse_ink_meta(ink_path)
    title = meta["title"] or cfg.get("title", "")
    author = meta["author"] or cfg.get("author", "")
    font_raw = meta["font"]
    font_stem = FONT_SUFFIX_RE.sub("", font_raw).strip() if font_raw else ""
    has_media = media_path.exists()
    auto = bool(meta.get("autocheckpoint"))
    flags = (1 if has_media else 0) | (2 if auto else 0)
    replaced = update_bin_header(bin_path, title, author, font_stem, has_media, auto)
    print("%s 128B header on %s (title=%r flags=%d auto=%s)"
          % ("Refreshed" if replaced else "Prepended", bin_path, title,
             flags, auto))
    return 0


def package_book(book, cover=None, thumbnail=None, with_eenk=False,
                 output_dir=None, check=False):
    cfg = load_book(book)
    book_dir = GS_ROOT / ("book" + book)
    full = book_dir / "build" / "full"
    base = "book%s_full" % book
    ink_path = full / (base + ".ink")
    json_path = full / (base + ".json")
    bin_path = full / (base + ".bin")
    out_dir = Path(output_dir) if output_dir else full
    media_path = out_dir / (base + ".media")
    eenk_path = out_dir / (base + ".eenk")

    # P9: --check dry-run skips .bin (inkcpp_cl optional; scan .ink/.json only).
    need = ((ink_path, ".ink"), (json_path, ".json")) if check else ((ink_path, ".ink"), (json_path, ".json"), (bin_path, ".bin"))
    for p, what in need:
        if not p.exists():
            print("ERROR: missing %s (run tools/build.py --book %s first)"
                  % (p, book), file=sys.stderr)
            return 1
    meta = parse_ink_meta(ink_path)
    title = meta["title"] or cfg.get("title", "")
    author = meta["author"] or cfg.get("author", "")
    font_raw = meta["font"]
    font_stem = FONT_SUFFIX_RE.sub("", font_raw).strip() if font_raw else ""

    # Cover/thumbnail resolution: CLI override > .ink @tag > (thumb falls back
    # to cover, like eenky). CLI paths may be absolute or repo-relative.
    def resolve_override(value, tag_value, label):
        if value:
            p = Path(value)
            if not p.is_absolute():
                p = (GS_ROOT / p) if (GS_ROOT / p).exists() else (
                    Path.cwd() / p)
            if not p.exists():
                print("ERROR: --%s not found: %s" % (label, value),
                      file=sys.stderr)
                return None, False
            return p, True
        if tag_value:
            p = full / tag_value
            if p.exists():
                return p, True
            print("WARN: @%s '%s' not found in %s (skipped)"
                  % (label, tag_value, full), file=sys.stderr)
        return None, True

    cover_path, ok = resolve_override(cover, meta["cover"], "cover")
    if not ok:
        return 1
    thumb_path, ok = resolve_override(thumbnail, meta["thumbnail"], "thumbnail")
    if not ok:
        return 1
    if thumb_path is None and cover_path is not None:
        thumb_path = cover_path  # eenky fallback: thumbnail := cover

    try:
        inline_paths = scan_json_images(json_path)
    except Exception as e:
        print("ERROR: cannot scan %s: %s" % (json_path, e), file=sys.stderr)
        return 1

    if not inline_paths and cover_path is None and thumb_path is None:
        # Review round 2: the size gate applies even when there is
        # nothing to pack (this early return used to skip it).
        if bin_path.exists():
            _err = _bin_size_error(bin_path)
            if _err:
                print("ERROR: " + _err, file=sys.stderr)
                return 1
        if not check and media_path.exists():
            # Review round 3: never leave a stale .media beside a
            # fresh .bin when there is nothing to pack; re-stamp
            # the header without the media flag to match.
            media_path.unlink()
            print("Removed stale %s (nothing to pack)." % media_path.name)
            if bin_path.exists():
                _meta = parse_ink_meta(ink_path)
                _font_stem = (FONT_SUFFIX_RE.sub("", _meta["font"]).strip()
                              if _meta["font"] else "")
                update_bin_header(bin_path,
                                  _meta["title"] or cfg.get("title", ""),
                                  _meta["author"] or cfg.get("author", ""),
                                  _font_stem, False,
                                  bool(_meta.get("autocheckpoint")))
        print("No images found to pack (0 IMAGE tags, no cover).")
        return 0

    print("Images: %d inline + cover=%s thumbnail=%s"
          % (len(inline_paths),
             cover_path.name if cover_path else "-",
             thumb_path.name if thumb_path else "-"))
    if check:
        # Review round 2: --check also enforces the .bin size gate
        # when a .bin exists (it previously returned before ever
        # reading it, despite being the shipping gate build.py runs).
        if bin_path.exists():
            _err = _bin_size_error(bin_path)
            if _err:
                print("ERROR: " + _err, file=sys.stderr)
                return 1
        # Review round 3: URL images cannot resolve locally and the
        # pack path rejects them, so --check must fail on them too
        # (it previously passed URLs the pack would then refuse).
        missing = [p for p in inline_paths
                   if not (full / p).exists()]
        for p in inline_paths:
            print("  IMAGE: %s %s" % (p, "(missing!)"
                  if not (full / p).exists()
                  else ""))
        if missing:
            print("ERROR: --check found %d missing inline IMAGE(s); "
                  "shipping build aborted." % len(missing), file=sys.stderr)
            return 1
        print("(dry run, wrote nothing)")
        return 0

    # P11: Pillow only needed for dithering, not --check (bin-free verify Pillow-free).
    try:
        import PIL  # noqa: F401
    except ImportError:
        print("ERROR: Pillow is required for .media packing.", file=sys.stderr)
        print("  Run: pip install -r requirements.txt", file=sys.stderr)
        return 1

    entries = []
    for rel in inline_paths:
        if rel.startswith(("http://", "https://")):
            print("ERROR: URL images are not supported by package_media.py: %s"
                  % rel, file=sys.stderr)
            print("  Download it next to the .ink and use a relative path.",
                  file=sys.stderr)
            return 1
        src = full / rel
        if not src.exists():
            print("ERROR: image not found '%s'" % src, file=sys.stderr)
            return 1
        print("Processing image: %s" % rel)
        blob, w, h = process_image(src, REGULAR_MAX_W, REGULAR_MAX_H, False)
        entries.append((fnv1a_32(rel), blob, w, h))
    if cover_path is not None:
        print("Processing cover image: %s" % cover_path.name)
        blob, w, h = process_image(cover_path, COVER_W, COVER_H, True)
        entries.append((fnv1a_32("@cover"), blob, w, h))
    if thumb_path is not None:
        print("Processing thumbnail image: %s" % thumb_path.name)
        blob, w, h = process_image(thumb_path, THUMB_W, THUMB_H, True)
        entries.append((fnv1a_32("@thumbnail"), blob, w, h))

    out_dir.mkdir(parents=True, exist_ok=True)
    # Review round 2: refuse an oversize .bin BEFORE writing the
    # .media, so a refused run never leaves a fresh sidecar paired
    # with a stale/refused header stamp.
    _err = _bin_size_error(bin_path)
    if _err:
        print("ERROR: " + _err, file=sys.stderr)
        return 1
    media_blob = build_media_blob(entries)
    media_path.write_bytes(media_blob)
    print("Media sidecar created: %s (%d bytes, %d entries)"
          % (media_path, len(media_blob), len(entries)))

    auto = bool(meta.get("autocheckpoint"))
    flags = 1 | (2 if auto else 0)
    replaced = update_bin_header(bin_path, title, author, font_stem, True, auto)
    print("%s 128B header on %s (title=%r flags=%d auto=%s)"
          % ("Refreshed" if replaced else "Prepended", bin_path, title,
             flags, auto))

    if with_eenk:
        write_eenk_zip(eenk_path,
                       [(base + ".bin", bin_path), (base + ".media", media_path)])
        print("Story package created: %s (%d bytes)"
              % (eenk_path, eenk_path.stat().st_size))
    else:
        print("Next: copy %s + %s to SD /stories/greystar%s/ (or re-run with --with-eenk)"
              % (bin_path.name, media_path.name, book))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build .media + .bin header (+ .eenk).")
    ap.add_argument("--book", action="append", default=[],
                    help="book number 01|02|03|04 (repeatable)")
    ap.add_argument("--all", action="store_true", help="all books")
    ap.add_argument("--cover", default=None,
                    help="optional cover image override (JPG/PNG)")
    ap.add_argument("--thumbnail", default=None,
                    help="optional thumbnail override (else @thumbnail/cover)")
    ap.add_argument("--with-eenk", action="store_true",
                    help="also write bookNN_full.eenk ZIP (.bin + .media)")
    ap.add_argument("--output-dir", default=None,
                    help="write .media/.eenk here (default: build/full/)")
    ap.add_argument("--check", action="store_true",
                    help="dry run: list what would be packed (.bin-free)")
    ap.add_argument("--header-only", action="store_true",
                    help="only stamp the 128B .bin title header (no Pillow, "
                    "no .media/.eenk; flags bit0=.media exists bit1=@autocheckpoint)")
    args = ap.parse_args(argv)
    books = list(BOOKS) if args.all else args.book
    if not books:
        ap.error("need --book NN and/or --all")
    for b in books:
        if b not in BOOKS:
            print("ERROR: unknown --book '%s' (want 01|02|03|04)" % b,
                  file=sys.stderr)
            return 1
    for b in books:
        if args.header_only:
            rc = package_header_only(b)
            if rc:
                return rc
            continue
        rc = package_book(b, cover=args.cover, thumbnail=args.thumbnail,
                          with_eenk=args.with_eenk,
                          output_dir=args.output_dir, check=args.check)
        if rc:
            return rc
    return 0


if __name__ == "__main__":
    sys.exit(main())
