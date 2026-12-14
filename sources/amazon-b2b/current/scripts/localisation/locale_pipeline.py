"""Registry-driven theme gettext drafting, deterministic gates and pack compilation."""
from __future__ import annotations

import csv
import datetime as dt
import json
import os
import re
import time
from pathlib import Path

import polib

import ollama_client
from common import (
    OUT, ROOT, THEME_DIR, atomic_write_bytes, atomic_write_text, html_tags, placeholders, read_tsv,
    sha256_file,
)
from compile_po import messages, render_l10n_php, verify_mo

REGISTRY_PATH = THEME_DIR / "docs" / "locale-registry.json"
POT_PATH = THEME_DIR / "languages" / "theme2exsel.pot"
LANGUAGES = THEME_DIR / "languages"
CALL_LOG = OUT / "pod-calls.jsonl"
BATCH_SIZE = 10
HARD_GATE_REASONS = frozenset({"empty", "placeholder_parity", "html_parity"})
VARIANT_FORBIDDEN = {
    "nl_BE": ["btw-nummer"],
    "de_CH": ["ß", "MwSt."],
}


def load_registry() -> dict:
    return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))


def locale_config(locale: str) -> tuple[Path, Path, Path]:
    base = Path(__file__).resolve().parent / "locales" / locale
    lang = locale.split("_", 1)[0]
    dash = locale.replace("_", "-")
    paths = base / f"style_{dash}.md", base / f"termbase_{lang}.tsv", base / f"tm_{dash}.tsv"
    missing = [str(path) for path in paths if not path.is_file()]
    if missing:
        raise RuntimeError("missing locale config: " + ", ".join(missing))
    return paths


def load_style(path: Path) -> tuple[str, dict]:
    text = path.read_text(encoding="utf-8")
    match = re.search(r"```check-config\s*\n(.*?)\n```", text, re.S)
    config = json.loads(match.group(1)) if match else {}
    return text, config


def translation_value(row: dict) -> str:
    return str(row.get("translation") or row.get("nl") or "").strip()


def tm_map(path: Path) -> dict[str, str]:
    return {row.get("en", "").strip(): translation_value(row) for row in read_tsv(path) if row.get("en") and translation_value(row)}


def term_rows(path: Path) -> list[dict]:
    rows = []
    for row in read_tsv(path):
        translated = translation_value(row)
        if row.get("en") and translated:
            rows.append({"en": row["en"], "translation": translated, "keep_english": row.get("keep_en") == "1"})
    return rows


def entry_id(entry: polib.POEntry) -> str:
    raw = (entry.msgctxt or "") + "\x04" + entry.msgid
    import hashlib
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def existing_map(locale: str) -> dict[str, list[str]]:
    path = LANGUAGES / f"{locale}.po"
    if not path.is_file():
        return {}
    po = polib.pofile(str(path))
    result = {}
    for entry in po:
        if entry.msgid_plural:
            values = [entry.msgstr_plural[index] for index in sorted(entry.msgstr_plural)]
        else:
            values = [entry.msgstr]
        if any(value.strip() for value in values):
            result[entry_id(entry)] = values
    return result


def relevant_terms(text: str, terms: list[dict]) -> list[dict]:
    low = text.casefold()
    hits = [row for row in terms if row["en"].casefold() in low]
    return hits[:20]


def append_call(locale: str, batch: int, elapsed: float, status: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with CALL_LOG.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps({
            "locale": locale, "model": "gemma3:27b", "stage": "theme_strings", "batch": batch,
            "elapsed_s": round(elapsed, 3), "status": status,
        }) + "\n")


def pod_batch(locale: str, row: dict, style: str, terms: list[dict], batch: list[dict], batch_no: int) -> dict:
    supplied_terms = []
    for segment in batch:
        supplied_terms.extend(relevant_terms(segment["singular"] + " " + segment.get("plural", ""), terms))
    unique_terms = {item["en"]: item for item in supplied_terms}
    register = row["register"]
    system = f"""You translate WordPress B2B ecommerce UI strings into {locale} ({row['cldr_locale']}).
Required register: {register['tone']}; address pronoun: {register['pronoun']}. Return JSON only.
Preserve printf placeholders, brace placeholders, HTML tags and brand/model tokens exactly. Use sentence case.
Never add exclamation marks, offers, urgency, ratings, reviews, discounts or legal claims.
Every plural entry needs exactly {row['nplurals']} non-empty target forms.
Style guide (machine draft):
{style[:5000]}
Relevant mandatory terms:
{json.dumps(list(unique_terms.values()), ensure_ascii=False)}"""
    user = {
        "task": "translate",
        "return_shape": {"translations": {"id": {"forms": ["one string per plural form"]}}},
        "segments": batch,
    }
    started = time.perf_counter()
    last_error: Exception | None = None
    for attempt in range(1, 3):
        try:
            response = ollama_client._post(ollama_client.load_pod_config(), "/api/chat", {  # noqa: SLF001
                "model": "gemma3:27b", "stream": False,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": json.dumps(user, ensure_ascii=False)}],
                "options": {"temperature": 0.1, "num_ctx": 8192, "num_predict": 4096},
            })
            parsed = ollama_client._extract_json_object(response["message"]["content"])  # noqa: SLF001
            result = parsed.get("translations", {})
            if not isinstance(result, dict):
                raise ValueError("translations is not an object")
            append_call(locale, batch_no, time.perf_counter() - started, "ok")
            return result
        except Exception as exc:  # noqa: BLE001 - one bounded malformed-response re-draft
            last_error = exc
            append_call(locale, batch_no, time.perf_counter() - started, f"retry_{attempt}")
    append_call(locale, batch_no, time.perf_counter() - started, "error")
    raise RuntimeError(f"batch failed twice: {last_error}")


def draft_missing(locale: str, row: dict, style: str, terms: list[dict], segments: list[dict], cache_path: Path) -> tuple[dict, int, float]:
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.is_file() else {}
    todo = []
    seen = set()
    for segment in segments:
        identity = segment["id"]
        if identity not in seen and not cache.get(identity, {}).get("forms"):
            todo.append(segment)
        seen.add(identity)
    batches = [todo[i:i + BATCH_SIZE] for i in range(0, len(todo), BATCH_SIZE)]
    calls = 0
    started = time.perf_counter()

    def request_batch(batch: list[dict]) -> None:
        nonlocal calls
        batch_no = calls
        calls += 1
        try:
            result = pod_batch(locale, row, style, terms, batch, batch_no)
        except Exception as exc:  # noqa: BLE001 - missing rows remain visibly empty
            if len(batch) > 1:
                middle = len(batch) // 2
                request_batch(batch[:middle])
                request_batch(batch[middle:])
            else:
                cache[batch[0]["id"]] = {"forms": [], "error": f"{type(exc).__name__}: {exc}"[:300]}
            return
        cache.update({segment["id"]: result[segment["id"]]
                      for segment in batch if segment["id"] in result})
        missing = [segment for segment in batch if not cache.get(segment["id"], {}).get("forms")]
        if not missing:
            return
        if len(batch) == 1:
            cache[batch[0]["id"]] = {"forms": [], "error": "model omitted translation forms"}
        elif len(missing) == len(batch):
            middle = len(batch) // 2
            request_batch(batch[:middle])
            request_batch(batch[middle:])
        else:
            request_batch(missing)

    for batch in batches:
        request_batch(batch)
        atomic_write_text(cache_path, json.dumps(cache, ensure_ascii=False, indent=2) + "\n")
    return cache, calls, time.perf_counter() - started


def normalize(text: str) -> str:
    return re.sub(r"\W+", "", text, flags=re.UNICODE).casefold()


def title_case_run(text: str) -> bool:
    words = re.findall(r"\b[^\W\d_][^\W_]*\b", text, re.UNICODE)
    run = 0
    for word in words:
        if len(word) > 2 and word[:1].isupper() and word[1:].islower():
            run += 1
            if run >= 4:
                return True
        else:
            run = 0
    return False


def gate_form(source: str, target: str, forbidden: list[str], *, allow_english: bool = False) -> list[str]:
    failures = []
    if not target.strip():
        return ["empty"]
    if placeholders(source) != placeholders(target):
        failures.append("placeholder_parity")
    if html_tags(source) != html_tags(target):
        failures.append("html_parity")
    if not allow_english and normalize(source) and normalize(source) == normalize(target) and len(normalize(source)) > 3:
        failures.append("english_leftover")
    if "!" in target:
        failures.append("exclamation")
    if title_case_run(target):
        failures.append("title_case")
    if len(target) > max(24, int(len(source) * 2.2)):
        failures.append("length_budget")
    low = target.casefold()
    for word in forbidden:
        if word and re.search(r"(?<!\w)" + re.escape(str(word).casefold()) + r"(?!\w)", low):
            failures.append("register_or_variant:" + str(word))
    return failures


def has_hard_failure(failures: list[str]) -> bool:
    return any(failure.split(":", 1)[-1] in HARD_GATE_REASONS for failure in failures)


def mark_gated_retries(cache: dict, entries: list, segments: list[dict], forbidden: list[str],
                       nplurals: int) -> int:
    """Re-draft only cached rows whose current forms fail deterministic gates."""
    by_id = {segment["id"]: segment for segment in segments}
    rejected = 0
    for identity, source in entries:
        forms = cache.get(identity, {}).get("forms", [])
        if isinstance(forms, str):
            forms = [forms]
        if not forms:
            continue  # draft_missing already selects uncached and empty rows
        required = nplurals if source.msgid_plural else 1
        reasons = []
        for index in range(required):
            src = source.msgid if index == 0 else source.msgid_plural
            target = str(forms[index] or "") if index < len(forms) else ""
            reasons.extend(gate_form(src, target, forbidden))
        if reasons:
            by_id[identity]["retry_failures"] = sorted(set(reasons))
            by_id[identity]["previous_forms"] = forms
            del cache[identity]
            rejected += 1
    return rejected


def compile_outputs(po: polib.POFile, locale: str) -> tuple[str, str]:
    LANGUAGES.mkdir(parents=True, exist_ok=True)
    po_path = LANGUAGES / f"{locale}.po"
    po_tmp = po_path.with_name(po_path.name + ".tmp")
    po.save(str(po_tmp))
    # polib writes platform newlines; pin LF so a Windows replay and a Linux pod replay are
    # byte-identical (NLQA-ALL-003). .gitattributes marks these files -text.
    po_tmp.write_bytes(po_tmp.read_bytes().replace(b"\r\n", b"\n"))
    mo_path = LANGUAGES / f"{locale}.mo"
    mo_tmp = mo_path.with_name(mo_path.name + ".tmp")
    po.save_as_mofile(str(mo_tmp))
    problems = verify_mo(po, mo_tmp)
    if problems:
        po_tmp.unlink(missing_ok=True)
        mo_tmp.unlink(missing_ok=True)
        raise RuntimeError("MO round-trip failed: " + "; ".join(problems[:3]))
    php_path = LANGUAGES / f"{locale}.l10n.php"
    php_tmp = php_path.with_name(php_path.name + ".tmp")
    php_tmp.write_text(render_l10n_php(po, messages(po)), encoding="utf-8", newline="\n")
    os.replace(po_tmp, po_path)
    os.replace(mo_tmp, mo_path)
    os.replace(php_tmp, php_path)
    return sha256_file(mo_path), sha256_file(php_path)


def review_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["msgid", "msgctxt", "draft", "gate_failures", "flags", "reviewer_decision", "reviewer_text"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    os.replace(tmp, path)


def build_locale(locale: str, *, second_draft: bool = False, offline: bool = False,
                 retry_gated: bool = False, owner_approve_machine: bool = False) -> dict:
    """Build one locale pack.

    offline=True is the deterministic replay mode (NLQA-ALL-008): it never contacts a pod
    (no draft, no second draft, no call-log rows) and never rewrites translations.json; it
    recompiles PO/MO/l10n and the receipt from the committed cache alone, so two replays are
    byte-identical. Wall-clock timing is returned to the caller but never written to the
    receipt in either mode; per-batch timing lives in the call log only.
    """
    if offline and second_draft:
        raise RuntimeError("--offline and --second-draft are mutually exclusive (second draft needs the pod)")
    if offline and retry_gated:
        raise RuntimeError("--offline and --retry-gated are mutually exclusive (retry needs the pod)")
    if owner_approve_machine and not offline:
        raise RuntimeError("owner approval requires deterministic --offline replay of committed drafts")
    registry = load_registry()
    if locale not in registry:
        raise RuntimeError(f"locale not in registry: {locale}")
    row = registry[locale]
    pot = polib.pofile(str(POT_PATH))
    if locale == "en_GB" or row["launch_state"] == "planned":
        receipt_doc = {
            "locale": locale, "entries": len(pot), "translated": 0, "blank": len(pot), "gate_failures": 0,
            "flags": 0, "pod_calls": 0, "mode": "offline_replay" if offline else "draft", "review_state": row["launch_state"],
            "verdict": "PASS", "note": "default language" if locale == "en_GB" else "planned registry-only locale",
        }
        atomic_write_text(OUT / f"receipt-{locale}.json", json.dumps(receipt_doc, indent=2) + "\n", newline="\n")
        return {**receipt_doc, "pod_elapsed_s": 0.0}
    style_path, term_path, tm_path = locale_config(locale)
    style, style_config = load_style(style_path)
    terms = term_rows(term_path)
    seeds = tm_map(tm_path)
    existing = {} if offline else existing_map(locale)
    segments = []
    entries = []
    for entry in pot:
        if entry.obsolete or not entry.msgid:
            continue
        identity = entry_id(entry)
        segment = {"id": identity, "singular": entry.msgid, "context": entry.msgctxt or ""}
        if entry.msgid_plural:
            segment["plural"] = entry.msgid_plural
            segment["nplurals"] = row["nplurals"]
        segments.append(segment)
        entries.append((identity, entry))
    cache_path = style_path.parent / "translations.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.is_file() else {}
    if not offline:
        for identity, entry in entries:
            if identity in existing:
                cache[identity] = {"forms": existing[identity], "origin": "existing_pack"}
            elif not entry.msgid_plural and entry.msgid in seeds:
                cache[identity] = {"forms": [seeds[entry.msgid]], "origin": "seed_tm"}
    if locale == "en_IE":
        # The source is already British English. Preserve it as an explicitly unreviewed
        # Irish-English draft instead of spending GPU time paraphrasing 449 strings.
        for identity, entry in entries:
            forms = [entry.msgid]
            if entry.msgid_plural:
                forms += [entry.msgid_plural] * (row["nplurals"] - 1)
            cache[identity] = {"forms": forms, "origin": "en_GB_source_variant"}
    if offline:
        calls, elapsed = 0, 0.0                                       # replay: committed cache only, no pod
    else:
        if retry_gated:
            forbidden = list(style_config.get("forbidden_register_terms", [])) + VARIANT_FORBIDDEN.get(locale, [])
            mark_gated_retries(cache, entries, segments, forbidden, row["nplurals"])
        atomic_write_text(cache_path, json.dumps(cache, ensure_ascii=False, indent=2) + "\n")
        cache, calls, elapsed = draft_missing(locale, row, style, terms, segments, cache_path)
    if second_draft:
        opinion_segments = [
            {"id": segment["id"], "text": segment["singular"], "context": segment.get("context", "")}
            for segment in segments
        ]
        opinions = ollama_client.second_draft(
            opinion_segments,
            locale,
            style_ver=str(style_config.get("style_version", "1.2.0-dev-machine-draft")),
            termbase_ver="1.2.0-dev-machine-draft",
            dnt_tokens=[term["en"] for term in terms if term.get("keep_english")],
            concurrency=3,
        )
        atomic_write_text(
            OUT / f"{locale}.second-draft.json",
            json.dumps({"locale": locale, "review_state": "machine_draft", "opinions": opinions}, ensure_ascii=False, indent=2) + "\n",
        )
    po = polib.POFile(wrapwidth=0)
    po.metadata = {
        "Project-Id-Version": "theme2exsel 1.2.0-dev",
        "POT-Creation-Date": pot.metadata.get("POT-Creation-Date", ""),
        "PO-Revision-Date": "2026-09-25 00:00+0000",
        "Last-Translator": "RunPod Ollama machine draft; native review pending",
        "Language-Team": f"{locale} native review pending",
        "Language": locale,
        "MIME-Version": "1.0", "Content-Type": "text/plain; charset=UTF-8",
        "Content-Transfer-Encoding": "8bit", "Plural-Forms": row["plural_forms"],
        "X-Register": f"{row['register']['tone']} ({row['register']['pronoun']})",
        "X-Review-State": "machine_draft",
        "X-Generator": "scripts/localisation/locale_pipeline.py",
    }
    if owner_approve_machine:
        po.metadata["X-Owner-Approval"] = "2026-09-26 machine wording; native review pending"
    if locale == "en_IE":
        po.metadata["X-Source-Variant"] = "en_GB"
    forbidden = list(style_config.get("forbidden_register_terms", [])) + VARIANT_FORBIDDEN.get(locale, [])
    review = []
    failure_count = 0
    flag_count = 0
    translated = 0
    approved_soft_entries = 0
    blocked_entries = 0
    for identity, source in entries:
        target = polib.POEntry(
            msgid=source.msgid, msgid_plural=source.msgid_plural, msgctxt=source.msgctxt,
            occurrences=list(source.occurrences), flags=list(source.flags), comment=source.comment,
        )
        forms = cache.get(identity, {}).get("forms", [])
        if isinstance(forms, str):
            forms = [forms]
        forms = [str(value or "").strip() for value in forms]
        required = row["nplurals"] if source.msgid_plural else 1
        if len(forms) < required:
            forms += [""] * (required - len(forms))
        failures = []
        for index in range(required):
            src = source.msgid if index == 0 or not source.msgid_plural else source.msgid_plural
            failures.extend(
                f"form{index}:{item}"
                for item in gate_form(src, forms[index], forbidden, allow_english=locale == "en_IE")
            )
        flags = []
        if re.search(r"\b(?:VAT|sales tax|incl\.?|excl\.?)\b", source.msgid, re.I):
            flags.append("presentation-bound-vat")
            flag_count += 1
        if failures:
            failure_count += len(failures)
            if owner_approve_machine and not has_hard_failure(failures):
                approved_soft_entries += 1
            else:
                forms = [""] * required
                blocked_entries += 1
        if source.msgid_plural:
            target.msgstr_plural = {index: forms[index] for index in range(required)}
        else:
            target.msgstr = forms[0]
        if any(forms):
            translated += 1
        target.tcomment = "origin: " + str(cache.get(identity, {}).get("origin", "pod_machine_draft"))
        po.append(target)
        review.append({
            "msgid": source.msgid, "msgctxt": source.msgctxt or "", "draft": " | ".join(forms),
            "gate_failures": ";".join(failures), "flags": ";".join(flags),
            "reviewer_decision": "", "reviewer_text": "",
        })
    base_review_state = "in_review" if locale == "nl_NL" else "machine_draft"
    if owner_approve_machine:
        review_state = f"{base_review_state}_owner_approved_soft={approved_soft_entries}_blocked={blocked_entries}"
    else:
        review_state = base_review_state if failure_count == 0 else f"{base_review_state}_gated_failures={failure_count}"
    po.metadata["X-Review-State"] = review_state
    mo_sha, php_sha = compile_outputs(po, locale)
    review_path = OUT / f"{locale}.review.csv"
    review_csv(review_path, review)
    receipt_doc = {
        "locale": locale, "entries": len(entries), "translated": translated, "blank": len(entries) - translated,
        "gate_failures": failure_count, "flags": flag_count, "pod_calls": calls,
        "mode": "offline_replay" if offline else "draft", "second_draft": bool(second_draft),
        "owner_approved_machine": owner_approve_machine,
        "approved_soft_entries": approved_soft_entries, "blocked_entries": blocked_entries,
        "review_state": review_state, "verdict": "PASS" if failure_count == 0 else "FLAGGED",
        "po_sha256": sha256_file(LANGUAGES / f"{locale}.po"), "mo_sha256": mo_sha, "l10n_sha256": php_sha,
        "review_csv": str(review_path.relative_to(ROOT)).replace("\\", "/"),
    }
    atomic_write_text(OUT / f"receipt-{locale}.json", json.dumps(receipt_doc, ensure_ascii=False, indent=2) + "\n", newline="\n")
    return {**receipt_doc, "pod_elapsed_s": round(elapsed, 3)}
