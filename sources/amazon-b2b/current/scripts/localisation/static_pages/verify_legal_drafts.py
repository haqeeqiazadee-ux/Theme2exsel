"""Verify private translated policy drafts against their exact English source."""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
from html.parser import HTMLParser
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
SOURCE = Path(__file__).with_name("legal_source.json")
REGISTRY = ROOT / "roadmap/phase2/amazon_own/theme2exsel/docs/locale-registry.json"


class Tags(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tags: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.append(tag)
        if tag not in {"h2", "p"} or attrs:
            raise ValueError(f"Unexpected markup: {tag}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--drafts", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    source_bytes = SOURCE.read_bytes()
    source_hash = hashlib.sha256(source_bytes).hexdigest()
    source = json.loads(source_bytes)
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    failures = []
    providers: dict[str, int] = {}
    pages = 0
    for wp_locale, row in registry.items():
        slug = row["slug"]
        if wp_locale == "en_GB":
            continue
        path = args.drafts / f"{slug}.json"
        if not path.exists():
            failures.append(f"{slug}: missing")
            continue
        draft = json.loads(path.read_text(encoding="utf-8"))
        if draft.get("locale") != slug or draft.get("source_sha256") != source_hash or set(draft.get("pages", {})) != set(source):
            failures.append(f"{slug}: identity or page set")
            continue
        provider = draft.get("translation_provider", "DeepL/AutoLingo")
        providers[provider] = providers.get(provider, 0) + 1
        for key, original in source.items():
            translated = draft["pages"][key]
            content = translated["content"]
            tags = Tags()
            try:
                tags.feed(content)
            except ValueError as exc:
                failures.append(f"{slug}/{key}: {exc}")
            if tags.tags != [t for _ in range(original["content"].count("<h2>")) for t in ("h2", "p")]:
                failures.append(f"{slug}/{key}: section markup mismatch")
            if ("Exsel AI Inc." in original["content"] and "Exsel AI Inc." not in content) or ("admin@shop.exsel.ai" in original["content"] and "admin@shop.exsel.ai" not in content):
                failures.append(f"{slug}/{key}: protected fact missing")
            if "Qogita" in content or not translated["title"].strip():
                failures.append(f"{slug}/{key}: forbidden name or empty title")
            if len(content) < len(original["content"]) * .5 or len(content) > len(original["content"]) * 2.5:
                failures.append(f"{slug}/{key}: suspect length ratio")
            if not slug.startswith("en-") and slug != "us" and difflib.SequenceMatcher(None, content, original["content"]).ratio() > .9:
                failures.append(f"{slug}/{key}: largely untranslated")
            pages += 1
    receipt = {"source_sha256": source_hash, "configured_locales": len(registry), "expected_pages": len(registry) * len(source), "verified_translated_pages": pages, "providers": providers, "failures": failures}
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt, ensure_ascii=False))
    if failures or pages != (len(registry) - 1) * len(source):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
