#!/usr/bin/env python3
"""Executable Ink harness pilot — drives the REAL compiled Ink runtime.

Runs the compiled bookNN_full.json through inkcpp_cl play mode (`-p`) on a
scratch copy in a temp dir (play mode drops a .bin beside the JSON, so it
must never run on the repo build dir), feeds choices at each `?>` prompt,
and optionally verifies snapshot (-1) + restore equivalence.

Choice counts are parsed from the trailing `N:` listing run immediately
before each prompt. Policies: `first` (always 1) or `random` (seeded).
`--rnt D` recompiles a scratch variant whose shared toolkit roll_rnt()
returns the constant digit D (creation rolls included; smoke/sweep use).
`--ledger` recompiles a scratch variant with a LEDGER tracker line
injected at the head of every sect knot; observations parsed from the
transcript are checked against invariants (END in 1..max while alive,
never entered dead, nobles/pack within caps, counters non-negative,
weapons <= 2, no duplicate pack items). Ledger + `--rnt` may combine.

`--boundary CASE` (repeatable) auto-enables `--ledger` and, per case,
injects probe setters + at most one real helper call at the sect1 head
only (before the tracker line there, so observation 0 is the post-probe
state; persistent VARs only, never temps). Oracle: obs0 exact values +
whole-run crash-freedom. Negative cases report EXPECTED when obs0 shows
exactly the single expected violation. `--boundary` defaults the play
policy to `advance`; snapshot/restore is not run in boundary mode.
Pack cases need pack_used() == LIST_COUNT(pack)+meals (B01/B02); other
books SKIP. Nobles gain fn is detected from the book's rules.ink
(bNN_gain_* if present, else toolkit add_nobles); no qa_config keys.

Output is counts/hashes/exit codes only — NEVER story text.
Exit 0 pass, 1 harness fail, 2 usage/env error. Stdlib only.

Pilot scope (Dec 12 refinement plan A): B01 + B29. Not wired into any
book.json qa list yet; run manually:
  py -3 tools/qa/qa_ink_harness.py --book 01 --steps 300
  py -3 tools/qa/qa_ink_harness.py --book 29 --steps 300 --rnt 9
Env: INKCPP_CL / INKLECATE override; else PATH (see TOOLCHAIN.md).
"""
import argparse
import collections
import hashlib
import os
import pathlib
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

GS_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
PROMPT = b"?>"
CHOICE_LINE_RE = re.compile(r"^\s*(\d+):\s")
RNT_LINE = "~ return RANDOM(0, 9)"
SECT_HEADER_RE = re.compile(r"^===+\s*sect\d+\s*===+\s*$")
# Grey Star tracker: GS state only (gs_end/gs_end_max/gs_cs/
# gs_willpower/nobles/meals/magicks + book01 item LISTs). Field
# layout/order is unchanged except the added WP field after CS, so
# check_ledger semantics carry over: PU=backpack_count(), PC=8
# (printed backpack maximum), HP=laumspur_doses, LS=meals (dup of
# M; no GS meal-potion var), WN=has_dagger (0/1), DN/DI=magicks.
TRACKER_LINE = ('{" "}LEDGER;E{gs_end};EM{gs_end_max};CS{gs_cs}'
                ';WP{gs_willpower};G{nobles}'
                ';M{meals};PU{backpack_count()};PC{8};HP{laumspur_doses}'
                ';LS{meals};DE{gs_dead};PN{LIST_COUNT(backpack_items)}'
                ';WN{has_dagger};SN{LIST_COUNT(special_items)}'
                ';DN{LIST_COUNT(magicks)};P:{backpack_items};W:{magicks}'
                ';S:{special_items};DI:{magicks};ENDLEDGER')
LEDGER_RE = re.compile(
    r"LEDGER;E(-?\d+);EM(-?\d+);CS(-?\d+);WP(-?\d+);G(-?\d+);M(-?\d+)"
    r";PU(-?\d+);PC(-?\d+);HP(-?\d+);LS(-?\d+);DE(\d+)"
    r";PN(\d+);WN(\d+);SN(\d+);DN(\d+)"
    r";P:([^;]*);W:([^;]*);S:([^;]*);DI:([^;]*);ENDLEDGER")

SECT1_HEADER_RE = re.compile(r"^===+\s*sect1\s*===+\s*$")
BOUNDARY_CASES = ("end_low_heal", "end_full_noop", "end_clamp",
                  "end_zero", "end_over", "nobles_gain_cap", "nobles_floor",
                  "nobles_over", "weapons_add", "weapons_refuse",
                  "weapons_over", "pack_fill", "pack_over")
BOUNDARY_NEG_VIOL = {
    "end_zero": "dead_at_sect_entry",
    "end_over": "end_over_max",
    "nobles_over": "nobles_out_of_range",
    "weapons_over": "weapons_over_2",
    "pack_over": "pack_over_cap",
}


def resolve_tool(env_name, path_names, candidates):
    env = os.environ.get(env_name)
    if env and (pathlib.Path(env).exists() or shutil.which(env)):
        return env
    for name in path_names:
        hit = shutil.which(name)
        if hit:
            return hit
    for cand in candidates:
        if cand.exists():
            return str(cand)
    return None


def resolve_inkcpp():
    return resolve_tool("INKCPP_CL", ("inkcpp_cl", "inkcpp_cl.exe"),
                          [])


def resolve_inklecate():
    return resolve_tool(
        "INKLECATE", ("inklecate", "inklecate_win", "inklecate2"),
        [])


def trailing_choice_count(segment_text):
    """Count the trailing `N:` listing run before a prompt; 1 if unparsable."""
    nums = []
    for line in reversed(segment_text.splitlines()):
        if not line.strip():
            if nums:
                break
            continue
        m = CHOICE_LINE_RE.match(line)
        if not m:
            break
        nums.append(int(m.group(1)))
    nums.reverse()
    if nums and nums == list(range(1, len(nums) + 1)):
        return len(nums), True
    return 1, False


def trailing_choice_labels(segment_text):
    """Labels of the trailing `N:` run, by number; [] if unparsable.
    Labels stay in memory only (menu UI words); never printed."""
    found = {}
    for line in reversed(segment_text.splitlines()):
        if not line.strip():
            if found:
                break
            continue
        m = CHOICE_LINE_RE.match(line)
        if not m:
            break
        found[int(m.group(1))] = line[m.end():].strip()
    if found and sorted(found) == list(range(1, len(found) + 1)):
        return [found[i] for i in range(1, len(found) + 1)]
    return []


def _advance_pick(labels, count, hist=None):
    """Wizard/menu advance policy: avoid Back/Undo/Cancel, otherwise
    least-recently-picked label (never-picked first). Rotating through
    distinct labels completes paged wizards where first-choice loops
    forever re-picking the same discipline."""
    if len(labels) != count:
        return 1
    hist = hist or {}
    best_i, best_s = 1, None
    for i, lab in enumerate(labels, 1):
        low = lab.lower()
        if "back" in low or "undo" in low or "cancel" in low:
            score = -100
        else:
            score = -hist.get(lab, 0)
        if best_s is None or score > best_s:
            best_i, best_s = i, score
    return best_i


class PlayResult:
    def __init__(self):
        self.prompts = 0
        self.choice_hist = collections.Counter()
        self.parse_fallbacks = 0
        self.stdout = bytearray()
        self.rc = None
        self.timed_out = False
        self.ended_early = False
        self.snapshot_taken = False


def play_interactive(cpp, json_path, err_path, policy, rng, steps,
                     snapshot_at=None, timeout_s=180):
    """Drive one play session; if snapshot_at set, end it with `-1` there."""
    res = PlayResult()
    err_fh = open(err_path, "wb")
    proc = subprocess.Popen([cpp, "-p", str(json_path)],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=err_fh)
    queue_chunks = []

    def pump():
        try:
            while True:
                chunk = proc.stdout.read1(4096)
                if not chunk:
                    break
                queue_chunks.append(chunk)
        except Exception:
            pass

    thread = threading.Thread(target=pump, daemon=True)
    thread.start()
    res = _play_drain(proc, thread, queue_chunks, policy, rng, steps,
                      snapshot_at, timeout_s, res)
    err_fh.close()
    return res


def _play_drain(proc, thread, queue_chunks, policy, rng, steps,
                snapshot_at, timeout_s, res):
    deadline = time.monotonic() + timeout_s
    seen_chunks = 0
    pending = bytearray()
    pick_hist = {}
    pick_step = [0]
    while True:
        while seen_chunks < len(queue_chunks):
            pending.extend(queue_chunks[seen_chunks])
            seen_chunks += 1
        idx = pending.find(PROMPT)
        if idx >= 0:
            segment = bytes(pending[:idx])
            del pending[:idx + len(PROMPT)]
            res.stdout.extend(segment + PROMPT)
            res.prompts += 1
            count, ok = trailing_choice_count(segment.decode("utf-8", "replace"))
            if not ok:
                res.parse_fallbacks += 1
            res.choice_hist[count] += 1
            if snapshot_at is not None and res.prompts == snapshot_at:
                try:
                    proc.stdin.write(b"-1\n")
                    proc.stdin.flush()
                except (BrokenPipeError, ValueError):
                    pass
                res.snapshot_taken = True
                break
            if res.prompts >= steps:
                break
            if policy == "first":
                choice = 1
            elif policy == "last":
                choice = count
            elif policy == "advance":
                _labs = trailing_choice_labels(
                    segment.decode("utf-8", "replace"))
                choice = _advance_pick(_labs, count, pick_hist)
                if _labs and len(_labs) == count:
                    pick_step[0] += 1
                    pick_hist[_labs[choice - 1]] = pick_step[0]
            else:
                choice = rng.randint(1, count)
            try:
                proc.stdin.write(("%d\n" % choice).encode())
                proc.stdin.flush()
            except (BrokenPipeError, ValueError):
                break
            continue
        if proc.poll() is not None and seen_chunks >= len(queue_chunks):
            res.ended_early = res.prompts < steps
            break
        if time.monotonic() > deadline:
            res.timed_out = True
            proc.kill()
            break
        time.sleep(0.02)
    try:
        proc.stdin.close()
    except Exception:
        pass
    try:
        res.rc = proc.wait(timeout=15)
    except subprocess.TimeoutExpired:
        proc.kill()
        res.rc = proc.wait()
        res.timed_out = True
    thread.join(timeout=5)
    while seen_chunks < len(queue_chunks):
        res.stdout.extend(queue_chunks[seen_chunks])
        seen_chunks += 1
    return res


def play_fixed(cpp, json_path, snap_path, n_choices, timeout_s=120):
    """Restore-from-snapshot run feeding `1` n times via communicate."""
    inputs = ("1\n" * n_choices).encode()
    p = subprocess.run([cpp, "-p", str(snap_path), str(json_path)],
                       input=inputs, capture_output=True, timeout=timeout_s)
    return p.returncode, p.stdout, p.stderr


def build_variant(book, inklecate, td, rnt_digit=None, ledger=False,
                  boundary_case=None):
    """Scratch tree mirroring LW layout; optional constant roll_rnt()
    patch and/or LEDGER tracker injection at every sect knot head.
    boundary_case additionally emits that case's probe setters (+ <=1
    helper call) at the sect1 head only, before its tracker line."""
    root = pathlib.Path(td) / "lw"
    engine_dst = root / "engine"
    engine_dst.mkdir(parents=True)
    for ink in (GS_ROOT / "engine").glob("*.ink"):
        shutil.copyfile(ink, engine_dst / ink.name)
    book_dst = root / ("book" + book)
    book_dst.mkdir(parents=True)
    shutil.copyfile(GS_ROOT / ("book" + book) / "rules.ink",
                    book_dst / "rules.ink")
    full_dst = book_dst / "build" / "full"
    full_dst.mkdir(parents=True)
    for ink in (GS_ROOT / ("book" + book) / "build" / "full").glob("*.ink"):
        if ledger and ink.name.startswith("sections_"):
            lines = ink.read_text(encoding="utf-8").splitlines()
            out_lines = []
            n_injected = 0
            n_probe = 0
            probe = (boundary_probe_lines(book, boundary_case)
                     if boundary_case else [])
            for ln in lines:
                out_lines.append(ln)
                if SECT_HEADER_RE.match(ln.strip()):
                    if boundary_case and SECT1_HEADER_RE.match(ln.strip()):
                        out_lines.extend(probe)
                        n_probe += 1
                    out_lines.append(TRACKER_LINE)
                    n_injected += 1
            if n_injected == 0:
                raise RuntimeError("ledger injection: no sect headers")
            if boundary_case and n_probe > 1:
                raise RuntimeError("boundary probe: sect1 heads > 1")
            (full_dst / ink.name).write_text("\n".join(out_lines) + "\n",
                                             encoding="utf-8")
        else:
            shutil.copyfile(ink, full_dst / ink.name)
    if rnt_digit is not None:
        toolkit = engine_dst / "toolkit.ink"
        text = toolkit.read_text(encoding="utf-8")
        if text.count(RNT_LINE) != 1:
            raise RuntimeError("toolkit roll_rnt line count != 1")
        toolkit.write_text(text.replace(RNT_LINE,
                                        "~ return %d" % rnt_digit),
                           encoding="utf-8")
    main_ink = full_dst / ("book" + book + "_full.ink")
    out_json = full_dst / ("book" + book + "_full.json")
    p = subprocess.run([inklecate, "-o", str(out_json), str(main_ink)],
                       cwd=str(full_dst), capture_output=True, timeout=300)
    if p.returncode != 0 or not out_json.exists():
        raise RuntimeError("variant compile failed rc=%s stderr_bytes=%d "
                           "stdout_bytes=%d"
                           % (p.returncode, len(p.stderr), len(p.stdout)))
    return out_json


def build_rnt_variant(book, digit, inklecate, td):
    return build_variant(book, inklecate, td, rnt_digit=digit)


def book_nobles_cap(book):
    """Pouch cap from the book's own add_nobles clamp (50 / 200 late)."""
    rules = GS_ROOT / ("book" + book) / "rules.ink"
    try:
        text = rules.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return 50
    # R2(B21): scan code only (strip // comments) and positive caps only --
    # a comment once carried "nobles > 0" in book21/rules.ink, regexing to
    # cap 0 and flagging every ledger observation nobles_out_of_range.
    code = "\n".join(line.split("//", 1)[0] for line in text.splitlines())
    caps = [int(m) for m in re.findall(r"nobles\s*>\s*(\d+)", code) if int(m) > 0]
    return max(caps) if caps else 50


def _gain_fn_name(book):
    """Book nobles-gain helper: bNN_gain_* in rules.ink if present
    (B23 b23_gain_lune cap200, B24-B29 bNN_gain_nobles), else toolkit."""
    rules = GS_ROOT / ("book" + book) / "rules.ink"
    try:
        text = rules.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return "add_nobles"
    names = re.findall(r"=== function (b\d+_gain_\w+)\(n\)", text)
    pref = "b%d_gain_" % int(book)
    for name in names:
        if name.startswith(pref):
            return name
    return names[0] if names else "add_nobles"


def _pack_used_simple(book):
    """True iff rules.ink pack_used() is exactly LIST_COUNT(pack)+meals
    (B01/B02 count mode; B03-05 slot mode, B06+ toggle terms -> False)."""
    rules = GS_ROOT / ("book" + book) / "rules.ink"
    try:
        text = rules.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return False
    m = re.search(r"=== function pack_used\(\) ===\n(.*?)(?=\n=== |\Z)",
                  text, re.S)
    if not m:
        return False
    body = "\n".join(line.split("//", 1)[0]
                     for line in m.group(1).splitlines())
    return "".join(body.split()) == "~returnLIST_COUNT(pack)+meals"


def _is_gs_book(book):
    """True on Grey Star books (engine/toolkit.ink gs_* state)."""
    try:
        text = (GS_ROOT / "engine" / "toolkit.ink").read_text(
            encoding="utf-8", errors="replace")
    except Exception:
        return False
    return "gs_willpower" in text


def boundary_skip_reason(book, case):
    """None if the case is runnable on this book, else a short reason."""
    if case in ("pack_fill", "pack_over") and not _pack_used_simple(book):
        return "pack_used_not_simple"
    if case == "nobles_floor" and _gain_fn_name(book) != "add_nobles":
        return "nobles_floor_toolkit_only"
    if _is_gs_book(book):
        # GS has no healing-potion helper (heal oracles unsatisfiable),
        # no weapons LIST/add_weapon, and add_nobles does not clamp
        # at zero (nobles_floor oracle unsatisfiable).
        if case in ("end_low_heal", "end_full_noop", "end_clamp"):
            return "gs_no_healing_helper"
        if case in ("weapons_add", "weapons_refuse", "weapons_over"):
            return "gs_no_weapons_list"
        if case in ("nobles_floor", "nobles_gain_cap"):
            return "gs_add_nobles_no_floor"
    return None


def boundary_probe_lines(book, case):
    """Setter (+ <=1 helper call) lines for the sect1-head probe.
    Relative values only: END vs live gs_end_max, pack vs live pack_cap,
    nobles vs the python-side book_nobles_cap(). Persistent VARs only."""
    cap = book_nobles_cap(book)
    gain = _gain_fn_name(book)
    drink = []  # GS has no Healing discipline; restore probes are per-book
    if case == "end_low_heal":
        return ["~ gs_dead = 0", "~ gs_end = 1"] + drink
    if case == "end_full_noop":
        return ["~ gs_dead = 0", "~ gs_end = gs_end_max"] + drink
    if case == "end_clamp":
        return ["~ gs_dead = 0", "~ gs_end = gs_end_max - 2"] + drink
    if case == "end_zero":
        return ["~ gs_dead = 0", "~ gs_end = 0", "~ check_death()"]
    if case == "end_over":
        return ["~ gs_dead = 0", "~ gs_end = gs_end_max + 1"]
    if case == "nobles_gain_cap":
        return ["~ nobles = %d" % (cap - 1), "~ %s(2)" % gain]
    if case == "nobles_floor":
        return ["~ nobles = 0", "~ add_nobles(-1)"]
    if case == "nobles_over":
        return ["~ nobles = %d" % (cap + 1)]
    if case == "weapons_add":
        return ["~ weapons = (Axe)", "~ add_weapon(Sword)"]
    if case == "weapons_refuse":
        return ["~ weapons = (Axe, Sword)", "~ add_weapon(Dagger)"]
    if case == "weapons_over":
        return ["~ weapons = (Axe, Sword, Dagger)"]
    if case == "pack_fill":
        return ["~ has_backpack = 1", "~ pack = ()",
                "~ meals = pack_cap - 1", "~ add_meals(1)",
                "~ add_pack(Key)"]
    if case == "pack_over":
        return ["~ has_backpack = 1",
                "~ pack = (Rope, Potion, Key, Flask, Scroll, Gem, Amulet, Herbs)",
                "~ meals = 1"]
    return []


def boundary_expect_ok(case, o, cap):
    """Exact obs0 field oracle per case (ledger fields only)."""
    if case == "end_low_heal":
        return o["end"] == 5 and o["healing"] == 0
    if case == "end_full_noop":
        return o["end"] == o["end_max"] and o["healing"] == 1
    if case == "end_clamp":
        return o["end"] == o["end_max"] and o["healing"] == 0
    if case == "end_zero":
        return o["end"] == 0 and o["dead"] == 1
    if case == "end_over":
        return o["end"] == o["end_max"] + 1
    if case == "nobles_gain_cap":
        return o["nobles"] == cap
    if case == "nobles_floor":
        return o["nobles"] == 0
    if case == "nobles_over":
        return o["nobles"] == cap + 1
    if case == "weapons_add":
        return o["weap_n"] == 2
    if case == "weapons_refuse":
        return o["weap_n"] == 2
    if case == "weapons_over":
        return o["weap_n"] == 3
    if case == "pack_fill":
        return o["pack_used"] == o["pack_cap"] and o["pack_n"] == 0
    if case == "pack_over":
        return (o["pack_n"] == 8 and o["meals"] == 1
                and o["pack_used"] == 9)
    return False


def _run_boundary(args, cap, cpp):
    """--boundary driver: one scratch variant + play run per case.
    Prints one BOUNDARY line per case (counts/fields only)."""
    inklecate = resolve_inklecate()
    if not inklecate:
        print("ERROR: inklecate not found (set $INKLECATE)", file=sys.stderr)
        return 2
    policy = args.policy or "advance"
    any_fail = False
    with tempfile.TemporaryDirectory() as td:
        for case in args.boundary:
            skip = boundary_skip_reason(args.book, case)
            if skip:
                print("BOUNDARY book=%s case=%s result=SKIP(%s)"
                      % (args.book, case, skip))
                continue
            case_td = pathlib.Path(td) / ("case_" + case)
            case_td.mkdir(parents=True, exist_ok=True)
            try:
                play_json = build_variant(args.book, inklecate, str(case_td),
                                          rnt_digit=args.rnt, ledger=True,
                                          boundary_case=case)
            except Exception as exc:
                any_fail = True
                detail = str(exc).replace(" ", "_")[:80]
                print("BOUNDARY book=%s case=%s result=FAIL "
                      "reason=compile_failed detail=%s obs0=none"
                      % (args.book, case, detail))
                continue
            scratch = case_td / "play"
            scratch.mkdir(exist_ok=True)
            json_copy = scratch / play_json.name
            shutil.copyfile(play_json, json_copy)
            rng = random.Random(args.seed)
            res = play_interactive(cpp, json_copy, scratch / "play.err",
                                   policy, rng, args.steps, snapshot_at=None)
            err_bytes = (scratch / "play.err").stat().st_size
            obs = parse_ledger(res.stdout)
            reasons = []
            if res.timed_out:
                reasons.append("timeout")
            if res.rc != 0:
                reasons.append("play_rc=%s" % res.rc)
            if err_bytes:
                reasons.append("stderr_bytes=%d" % err_bytes)
            if not obs:
                reasons.append("no_obs0")
                any_fail = True
                print("BOUNDARY book=%s case=%s result=FAIL reason=%s "
                      "obs0=none prompts=%d play_rc=%s"
                      % (args.book, case, ",".join(reasons),
                         res.prompts, res.rc))
                continue
            o0 = obs[0]
            vc, _summ = check_ledger([o0], cap)
            viol0 = dict(sorted(vc.items()))
            if not boundary_expect_ok(case, o0, cap):
                reasons.append("obs0_mismatch")
            neg = BOUNDARY_NEG_VIOL.get(case)
            if neg:
                if viol0 != {neg: 1}:
                    reasons.append("viol0_mismatch")
                result = "EXPECTED" if not reasons else "FAIL"
            else:
                if vc:
                    reasons.append("viol0")
                result = "PASS" if not reasons else "FAIL"
            if result == "FAIL":
                any_fail = True
            print("BOUNDARY book=%s case=%s result=%s "
                  "E=%d EM=%d CS=%d G=%d M=%d PU=%d PC=%d HP=%d LS=%d "
                  "DE=%d PN=%d WN=%d SN=%d DN=%d prompts=%d play_rc=%s "
                  "viol0=%s%s"
                  % (args.book, case, result,
                     o0["end"], o0["end_max"], o0["cs"], o0["nobles"],
                     o0["meals"], o0["pack_used"], o0["pack_cap"],
                     o0["healing"], o0["meal"], o0["dead"],
                     o0["pack_n"], o0["weap_n"], o0["spec_n"], o0["disc_n"],
                     res.prompts, res.rc, viol0 if viol0 else 0,
                     (" reason=" + ",".join(reasons)) if reasons else ""))
    print("QA_INK_HARNESS book=%s %s"
          % (args.book, "FAIL" if any_fail else "PASS"))
    return 1 if any_fail else 0


def _list_tokens(field):
    toks = re.findall(r"[A-Za-z][A-Za-z0-9_]*", field or "")
    return [t for t in toks if t != "and"]


def parse_ledger(stdout_bytes):
    text = stdout_bytes.decode("utf-8", "replace")
    obs = []
    for m in LEDGER_RE.finditer(text):
        g = m.groups()
        obs.append({
            "end": int(g[0]), "end_max": int(g[1]), "cs": int(g[2]),
            "willpower": int(g[3]),
            "nobles": int(g[4]), "meals": int(g[5]), "pack_used": int(g[6]),
            "pack_cap": int(g[7]), "healing": int(g[8]), "meal": int(g[9]),
            "dead": int(g[10]), "pack_n": int(g[11]), "weap_n": int(g[12]),
            "spec_n": int(g[13]), "disc_n": int(g[14]),
            "pack_toks": _list_tokens(g[15]),
        })
    return obs


def check_ledger(obs, nobles_cap):
    """Return (violations Counter, summary dict). Counts only."""
    v = collections.Counter()
    for o in obs:
        if o["dead"] == 1:
            v["dead_at_sect_entry"] += 1
        elif o["end"] <= 0:
            v["end_nonpositive_alive"] += 1
        if o["end"] > o["end_max"]:
            v["end_over_max"] += 1
        if o["nobles"] < 0 or o["nobles"] > nobles_cap:
            v["nobles_out_of_range"] += 1
        if o["pack_used"] > o["pack_cap"]:
            v["pack_over_cap"] += 1
        if o["meals"] < 0:
            v["meals_negative"] += 1
        if o["healing"] < 0 or o["meal"] < 0:
            v["potion_negative"] += 1
        if o["weap_n"] > 2:
            v["weapons_over_2"] += 1
        toks = o["pack_toks"]
        if len(toks) == o["pack_n"] and len(set(toks)) != o["pack_n"]:
            v["pack_duplicate"] += 1
    if not obs:
        v["no_observations"] += 1
        return v, {}
    ends = [o["end"] for o in obs]
    summary = {
        "obs": len(obs),
        "end_first": ends[0], "end_last": ends[-1],
        "end_min": min(ends), "end_max_seen": max(ends),
        "nobles_first": obs[0]["nobles"], "nobles_last": obs[-1]["nobles"],
        "nobles_min": min(o["nobles"] for o in obs),
        "nobles_max_seen": max(o["nobles"] for o in obs),
        "pack_used_max": max(o["pack_used"] for o in obs),
        "disc_first": obs[0]["disc_n"],
        "willpower_first": obs[0]["willpower"],
        "willpower_last": obs[-1]["willpower"],
        "willpower_min": min(o["willpower"] for o in obs),
        "dead_obs": sum(1 for o in obs if o["dead"] == 1),
        "end_rises": sum(1 for a, b in zip(ends, ends[1:]) if b > a),
        "sha256": hashlib.sha256(
            "".join("%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d;" % (
                o["end"], o["end_max"], o["cs"], o["willpower"], o["nobles"], o["meals"],
                o["pack_used"], o["pack_cap"], o["healing"], o["meal"],
                o["dead"], o["pack_n"], o["weap_n"], o["spec_n"],
                o["disc_n"]) for o in obs).encode()).hexdigest(),
    }
    # disc_first is INFO only: GM-tier books (e.g. B29) model disciplines
    # by rank tier and never populate the disciplines list.
    return v, summary


def sha256_hex(data):
    return hashlib.sha256(bytes(data)).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser(description="qa_ink_harness (executable Ink pilot)")
    ap.add_argument("--book", required=True, help="book number 01..29")
    ap.add_argument("--steps", type=int, default=300,
                    help="max prompts to drive in the play run (default 300)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--policy", choices=("first", "last", "advance", "random"), default=None,
                    help="default first (advance under --boundary)")
    ap.add_argument("--rnt", type=int, default=None,
                    help="0..9 forces every roll_rnt() to this digit (variant compile)")
    ap.add_argument("--ledger", action="store_true",
                    help="inject LEDGER tracker at every sect head (variant "
                         "compile); check END/nobles/pack invariants per entry")
    ap.add_argument("--boundary", action="append", choices=BOUNDARY_CASES,
                    default=None, metavar="CASE",
                    help="boundary probe case (repeatable); auto-enables "
                         "--ledger, injects setters+<=1 helper call at the "
                         "sect1 head only, defaults policy to advance")
    ap.add_argument("--snapshot-at", type=int, default=25,
                    help="prompt # at which to snapshot with -1 (0 disables)")
    ap.add_argument("--restore-steps", type=int, default=5)
    args = ap.parse_args(argv)
    if args.book not in ("{:02d}".format(i) for i in range(1, 30)):
        print("ERROR: --book wants 01..29", file=sys.stderr)
        return 2
    if args.rnt is not None and not (0 <= args.rnt <= 9):
        print("ERROR: --rnt wants 0..9", file=sys.stderr)
        return 2
    policy = args.policy or ("advance" if args.boundary else "first")
    ledger = args.ledger or bool(args.boundary)
    cpp = resolve_inkcpp()
    if not cpp:
        print("ERROR: inkcpp_cl not found (set $INKCPP_CL; see TOOLCHAIN.md)",
              file=sys.stderr)
        return 2
    book_dir = GS_ROOT / ("book" + args.book)
    src_json = book_dir / "build" / "full" / ("book" + args.book + "_full.json")
    if not src_json.exists():
        print("ERROR: compiled JSON missing: %s (run tools/build.py --book %s first)"
              % (src_json, args.book), file=sys.stderr)
        return 2

    if args.boundary:
        return _run_boundary(args, book_nobles_cap(args.book), cpp)

    fails = []
    with tempfile.TemporaryDirectory() as td:
        play_json = src_json
        if args.rnt is not None or ledger:
            inklecate = resolve_inklecate()
            if not inklecate:
                print("ERROR: inklecate not found (set $INKLECATE)",
                      file=sys.stderr)
                return 2
            try:
                play_json = build_variant(args.book, inklecate, td,
                                          rnt_digit=args.rnt,
                                          ledger=ledger)
            except Exception as exc:  # message carries counts/codes only
                print("ERROR: variant build failed: %s" % exc, file=sys.stderr)
                return 2
            if args.rnt is not None:
                print("RNT_VARIANT digit=%d compile_rc=0" % args.rnt)
            if ledger:
                print("LEDGER_VARIANT injected=sect_head compile_rc=0")
        scratch = pathlib.Path(td) / "play"
        scratch.mkdir(exist_ok=True)
        json_copy = scratch / play_json.name
        shutil.copyfile(play_json, json_copy)
        rng = random.Random(args.seed)
        snap_at = args.snapshot_at if args.snapshot_at and args.snapshot_at > 0 else None
        res = play_interactive(cpp, json_copy, scratch / "play.err",
                               policy, rng, args.steps,
                               snapshot_at=snap_at)
        err_bytes = (scratch / "play.err").stat().st_size
        hist = dict(sorted(res.choice_hist.items()))
        print("PLAY prompts=%d choices_hist=%s parse_fallbacks=%d "
              "stdout_bytes=%d stdout_sha256=%s stderr_bytes=%d rc=%s "
              "ended_early=%s timed_out=%s"
              % (res.prompts, hist, res.parse_fallbacks, len(res.stdout),
                 sha256_hex(res.stdout), err_bytes, res.rc,
                 res.ended_early, res.timed_out))
        if res.timed_out:
            fails.append("play_timeout")
        if res.rc != 0:
            fails.append("play_rc=%s" % res.rc)
        if err_bytes:
            fails.append("play_stderr_bytes=%d" % err_bytes)
        if res.prompts == 0:
            fails.append("play_no_prompts")
        if ledger:
            obs = parse_ledger(res.stdout)
            viol, summ = check_ledger(obs, book_nobles_cap(args.book))
            vtxt = dict(sorted(viol.items())) if viol else 0
            if summ:
                print("LEDGER obs=%d end_first=%d end_last=%d end_min=%d "
                      "end_max_seen=%d nobles_first=%d nobles_last=%d "
                      "nobles_min=%d nobles_max_seen=%d pack_used_max=%d "
                      "disc_first=%d dead_obs=%d end_rises=%d sha256=%s "
                      "violations=%s"
                      % (summ["obs"], summ["end_first"], summ["end_last"],
                         summ["end_min"], summ["end_max_seen"],
                         summ["nobles_first"], summ["nobles_last"],
                         summ["nobles_min"], summ["nobles_max_seen"],
                         summ["pack_used_max"], summ["disc_first"],
                         summ["dead_obs"], summ["end_rises"],
                         summ["sha256"], vtxt))
            else:
                print("LEDGER obs=0 violations=%s" % (vtxt,))
            for kname in sorted(viol):
                fails.append("ledger_%s=%d" % (kname, viol[kname]))
        snap_path = json_copy.with_suffix(".snap")
        if snap_at is not None:
            snap_bytes = snap_path.stat().st_size if snap_path.exists() else 0
            print("SNAPSHOT at_prompt=%s taken=%s snap_bytes=%d"
                  % (snap_at, res.snapshot_taken, snap_bytes))
            if (not res.snapshot_taken and res.ended_early and res.rc == 0
                    and not res.timed_out):
                # Story reached a clean ending before the snapshot prompt
                # on this policy path: play PASSes, snapshot simply untested.
                print("SNAPSHOT skipped=(story ended at prompt %d)" % res.prompts)
            elif not res.snapshot_taken or snap_bytes == 0:
                fails.append("snapshot_missing")
            else:
                try:
                    rc_a, out_a, err_a = play_fixed(
                        cpp, json_copy, snap_path, args.restore_steps)
                    rc_b, out_b, err_b = play_fixed(
                        cpp, json_copy, snap_path, args.restore_steps)
                except subprocess.TimeoutExpired:
                    fails.append("restore_timeout")
                    rc_a = rc_b = None
                    out_a = out_b = b""
                    err_a = err_b = b"x"
                print("RESTORE A rc=%s bytes=%d sha256=%s B rc=%s bytes=%d "
                      "sha256=%s equivalent=%s"
                      % (rc_a, len(out_a), sha256_hex(out_a), rc_b,
                         len(out_b), sha256_hex(out_b), out_a == out_b))
                if rc_a != 0 or rc_b != 0:
                    fails.append("restore_rc")
                if err_a or err_b:
                    fails.append("restore_stderr")
                if out_a != out_b:
                    fails.append("restore_diverged")
                if not out_a:
                    fails.append("restore_empty_output")
    status = "PASS" if not fails else "FAIL (%s)" % ",".join(fails)
    print("QA_INK_HARNESS book=%s %s" % (args.book, status))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
