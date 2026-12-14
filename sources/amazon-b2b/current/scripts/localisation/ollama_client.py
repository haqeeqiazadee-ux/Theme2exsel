"""GPU drafting engine client for the localisation pipeline (language-agnostic).

Talks to the remote Ollama pod (config/ollama_pod.json) so the LANGUAGE WORK runs on
the pod's GPU, not on Claude tokens: this module only ships requests, parses JSON,
masks/restores tokens that must never be translated, and caches every draft in a
local sqlite translation memory so a re-run costs nothing.

Two models, two call shapes (per the pod's Ollama HTTP API):
  gemma3:27b        - POST /api/chat, system prompt + JSON-in/JSON-out batches of
                       segments (primary drafter).
  translategemma:27b - POST /api/generate, plain prompt, ONE segment at a time, no
                       system prompt, input capped at ~2K tokens (second opinion, used
                       to compute a disagreement score against the primary draft).

Public API (importable):
  draft(segments, locale, style_md, termbase_rows, tm_rows, model=..., ...) -> list[dict]
  second_draft(segments, locale, model=..., ...) -> list[dict]
  disagreement(a, b) -> float                      # normalised edit distance in [0, 1]
  mask_text(text, dnt_tokens) -> (masked, restore_map)
  unmask_text(masked, restore_map) -> str

CLI:
  python ollama_client.py --selftest       # 5 fixed strings; checks the mask round-trip

Every segment dict in `segments` needs at least {"id": str, "text": str}; "context"
and "msgid_plural" are optional. The return list has one dict per input id:
  {"id", "source", "nl", "plural", "article", "keep_english", "confidence",
   "model", "cache_hit", "mask_ok", "raw"}
Failed segments (JSON parse exhausted retries, mask round-trip failed) get
"nl": None and "error": "<reason>" instead of "nl"/"plural"/etc.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import hashlib
import json
import re
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any

import requests

for _stream in (sys.stdout, sys.stderr):  # Windows consoles default to cp1252; force utf-8 for the mask glyphs
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
POD_CONFIG_PATH = ROOT / "config" / "ollama_pod.json"
DEFAULT_TM_DB = ROOT / "research" / "localisation" / "theme-strings" / "tm_ollama.sqlite"

PRIMARY_MODEL = "gemma3:27b"
SECOND_MODEL = "translategemma:27b"
BATCH_SIZE = 20
MAX_CONCURRENCY = 3
MAX_RETRIES = 3
REQUEST_TIMEOUT_S = 180
RETRY_BACKOFF_S = 2.0
BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 Chrome/128 Safari/537.36 theme2exsel-build/1.2"
)

MASK_TOKEN_RE = re.compile(r"⟦T(\d+)⟧")  # matches literal T1.. tokens
PRINTF_RE = re.compile(r"%(?:(\d+)\$)?[-+ 0#']*\d*(?:\.\d+)?[bcdeEfFgGosuxX]")
BRACE_RE = re.compile(r"\{[A-Za-z_][A-Za-z0-9_]*\}")
TAG_RE = re.compile(r"</?[A-Za-z][A-Za-z0-9]*\b[^>]*>")
# alphanumeric model/SKU-shaped tokens: mixes letters and digits, e.g. RTX4090, DDR5-6000, iPhone13.
MODEL_SKU_RE = re.compile(r"\b(?=[A-Za-z0-9-]*\d)(?=[A-Za-z0-9-]*[A-Za-z])[A-Za-z][A-Za-z0-9-]{2,}\b")


def _mask_token(n: int) -> str:
    return f"⟦T{n}⟧"


def receipt(stage: str, **fields: Any) -> str:
    """One receipt line per call, printed to stdout (Token Economy rule 2)."""
    parts = " ".join(f"{k}={v}" for k, v in fields.items())
    line = f"[ollama_client:{stage}] {parts}"
    print(line)
    return line


def load_pod_config(path: Path = POD_CONFIG_PATH) -> dict:
    cfg = json.loads(path.read_text(encoding="utf-8"))
    if not cfg.get("endpoint"):
        sys.exit(f"ollama pod config missing endpoint: {path}")
    return cfg


# --------------------------------------------------------------------- masking
def mask_text(text: str, dnt_tokens: list[str] | None = None) -> tuple[str, dict[str, str]]:
    """Replace placeholders, HTML tags, DNT/brand tokens and model/SKU-shaped tokens
    with ordered ``⟦Tn⟧`` markers so the LLM cannot alter them. Returns (masked_text,
    {marker: original}). Longer/DNT matches are masked before generic model/SKU tokens
    so a brand token is never re-masked as a lower-priority hit."""
    restore: dict[str, str] = {}
    counter = [0]

    def _replace(pattern: re.Pattern, s: str) -> str:
        def sub(m: re.Match) -> str:
            counter[0] += 1
            marker = _mask_token(counter[0])
            restore[marker] = m.group(0)
            return marker
        return pattern.sub(sub, s)

    masked = text
    masked = _replace(PRINTF_RE, masked)
    masked = _replace(TAG_RE, masked)
    masked = _replace(BRACE_RE, masked)
    if dnt_tokens:
        dnt_sorted = sorted({t for t in dnt_tokens if t}, key=len, reverse=True)
        if dnt_sorted:
            dnt_re = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(t) for t in dnt_sorted) + r")(?!\w)")
            masked = _replace(dnt_re, masked)
    masked = _replace(MODEL_SKU_RE, masked)
    return masked, restore


def unmask_text(masked: str, restore: dict[str, str]) -> str:
    def sub(m: re.Match) -> str:
        marker = m.group(0)
        return restore.get(marker, marker)
    return MASK_TOKEN_RE.sub(sub, masked)


def mask_roundtrip_ok(original: str, masked: str, restore: dict[str, str]) -> bool:
    """The masked text, once unmasked, must reproduce the original exactly, and every
    marker minted during masking must still be present (nothing) unmasked/dropped."""
    if unmask_text(masked, restore) != original:
        return False
    markers_in_masked = set(MASK_TOKEN_RE.findall(masked))
    markers_minted = {re.match(r"⟦T(\d+)⟧", k).group(1) for k in restore}
    return markers_in_masked == markers_minted


def markers_present(text: str, restore: dict[str, str]) -> bool:
    """After the model returns a translation, every mask marker we sent must still be
    present verbatim (brands/models/placeholders were not paraphrased or dropped)."""
    return all(marker in text for marker in restore)


# --------------------------------------------------------------------- edit distance
def _levenshtein(a: str, b: str) -> int:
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
            cost = 0 if ca == cb else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
        prev = cur
    return prev[-1]


def disagreement(a: str | None, b: str | None) -> float:
    """Normalised edit distance in [0, 1]; 0 = identical, 1 = maximally different.
    Two empty/None strings disagree by definition (nothing to compare)."""
    a, b = (a or "").strip().lower(), (b or "").strip().lower()
    if not a and not b:
        return 1.0
    dist = _levenshtein(a, b)
    return dist / max(len(a), len(b), 1)


# --------------------------------------------------------------------- TM cache
def _tm_key(source: str, context: str, locale: str, style_ver: str, termbase_ver: str, model: str) -> str:
    raw = "|".join([source, context or "", locale, style_ver or "", termbase_ver or "", model])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _tm_connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(db_path), timeout=30)
    con.execute("""
        CREATE TABLE IF NOT EXISTS tm (
            key TEXT PRIMARY KEY,
            source TEXT NOT NULL,
            context TEXT,
            locale TEXT NOT NULL,
            style_ver TEXT,
            termbase_ver TEXT,
            model TEXT NOT NULL,
            nl TEXT,
            plural TEXT,
            article TEXT,
            keep_english INTEGER,
            confidence REAL,
            mask_ok INTEGER,
            error TEXT,
            raw_json TEXT,
            created_utc TEXT NOT NULL
        )
    """)
    con.commit()
    return con


def _tm_get(con: sqlite3.Connection, key: str) -> dict | None:
    row = con.execute(
        "SELECT nl, plural, article, keep_english, confidence, mask_ok, error, raw_json FROM tm WHERE key = ?",
        (key,),
    ).fetchone()
    if row is None:
        return None
    nl, plural, article, keep_english, confidence, mask_ok, error, raw_json = row
    return {
        "nl": nl, "plural": plural, "article": article,
        "keep_english": bool(keep_english) if keep_english is not None else None,
        "confidence": confidence, "mask_ok": bool(mask_ok) if mask_ok is not None else None,
        "error": error, "raw": json.loads(raw_json) if raw_json else {},
    }


def _tm_put(tm_db_path: Path, key: str, source: str, context: str, locale: str, style_ver: str,
            termbase_ver: str, model: str, result: dict) -> None:
    """Opens its own short-lived connection: called from worker threads, and sqlite3
    connections are not shareable across threads."""
    con = _tm_connect(tm_db_path)
    try:
        con.execute(
            """INSERT OR REPLACE INTO tm
               (key, source, context, locale, style_ver, termbase_ver, model, nl, plural, article,
                keep_english, confidence, mask_ok, error, raw_json, created_utc)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (key, source, context, locale, style_ver, termbase_ver, model,
             result.get("nl"), result.get("plural"), result.get("article"),
             int(bool(result.get("keep_english"))) if result.get("keep_english") is not None else None,
             result.get("confidence"), int(bool(result.get("mask_ok"))) if result.get("mask_ok") is not None else None,
             result.get("error"), json.dumps(result.get("raw", {}), ensure_ascii=False),
             time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())),
        )
        con.commit()
    finally:
        con.close()


# --------------------------------------------------------------------- HTTP
def _post(cfg: dict, path: str, payload: dict) -> dict:
    url = cfg["endpoint"].rstrip("/") + path
    last_err: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = requests.post(
                url,
                json=payload,
                headers={"User-Agent": BROWSER_USER_AGENT, "Accept": "application/json"},
                timeout=REQUEST_TIMEOUT_S,
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:  # noqa: BLE001 - network/JSON errors both retry the same way
            last_err = exc
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_BACKOFF_S * attempt)
    raise RuntimeError(f"POST {path} failed after {MAX_RETRIES} attempts: {last_err}")


def _extract_json_object(text: str) -> dict:
    """Strict-ish parse: strip ``` fences the model likes to wrap JSON in, then
    json.loads; on failure fall back to the outermost {...} span."""
    stripped = text.strip()
    fence = re.match(r"^```(?:json)?\s*\n(.*)\n```\s*$", stripped, re.S)
    if fence:
        stripped = fence.group(1)
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        start, end = stripped.find("{"), stripped.rfind("}")
        if start != -1 and end != -1 and end > start:
            return json.loads(stripped[start:end + 1])
        raise


# --------------------------------------------------------------------- prompts
SYSTEM_TEMPLATE = """You are translating short e-commerce terms (product category names, spec attribute \
names and attribute values) from English to {locale}. Follow this style guide exactly:

{style_md}

Termbase (these Dutch translations are MANDATORY when a term matches; never invent a different \
translation for a term listed here):
{termbase_block}

Return ONLY a JSON object, no prose, no markdown fences. For every input key return an object:
{{"nl": "<Dutch translation>", "plural": "<Dutch plural, or empty if not a noun>", \
"article": "<de|het|empty>", "keep_english": <true|false>, "confidence": <0..1 float>}}
Never translate text inside ⟦T1⟧-style bracket markers; copy them through unchanged. \
Keep compounds as one Dutch word. Use sentence case, never Title Case."""


def _termbase_block(termbase_rows: list[dict], limit: int = 60) -> str:
    lines = []
    for row in termbase_rows[:limit]:
        en = row.get("en", "").strip()
        nl = row.get("nl", "").strip()
        if en and nl:
            lines.append(f"- {en} -> {nl}")
    return "\n".join(lines) if lines else "(none matched)"


def _relevant_termbase(text: str, termbase_rows: list[dict]) -> list[dict]:
    low = text.lower()
    hits = [row for row in termbase_rows if row.get("en", "").lower() and row["en"].lower() in low]
    return hits or termbase_rows[:0]


# --------------------------------------------------------------------- draft()
def draft(segments: list[dict], locale: str, style_md: str, termbase_rows: list[dict],
          tm_rows: list[dict] | None = None, model: str = PRIMARY_MODEL, style_ver: str = "",
          termbase_ver: str = "", dnt_tokens: list[str] | None = None, batch_size: int = BATCH_SIZE,
          concurrency: int = MAX_CONCURRENCY, tm_db_path: Path = DEFAULT_TM_DB,
          pod_config: dict | None = None) -> list[dict]:
    """Draft `segments` (each {"id","text",...}) into `locale` with gemma3, seeding
    from and writing to the local TM cache. tm_rows is accepted for interface parity
    (exact TM seeds are applied by the CALLER, same convention as draft_translations.py's
    stage 3 - this function is the LLM drafter, not the seed lookup)."""
    del tm_rows  # interface parity with the theme-string pipeline; seeds applied by caller
    cfg = pod_config or load_pod_config()
    con = _tm_connect(tm_db_path)
    results: dict[str, dict] = {}
    todo: list[dict] = []
    cache_hits = 0
    for seg in segments:
        key = _tm_key(seg["text"], seg.get("context", ""), locale, style_ver, termbase_ver, model)
        cached = _tm_get(con, key)
        if cached is not None:
            results[seg["id"]] = {**cached, "id": seg["id"], "source": seg["text"], "model": model, "cache_hit": True}
            cache_hits += 1
        else:
            todo.append(seg)

    batches = [todo[i:i + batch_size] for i in range(0, len(todo), batch_size)]

    def run_batch(batch: list[dict]) -> None:
        masks = {}
        payload_segments = {}
        for seg in batch:
            masked, restore = mask_text(seg["text"], dnt_tokens)
            masks[seg["id"]] = (seg["text"], masked, restore)
            payload_segments[seg["id"]] = masked
        term_rows = _relevant_termbase(" ".join(payload_segments.values()), termbase_rows) or termbase_rows[:40]
        system = SYSTEM_TEMPLATE.format(locale=locale, style_md=style_md[:6000],
                                         termbase_block=_termbase_block(term_rows))
        user = "Translate each value in this JSON object:\n" + json.dumps(payload_segments, ensure_ascii=False)
        parsed: dict = {}
        error = None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                resp = _post(cfg, "/api/chat", {
                    "model": model, "stream": False,
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                    "options": {"temperature": 0.1, "num_ctx": 8192},
                })
                parsed = _extract_json_object(resp["message"]["content"])
                if not isinstance(parsed, dict) or not set(payload_segments) <= set(parsed):
                    raise ValueError(f"missing keys: {set(payload_segments) - set(parsed)}")
                error = None
                break
            except Exception as exc:  # noqa: BLE001
                error = str(exc)
                if attempt < MAX_RETRIES:
                    time.sleep(RETRY_BACKOFF_S * attempt)
        for seg_id, (source, masked_text, restore) in masks.items():
            entry = parsed.get(seg_id) if isinstance(parsed, dict) else None
            if entry is None:
                result = {"nl": None, "plural": None, "article": None, "keep_english": None,
                          "confidence": None, "mask_ok": None, "error": error or "no entry in response", "raw": {}}
            else:
                nl_raw = str(entry.get("nl", "") or "")
                mask_ok = markers_present(nl_raw, restore)
                nl_final = unmask_text(nl_raw, restore) if mask_ok else nl_raw
                result = {
                    "nl": nl_final,
                    "plural": unmask_text(str(entry.get("plural", "") or ""), restore),
                    "article": entry.get("article") or "",
                    "keep_english": bool(entry.get("keep_english", False)),
                    "confidence": float(entry.get("confidence", 0.0) or 0.0),
                    "mask_ok": mask_ok,
                    "error": None if mask_ok else "mask markers dropped or altered by model",
                    "raw": entry,
                }
            key = _tm_key(source, next((s.get("context", "") for s in batch if s["id"] == seg_id), ""),
                          locale, style_ver, termbase_ver, model)
            context = next((s.get("context", "") for s in batch if s["id"] == seg_id), "")
            _tm_put(tm_db_path, key, source, context, locale, style_ver, termbase_ver, model, result)
            results[seg_id] = {**result, "id": seg_id, "source": source, "model": model, "cache_hit": False}

    if batches:
        with cf.ThreadPoolExecutor(max_workers=min(concurrency, max(1, len(batches)))) as pool:
            list(pool.map(run_batch, batches))
    con.close()
    receipt("draft", model=model, locale=locale, segments=len(segments), cache_hits=cache_hits,
            drafted=len(todo), batches=len(batches))
    return [results[seg["id"]] for seg in segments]


# --------------------------------------------------------------------- second_draft()
def second_draft(segments: list[dict], locale: str, model: str = SECOND_MODEL, style_ver: str = "",
                  termbase_ver: str = "", dnt_tokens: list[str] | None = None,
                  concurrency: int = MAX_CONCURRENCY, tm_db_path: Path = DEFAULT_TM_DB,
                  pod_config: dict | None = None) -> list[dict]:
    """Second opinion via translategemma: one segment per call (its plain-prompt format
    carries no batching contract), masked/cached the same way as draft()."""
    cfg = pod_config or load_pod_config()
    con = _tm_connect(tm_db_path)
    results: dict[str, dict] = {}
    todo: list[dict] = []
    cache_hits = 0
    for seg in segments:
        key = _tm_key(seg["text"], seg.get("context", ""), locale, style_ver, termbase_ver, model)
        cached = _tm_get(con, key)
        if cached is not None:
            results[seg["id"]] = {**cached, "id": seg["id"], "source": seg["text"], "model": model, "cache_hit": True}
            cache_hits += 1
        else:
            todo.append(seg)

    lang_name = {"nl": "Dutch", "nl_NL": "Dutch"}.get(locale, locale)

    def run_one(seg: dict) -> None:
        masked, restore = mask_text(seg["text"], dnt_tokens)
        prompt = f"Translate the following English text to {lang_name}:\n{masked}"
        error = None
        nl_raw = ""
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                resp = _post(cfg, "/api/generate", {
                    "model": model, "prompt": prompt, "stream": False,
                    "options": {"temperature": 0.1, "num_ctx": 8192},
                })
                nl_raw = str(resp.get("response", "")).strip()
                error = None
                break
            except Exception as exc:  # noqa: BLE001
                error = str(exc)
                if attempt < MAX_RETRIES:
                    time.sleep(RETRY_BACKOFF_S * attempt)
        mask_ok = markers_present(nl_raw, restore) if nl_raw else False
        nl_final = unmask_text(nl_raw, restore) if mask_ok else nl_raw
        result = {"nl": nl_final or None, "plural": None, "article": None, "keep_english": None,
                  "confidence": None, "mask_ok": mask_ok, "error": error if not nl_raw else None,
                  "raw": {"response": nl_raw}}
        key = _tm_key(seg["text"], seg.get("context", ""), locale, style_ver, termbase_ver, model)
        _tm_put(tm_db_path, key, seg["text"], seg.get("context", ""), locale, style_ver, termbase_ver, model, result)
        results[seg["id"]] = {**result, "id": seg["id"], "source": seg["text"], "model": model, "cache_hit": False}

    if todo:
        with cf.ThreadPoolExecutor(max_workers=min(concurrency, max(1, len(todo)))) as pool:
            list(pool.map(run_one, todo))
    con.close()
    receipt("second_draft", model=model, locale=locale, segments=len(segments), cache_hits=cache_hits,
            drafted=len(todo))
    return [results[seg["id"]] for seg in segments]


# --------------------------------------------------------------------- selftest
SELFTEST_CASES = [
    {"id": "s1", "text": "Wireless Mouse"},
    {"id": "s2", "text": "Storage capacity"},
    {"id": "s3", "text": "Please contact %1$s about the RTX4090 order"},
    {"id": "s4", "text": "See <b>WooCommerce</b> settings"},
    {"id": "s5", "text": "USB-C charger, model DDR5-6000"},
]


def selftest() -> int:
    ok = True
    print("[ollama_client:selftest] checking mask/unmask round-trip on 5 fixed strings")
    for case in SELFTEST_CASES:
        masked, restore = mask_text(case["text"], dnt_tokens=["WooCommerce"])
        roundtrip_ok = mask_roundtrip_ok(case["text"], masked, restore)
        status = "OK" if roundtrip_ok else "FAIL"
        if not roundtrip_ok:
            ok = False
        print(f"  {status} {case['id']!r}: {case['text']!r} -> masked={masked!r} markers={len(restore)}")

    print("[ollama_client:selftest] drafting the 5 strings via the pod (gemma3:27b)")
    try:
        cfg = load_pod_config()
    except Exception as exc:  # noqa: BLE001
        print(f"  SKIP live draft: pod config unavailable: {exc}")
        receipt("selftest", mask_roundtrip="PASS" if ok else "FAIL", live_draft="skipped")
        return 0 if ok else 1

    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        tm_path = Path(tmp) / "selftest_tm.sqlite"
        results = draft(SELFTEST_CASES, locale="nl_NL", style_md="Register: je/jouw. Sentence case. One word compounds.",
                        termbase_rows=[{"en": "WooCommerce", "nl": "WooCommerce"}], style_ver="selftest",
                        termbase_ver="selftest", dnt_tokens=["WooCommerce"], batch_size=5, concurrency=1,
                        tm_db_path=tm_path, pod_config=cfg)
        for r in results:
            mask_status = "OK" if r.get("mask_ok") else "FAIL/NONE"
            print(f"  {r['id']}: nl={r.get('nl')!r} mask_ok={mask_status} error={r.get('error')}")
            if r.get("error") and not r.get("mask_ok"):
                ok = False
    receipt("selftest", mask_roundtrip="PASS" if ok else "FAIL", live_draft="ran", cases=len(SELFTEST_CASES))
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
