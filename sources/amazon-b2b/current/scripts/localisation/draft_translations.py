"""Stage 3: produce a DRAFT .po from the .pot JSON + TM + termbase + style guide.

Order per segment: TM exact match (seed) wins -> otherwise the pluggable drafter supplies it.
A drafter may override a TM seed only with a written reason (`override_tm`).

Drafters (select with --drafter):
  static  - reads a JSONL of drafted translations keyed by msgid (+ msgctxt). This is how a
            translator's output (human, Opus in-session, or a returned LLM batch) enters the pipeline.
            Record fields: msgid, msgctxt, msgstr | msgstr_plural[], note?, flags[]?, override_tm?, length_waiver?
  llm     - writes <locale>.llm-requests.jsonl (style guide + matching termbase rows + TM seeds per
            chunk of segments) for a Claude Batch run, then stops; feed the responses back via --drafter static.

Every entry gets a translator comment whose first word is its origin: tm | termbase | draft.

Usage: python draft_translations.py --locale nl_NL --register je [--drafter static --drafter-source FILE]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path
from typing import Callable

import polib

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    DOMAIN, OUT, entry_key, load_check_config, load_pot_json, locale_dir, locale_files, read_tsv, receipt, rel,
    sha256_file,
)

CHUNK = 30  # segments per LLM request (packet B sec 5: 20-40 short segments per request)


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def load_tm(path: Path) -> dict[str, dict]:
    return {norm(r["en"]): r for r in read_tsv(path)}


def load_termbase(path: Path) -> list[dict]:
    rows = []
    for r in read_tsv(path):
        en_terms = [t.strip() for t in re.split(r"\s*/\s*", re.sub(r"\(.*?\)", "", r["en"])) if t.strip()]
        nl_heads = [t.strip() for t in re.split(r"\s*/\s*", re.sub(r"\(.*?\)", "", r["nl"])) if t.strip()]
        if en_terms and nl_heads:
            rows.append({**r, "en_terms": en_terms, "nl_heads": nl_heads})
    return rows


def termbase_hits(msgid: str, termbase: list[dict]) -> list[dict]:
    hits = []
    for row in termbase:
        for term in row["en_terms"]:
            if re.search(rf"(?<![\w-]){re.escape(term)}(?:s|es)?(?![\w-])", msgid, re.I):
                hits.append(row)
                break
    return hits


def termbase_applied(msgid: str, msgstr: str, termbase: list[dict]) -> list[str]:
    low = msgstr.lower()
    return [row["id"] for row in termbase_hits(msgid, termbase)
            if any(head.lower() in low for head in row["nl_heads"])]


# ---------------------------------------------------------------- drafters
def drafter_static(segments: list[dict], ctx: dict) -> dict[str, dict]:
    source = ctx["drafter_source"]
    if not source or not Path(source).is_file():
        sys.exit(f"static drafter needs --drafter-source (got {source})")
    records = {}
    for line in Path(source).read_text(encoding="utf-8").splitlines():
        if line.strip():
            rec = json.loads(line)
            records[entry_key(rec["msgid"], rec.get("msgctxt"))] = rec
    return records


def drafter_llm(segments: list[dict], ctx: dict) -> dict[str, dict]:
    todo = [s for s in segments if s["key"] not in ctx["tm_keys"]]
    style = ctx["files"]["style"].read_text(encoding="utf-8")
    out = OUT / f"{ctx['locale']}.llm-requests.jsonl"
    with out.open("w", encoding="utf-8", newline="\n") as fh:
        for i in range(0, len(todo), CHUNK):
            chunk = todo[i:i + CHUNK]
            terms = {row["id"]: {"en": row["en"], "nl": row["nl"], "article": row["article"]}
                     for s in chunk for row in termbase_hits(s["msgid"], ctx["termbase"])}
            fh.write(json.dumps({
                "custom_id": f"{ctx['locale']}-{i // CHUNK:04d}",
                "system": style,
                "register": ctx["register"],
                "termbase": terms,
                "segments": [{"key": s["key"], "msgid": s["msgid"], "msgid_plural": s["msgid_plural"],
                              "comment": s["translator_comment"], "refs": s["refs"]} for s in chunk],
                "return": "JSON object {key: msgstr | [msgstr0, msgstr1]}; keep every placeholder and tag",
            }, ensure_ascii=False) + "\n")
    receipt("draft", drafter="llm", requests=-(-len(todo) // CHUNK), segments=len(todo), out=rel(out),
            next="submit the batch, convert responses to JSONL, rerun with --drafter static")
    sys.exit(3)


DRAFTERS: dict[str, Callable[[list[dict], dict], dict[str, dict]]] = {"static": drafter_static, "llm": drafter_llm}


# ---------------------------------------------------------------- assembly
def build_po(pot: dict, locale: str, register: str, cfg: dict, drafted: dict, tm: dict, termbase: list[dict],
             hashes: dict, drafter_name: str) -> tuple[polib.POFile, dict]:
    po = polib.POFile(wrapwidth=0)
    po.header = (f"{DOMAIN} {locale} DRAFT translation (register: {register}). Not reviewed.\n"
                 "Generated by scripts/localisation/draft_translations.py; edit the drafter source, not this file.")
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M+0000")
    po.metadata = {
        "Project-Id-Version": pot["metadata"].get("Project-Id-Version", DOMAIN),
        "Report-Msgid-Bugs-To": pot["metadata"].get("Report-Msgid-Bugs-To", ""),
        "POT-Creation-Date": pot["metadata"].get("POT-Creation-Date", ""),
        "PO-Revision-Date": now,
        "Last-Translator": f"draft ({drafter_name}); native review pending",
        "Language-Team": f"{locale} native review pending",
        "Language": locale,
        "MIME-Version": "1.0",
        "Content-Type": "text/plain; charset=UTF-8",
        "Content-Transfer-Encoding": "8bit",
        "Plural-Forms": cfg["plural_forms"],
        "X-Register": register,
        "X-Style-Version": cfg.get("style_version", ""),
        "X-Domain": DOMAIN,
        "X-Generator": "scripts/localisation/draft_translations.py",
        "X-Pot-Sha256": hashes["pot"],
        "X-Termbase-Sha256": hashes["termbase"],
        "X-TM-Sha256": hashes["tm"],
        "X-Style-Sha256": hashes["style"],
        "X-Drafter-Source-Sha256": hashes.get("drafter_source", ""),
    }
    counts = {"tm": 0, "termbase": 0, "draft": 0, "missing": 0, "tm_overridden": 0}
    missing = []
    for seg in pot["segments"]:
        rec = drafted.get(seg["key"], {})
        seed = tm.get(norm(seg["msgid"])) if not seg["msgid_plural"] else None
        entry = polib.POEntry(msgid=seg["msgid"], msgctxt=seg["msgctxt"], comment=seg["translator_comment"],
                              occurrences=[tuple(r.rsplit(":", 1)) for r in seg["refs"]], flags=list(seg["flags"]))
        lines = []
        if seed and not rec.get("override_tm"):
            entry.msgstr = seed["nl"]
            origin = f"tm seed={seed['seed']}"
            counts["tm"] += 1
        elif seg["msgid_plural"]:
            entry.msgid_plural = seg["msgid_plural"]
            forms = rec.get("msgstr_plural") or []
            entry.msgstr_plural = {i: (forms[i] if i < len(forms) else "") for i in range(cfg["nplurals"])}
            origin = None
        else:
            entry.msgstr = rec.get("msgstr", "")
            origin = None
        if origin is None:
            text = entry.msgstr or " ".join(entry.msgstr_plural.values())
            if not text.strip():
                counts["missing"] += 1
                missing.append(seg["msgid"])
                origin = "draft missing"
            else:
                applied = termbase_applied(seg["msgid"] + " " + (seg["msgid_plural"] or ""), text, termbase)
                origin = f"termbase {','.join(applied)}" if applied else "draft"
                counts["termbase" if applied else "draft"] += 1
            if seed and rec.get("override_tm"):
                counts["tm_overridden"] += 1
                lines.append(f"tm-override seed={seed['seed']} ({seed['nl']}): {rec['override_tm']}")
        lines.insert(0, origin)
        if rec.get("flags"):
            lines.append("flags: " + ",".join(rec["flags"]))
        if rec.get("length_waiver"):
            lines.append("length-waiver: " + rec["length_waiver"])
        if rec.get("note"):
            lines.append("review: " + rec["note"])
        entry.tcomment = "\n".join(lines)
        po.append(entry)
    return po, {"counts": counts, "missing": missing}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--locale", default="nl_NL")
    ap.add_argument("--register", default=None, help="must match the style guide's check-config register")
    ap.add_argument("--pot-json", type=Path, default=OUT / "theme2exsel-1.0.4.pot.json")
    ap.add_argument("--drafter", choices=sorted(DRAFTERS), default="static")
    ap.add_argument("--drafter-source", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args(argv)

    files = locale_files(args.locale)
    cfg = load_check_config(files["style"])
    register = args.register or cfg["register"]
    if register != cfg["register"]:
        sys.exit(f"--register {register} conflicts with style guide register {cfg['register']}")
    source = args.drafter_source
    if source is None and args.drafter == "static":
        found = sorted(locale_dir(args.locale).glob(f"drafter_*_{args.locale}.jsonl"))
        source = found[0] if found else None
    pot = load_pot_json(args.pot_json)
    tm = load_tm(files["tm"])
    termbase = load_termbase(files["termbase"])
    tm_keys = {s["key"] for s in pot["segments"] if not s["msgid_plural"] and norm(s["msgid"]) in tm}
    ctx = {"locale": args.locale, "register": register, "files": files, "termbase": termbase, "tm_keys": tm_keys,
           "drafter_source": source}
    drafted = DRAFTERS[args.drafter](pot["segments"], ctx)
    hashes = {"pot": pot["pot_sha256"], "termbase": sha256_file(files["termbase"]), "tm": sha256_file(files["tm"]),
              "style": sha256_file(files["style"])}
    if source:
        hashes["drafter_source"] = sha256_file(source)
    po, stats = build_po(pot, args.locale, register, cfg, drafted, tm, termbase, hashes, args.drafter)
    out = args.out or OUT / f"{args.locale}.draft.po"
    po.save(str(out))
    c = stats["counts"]
    receipt("draft", drafter=args.drafter, entries=len(po), tm=c["tm"], termbase=c["termbase"], draft=c["draft"],
            tm_overridden=c["tm_overridden"], missing=c["missing"], po_sha=sha256_file(out)[:12], out=rel(out))
    return 1 if c["missing"] else 0


if __name__ == "__main__":
    sys.exit(main())
