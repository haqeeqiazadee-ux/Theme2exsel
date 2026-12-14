"""NL-LOC-SECOND-DRAFT-20260925: independent second drafts of the nl_NL theme strings via the
RunPod Ollama pod (config/ollama_pod.json), to measure agreement against the primary (Opus) draft.

Draft A: gemma3:27b via /api/chat. Style guide + termbase in the system prompt. Placeholders are
masked as tokens (T1, T2, ...) before the call and unmasked (and verified present) on return.
Batches of ~20 segments per call, JSON in/out.

Draft B: translategemma:27b via /api/generate. One plain prompt per string, no masking, no style
guide -- this measures what the raw pod model does unaided (honest quality signal for the gate
failure rate), not a curated translation.

For every string: normalised edit distance (Levenshtein / max(len_a, len_b)) opus-vs-A and A-vs-B.
  agree:    both distances <= 0.25
  disagree: either distance >= 0.5
  minor:    everything else

Gate checks: scripts/localisation/check_po.py's `check()` is imported and run over full A and B
.po files (built from the pot + each draft) when importable; counts are reported as-is, including
on the un-curated draft B, per the card ("measurement of pod draft quality -- report it honestly").

Outputs (new files only; never touches the existing draft/review files in this folder):
  research/localisation/theme-strings/nl_NL.second-draft.po       (draft A, full valid .po)
  research/localisation/theme-strings/nl_NL.disagreement.json     (aggregate summary)
  research/localisation/theme-strings/nl_NL.disagreement-review.csv (per-string, sorted worst-first)

Usage: python second_draft.py --locale nl_NL [--workers-a 3] [--workers-b 6] [--limit N]
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import csv
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import polib

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    BRACE_RE, DEFAULT_POT, OUT, PRINTF_RE, ROOT, entry_key, load_check_config, load_pot_json, locale_files, receipt,
    rel, sha256_file,
)
from draft_translations import load_termbase  # noqa: E402

try:
    from check_po import check as run_gate_check
except Exception as exc:  # pragma: no cover - degrade rather than crash
    run_gate_check = None
    IMPORT_ERROR = str(exc)
else:
    IMPORT_ERROR = ""

POD_CFG_PATH = ROOT / "config" / "ollama_pod.json"
TOKEN_RE = re.compile(f"(?:{PRINTF_RE.pattern})|(?:{BRACE_RE.pattern})")
MASK_TOKEN_RE = re.compile(r"T(\d+)")
CHAT_BATCH = 20
CHAT_TIMEOUT_S = 180
GEN_TIMEOUT_S = 180
MAX_RETRIES = 1


# --------------------------------------------------------------------------------- placeholder masking

def mask_text(text: str) -> tuple[str, dict[str, str]]:
    """Replace each printf/{brace} placeholder with a distinct ⟦Tn⟧ token, left to right."""
    matches = list(TOKEN_RE.finditer(text))
    if not matches:
        return text, {}
    mapping: dict[str, str] = {}
    parts: list[str] = []
    last = 0
    for i, m in enumerate(matches, 1):
        token = f"⟦T{i}⟧"
        mapping[token] = m.group(0)
        parts.append(text[last:m.start()])
        parts.append(token)
        last = m.end()
    parts.append(text[last:])
    return "".join(parts), mapping


def unmask_text(text: str, mapping: dict[str, str]) -> tuple[str, bool]:
    """Restore tokens to their original placeholders. Returns (text, all_tokens_present)."""
    ok = all(token in text for token in mapping)
    for token, orig in mapping.items():
        text = text.replace(token, orig)
    return text, ok


# --------------------------------------------------------------------------------- edit distance

def levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
        prev = cur
    return prev[-1]


def norm_dist(a: str, b: str) -> float:
    a, b = a or "", b or ""
    denom = max(len(a), len(b), 1)
    return levenshtein(a, b) / denom


def classify(d_opus_a: float, d_a_b: float) -> str:
    if d_opus_a >= 0.5 or d_a_b >= 0.5:
        return "disagree"
    if d_opus_a <= 0.25 and d_a_b <= 0.25:
        return "agree"
    return "minor"


# --------------------------------------------------------------------------------- Ollama HTTP calls (no ollama_client.py)

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0 Safari/537.36"


def ollama_post(endpoint: str, path: str, payload: dict, timeout: int) -> tuple[dict, float]:
    # The RunPod Cloudflare proxy 403s (error 1010) on urllib's default User-Agent; use a browser UA.
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(endpoint.rstrip("/") + path, data=body,
                                  headers={"Content-Type": "application/json", "User-Agent": UA}, method="POST")
    t0 = time.monotonic()
    last_exc: Exception | None = None
    for attempt in range(MAX_RETRIES + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return data, time.monotonic() - t0
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:  # pragma: no cover
            last_exc = exc
            if attempt < MAX_RETRIES:
                time.sleep(2)
    raise RuntimeError(f"ollama call failed after {MAX_RETRIES + 1} attempts: {last_exc}")


def chat_call(endpoint: str, model: str, system: str, user: str, timeout: int) -> tuple[str, float]:
    payload = {"model": model, "stream": False, "format": "json",
               "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    data, elapsed = ollama_post(endpoint, "/api/chat", payload, timeout)
    return data.get("message", {}).get("content", ""), elapsed


def generate_call(endpoint: str, model: str, prompt: str, timeout: int) -> tuple[str, float]:
    payload = {"model": model, "stream": False, "prompt": prompt}
    data, elapsed = ollama_post(endpoint, "/api/generate", payload, timeout)
    return data.get("response", ""), elapsed


# --------------------------------------------------------------------------------- units

def build_units(segments: list[dict]) -> list[dict]:
    """One unit per translatable text: singular msgid, plus msgid_plural for plural entries."""
    units = []
    for seg in segments:
        units.append({"unit_id": f"{seg['key']}::0", "key": seg["key"], "form": 0, "text": seg["msgid"]})
        if seg.get("msgid_plural"):
            units.append({"unit_id": f"{seg['key']}::1", "key": seg["key"], "form": 1, "text": seg["msgid_plural"]})
    return units


# --------------------------------------------------------------------------------- draft A (gemma3:27b, chat, batched, masked)

def draft_a_system_prompt(style_text: str, termbase_tsv: str) -> str:
    style_body = style_text.split("```check-config")[0].strip()
    return (
        "You are translating WordPress/WooCommerce theme UI strings from English to Dutch (nl-NL) "
        "for a B2B IT-hardware trade store. Follow this style guide exactly:\n\n" + style_body +
        "\n\nTermbase (id, English, Dutch, ...):\n" + termbase_tsv +
        "\n\nRules for this task:\n"
        "- Placeholder tokens that look like ⟦T1⟧, ⟦T2⟧ etc. are opaque and MUST be "
        "copied into your translation verbatim, unchanged, in a grammatically sensible position. Never "
        "translate, alter or drop them.\n"
        "- You will receive a JSON array of {\"id\": str, \"text\": str}. Reply with ONLY a single JSON "
        "object mapping each id to its Dutch translation string. No commentary, no markdown fences."
    )


def draft_a_run(endpoint: str, model: str, system: str, units: list[dict], workers: int) -> tuple[dict[str, str], list[float], int]:
    masked: dict[str, str] = {}
    mappings: dict[str, dict[str, str]] = {}
    for u in units:
        m_text, mapping = mask_text(u["text"])
        masked[u["unit_id"]] = m_text
        mappings[u["unit_id"]] = mapping

    ids = [u["unit_id"] for u in units]
    batches = [ids[i:i + CHAT_BATCH] for i in range(0, len(ids), CHAT_BATCH)]

    def do_batch(batch_ids: list[str]) -> tuple[dict[str, str], float, int]:
        user = json.dumps([{"id": bid, "text": masked[bid]} for bid in batch_ids], ensure_ascii=False)
        try:
            content, elapsed = chat_call(endpoint, model, system, user, CHAT_TIMEOUT_S)
            parsed = json.loads(content)
            if not isinstance(parsed, dict):
                raise ValueError("chat response was not a JSON object")
        except Exception as exc:
            return {bid: "" for bid in batch_ids}, 0.0, 1
        return parsed, elapsed, 0

    results: dict[str, str] = {}
    latencies: list[float] = []
    errors = 0
    with cf.ThreadPoolExecutor(max_workers=workers) as ex:
        for parsed, elapsed, err in ex.map(do_batch, batches):
            results.update(parsed)
            if elapsed:
                latencies.append(elapsed)
            errors += err

    mismatches = 0
    final: dict[str, str] = {}
    for uid in ids:
        raw = results.get(uid, "") or ""
        text, ok = unmask_text(raw, mappings[uid])
        if not ok:
            mismatches += 1
        final[uid] = text
    receipt("draft-a", model=model, units=len(ids), batches=len(batches), errors=errors,
             placeholder_mismatches=mismatches)
    return final, latencies, errors


# --------------------------------------------------------------------------------- draft B (translategemma:27b, generate, plain, per string)

def draft_b_run(endpoint: str, model: str, units: list[dict], workers: int) -> tuple[dict[str, str], list[float], int]:
    def do_one(u: dict) -> tuple[str, str, float, int]:
        prompt = f"Translate the following English UI text to natural Dutch (nl-NL). Reply with only the Dutch translation, nothing else.\n\n{u['text']}"
        try:
            resp, elapsed = generate_call(endpoint, model, prompt, GEN_TIMEOUT_S)
            return u["unit_id"], resp.strip(), elapsed, 0
        except Exception:
            return u["unit_id"], "", 0.0, 1

    results: dict[str, str] = {}
    latencies: list[float] = []
    errors = 0
    with cf.ThreadPoolExecutor(max_workers=workers) as ex:
        for uid, text, elapsed, err in ex.map(do_one, units):
            results[uid] = text
            if elapsed:
                latencies.append(elapsed)
            errors += err
    receipt("draft-b", model=model, units=len(units), errors=errors)
    return results, latencies, errors


# --------------------------------------------------------------------------------- po assembly + gate

def build_po(cfg: dict, segments: list[dict], values: dict[str, str]) -> polib.POFile:
    po = polib.POFile()
    po.metadata = {
        "Content-Type": "text/plain; charset=UTF-8", "Language": cfg["locale"],
        "Plural-Forms": cfg["plural_forms"], "X-Register": cfg["register"],
    }
    for seg in segments:
        if seg.get("msgid_plural"):
            plural = {0: values.get(f"{seg['key']}::0", ""), 1: values.get(f"{seg['key']}::1", "")}
            entry = polib.POEntry(msgid=seg["msgid"], msgid_plural=seg["msgid_plural"], msgstr_plural=plural,
                                   flags=["php-format"] if seg["placeholders"][0] else [])
        else:
            entry = polib.POEntry(msgid=seg["msgid"], msgstr=values.get(f"{seg['key']}::0", ""),
                                   flags=["php-format"] if seg["placeholders"][0] else [])
        po.append(entry)
    return po


def gate_report(cfg: dict, pot: dict, termbase: list[dict], po: polib.POFile, tmp_path: Path) -> dict:
    if run_gate_check is None:
        return {"available": False, "error": IMPORT_ERROR}
    po.save(str(tmp_path))
    report = run_gate_check(tmp_path, pot, cfg, termbase)
    s = report["summary"]
    total = max(s["entries"], 1)
    return {"available": True, "verdict": s["verdict"], "entries": s["entries"], "failures": s["failures"],
            "failure_rate": round(s["failures"] / total, 4), "warnings": s["warnings"],
            "failures_by_check": s["failures_by_check"]}


# --------------------------------------------------------------------------------- main

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--locale", default="nl_NL")
    ap.add_argument("--workers-a", type=int, default=3)
    ap.add_argument("--workers-b", type=int, default=6)
    ap.add_argument("--limit", type=int, default=0, help="debug: cap number of pot segments")
    ap.add_argument("--pot-json", type=Path, default=None,
                     help="pot.json to compare against (default: the current theme SOURCE pot's, "
                          f"{OUT / f'{DEFAULT_POT.stem}.pot.json'} -- NOT a stale packaged-zip snapshot)")
    args = ap.parse_args(argv)

    files = locale_files(args.locale)
    cfg = load_check_config(files["style"])
    termbase = load_termbase(files["termbase"])
    pot_json_path = args.pot_json or OUT / f"{DEFAULT_POT.stem}.pot.json"
    if not pot_json_path.is_file():
        sys.exit(f"missing {pot_json_path} -- run extract_pot.py (or run_theme_strings.py) first "
                  "to generate the current pot.json before comparing drafts against it")
    pot = load_pot_json(pot_json_path)
    segments = pot["segments"]
    if args.limit:
        segments = segments[: args.limit]
        pot = {**pot, "segments": segments}

    pod_cfg = json.loads(POD_CFG_PATH.read_text(encoding="utf-8"))
    endpoint = pod_cfg["endpoint"]
    model_a, model_b = "gemma3:27b", "translategemma:27b"

    opus_records = {}
    for line in files["style"].parent.glob("drafter_opus_*.jsonl"):
        for ln in line.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                rec = json.loads(ln)
                opus_records[rec["msgid"]] = rec

    def opus_text(seg: dict, form: int) -> str:
        rec = opus_records.get(seg["msgid"])
        if not rec:
            return ""
        if "msgstr_plural" in rec:
            return rec["msgstr_plural"][form] if form < len(rec["msgstr_plural"]) else ""
        return rec.get("msgstr", "") if form == 0 else ""

    units = build_units(segments)
    receipt("units", total=len(units), segments=len(segments))

    style_text = files["style"].read_text(encoding="utf-8")
    termbase_tsv = files["termbase"].read_text(encoding="utf-8")
    system_a = draft_a_system_prompt(style_text, termbase_tsv)

    t0 = time.monotonic()
    a_values, a_lat, a_err = draft_a_run(endpoint, model_a, system_a, units, args.workers_a)
    a_wall = time.monotonic() - t0

    t0 = time.monotonic()
    b_values, b_lat, b_err = draft_b_run(endpoint, model_b, units, args.workers_b)
    b_wall = time.monotonic() - t0

    # --- per-string comparison (singular form only, for readability; plural noted in text)
    rows = []
    for seg in segments:
        key = seg["key"]
        opus_s = opus_text(seg, 0)
        a_s = a_values.get(f"{key}::0", "")
        b_s = b_values.get(f"{key}::0", "")
        d_opus_a = norm_dist(opus_s, a_s)
        d_a_b = norm_dist(a_s, b_s)
        cls = classify(d_opus_a, d_a_b)
        row = {"key": key, "msgid": seg["msgid"], "opus_draft": opus_s, "draft_a": a_s, "draft_b": b_s,
               "dist_opus_a": round(d_opus_a, 4), "dist_a_b": round(d_a_b, 4), "classification": cls,
               "score": round(max(d_opus_a, d_a_b), 4)}
        if seg.get("msgid_plural"):
            row["msgid_plural"] = seg["msgid_plural"]
            row["opus_draft_plural"] = opus_text(seg, 1)
            row["draft_a_plural"] = a_values.get(f"{key}::1", "")
            row["draft_b_plural"] = b_values.get(f"{key}::1", "")
        rows.append(row)

    counts = {"total": len(rows), "agree": sum(1 for r in rows if r["classification"] == "agree"),
              "minor": sum(1 for r in rows if r["classification"] == "minor"),
              "disagree": sum(1 for r in rows if r["classification"] == "disagree")}

    # --- gate checks on full A / B po files
    scratch = Path(sys.argv[0]).resolve().parent / "__scratch__"
    scratch.mkdir(exist_ok=True)
    po_a = build_po(cfg, segments, a_values)
    po_b = build_po(cfg, segments, b_values)
    gate_a = gate_report(cfg, pot, termbase, po_a, scratch / "second_draft_a.po")
    gate_b = gate_report(cfg, pot, termbase, po_b, scratch / "second_draft_b.po")
    for f in (scratch / "second_draft_a.po", scratch / "second_draft_b.po"):
        f.unlink(missing_ok=True)
    scratch.rmdir()

    # --- write draft A as the second-draft .po (the curated independent draft)
    out_po = OUT / f"{args.locale}.second-draft.po"
    po_a.metadata.update({
        "Project-Id-Version": f"theme2exsel {pot.get('theme_version', 'unknown')}",
        "Report-Msgid-Bugs-To": "admin@fairfields.shop",
        "PO-Revision-Date": time.strftime("%Y-%m-%d %H:%M+0000", time.gmtime()),
        "Last-Translator": "pod-draft (gemma3:27b, /api/chat); native review pending",
        "Language-Team": "nl_NL native review pending", "MIME-Version": "1.0",
        "Content-Transfer-Encoding": "8bit", "X-Domain": "theme2exsel",
        "X-Generator": "scripts/localisation/second_draft.py", "X-Register": cfg["register"],
        "X-Pot-Sha256": pot.get("pot_sha256", ""), "X-Note": "Independent second draft for disagreement QA; not the primary draft.",
    })
    for k in ("Project-Id-Version", "Report-Msgid-Bugs-To", "PO-Revision-Date", "Last-Translator", "Language-Team",
              "MIME-Version", "Content-Transfer-Encoding", "X-Domain", "X-Generator", "X-Pot-Sha256", "X-Note"):
        po_a.metadata.setdefault(k, "")
    po_a.header = "theme2exsel nl_NL SECOND DRAFT (gemma3:27b pod) -- for disagreement QA against the primary draft. Not reviewed."
    po_a.save(str(out_po))

    # --- CSV, sorted worst-first
    csv_path = OUT / f"{args.locale}.disagreement-review.csv"
    fieldnames = ["score", "classification", "dist_opus_a", "dist_a_b", "key", "msgid", "opus_draft", "draft_a",
                  "draft_b", "msgid_plural", "opus_draft_plural", "draft_a_plural", "draft_b_plural"]
    rows_sorted = sorted(rows, key=lambda r: r["score"], reverse=True)
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        for r in rows_sorted:
            w.writerow(r)

    # --- JSON summary
    def lat_stats(latencies: list[float]) -> dict:
        if not latencies:
            return {"calls": 0, "avg_s": 0.0, "total_s": 0.0}
        return {"calls": len(latencies), "avg_s": round(sum(latencies) / len(latencies), 3),
                "total_s": round(sum(latencies), 3)}

    summary = {
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "locale": args.locale,
        "pod": {"endpoint": endpoint, "pod_id": pod_cfg.get("pod_id")},
        "counts": counts,
        "gate": {"draft_a": {"model": model_a, **gate_a}, "draft_b": {"model": model_b, **gate_b}},
        "latency": {
            "draft_a": {"model": model_a, "wall_s": round(a_wall, 3), "errors": a_err, **lat_stats(a_lat)},
            "draft_b": {"model": model_b, "wall_s": round(b_wall, 3), "errors": b_err, **lat_stats(b_lat)},
        },
        "files": {
            "second_draft_po": rel(out_po), "csv": rel(csv_path),
            "primary_draft_po": "research/localisation/theme-strings/nl_NL.draft.po",
        },
    }
    json_path = OUT / f"{args.locale}.disagreement.json"
    json_path.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")

    receipt("second-draft", locale=args.locale, total=counts["total"], agree=counts["agree"],
             minor=counts["minor"], disagree=counts["disagree"],
             gate_a=f"{gate_a.get('failures', '?')}/{gate_a.get('entries', '?')}",
             gate_b=f"{gate_b.get('failures', '?')}/{gate_b.get('entries', '?')}",
             po=rel(out_po), csv=rel(csv_path), json=rel(json_path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
