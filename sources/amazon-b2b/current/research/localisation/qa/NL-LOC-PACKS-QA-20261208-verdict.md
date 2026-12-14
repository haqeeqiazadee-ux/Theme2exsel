# NL-LOC-PACKS-QA-20261208 ? REJECT

Completed UTC: 2026-12-08T15:18:06.893670+00:00
Branch: `feat/l10n-packs-t2x200-20261208`. Baseline: `origin/main` (`46f82a15263680c66aec0648b82e64aa723c0fb2`).
Commit SHA: none. Acceptance failed; no commit, push, PR, merge or deployment.

## Blocking finding

**P1 / High ? corrupted new translations in four packs.** Literal U+003F question marks occur between letters in 168 new entries (168 forms): de_AT 75, de_DE 75, nl_BE 9, nl_NL 9. This is actual stored text, confirmed by Unicode code-point checks, not terminal rendering. The sampled German strings include `f?r`, `Pr?fen` and `Gesch?ftskunden`; navigation arrows are also lost in sampled Dutch/German text. MO and PHP parity means these defects reach the runtime artifacts. The native-review gate does not justify committing demonstrably damaged draft text.

| Locale | Corrupted new entries | First PO location |
|---|---:|---|
| de_AT | 75 | `roadmap/phase2/amazon_own/theme2exsel/languages/de_AT.po:2244` |
| de_DE | 75 | `roadmap/phase2/amazon_own/theme2exsel/languages/de_DE.po:2244` |
| nl_BE | 9 | `roadmap/phase2/amazon_own/theme2exsel/languages/nl_BE.po:2405` |
| nl_NL | 9 | `roadmap/phase2/amazon_own/theme2exsel/languages/nl_NL.po:2405` |

Claude handoff: repair the corrupted drafts at their cache source, rebuild the affected PO/MO/l10n.php packs and reviewer materials, then resubmit for Codex final QA. This session changed no translations or application code.

## Check counts and interpretation

- 29 packs, 608 active template keys each, 17,632 translated entries, 5,916 newly added rows (204 per pack), 62 stale keys removed per pack.
- Existing active translated rows preserved against origin/main: 29/29. Current keys wrongly removed: 0. Missing/extra/duplicate keys: 0. Empty strings: 0. Plural-slot errors: 0. Placeholder/HTML mismatches: 0.
- MO catalog parity: 29/29. l10n.php deterministic-render parity: 29/29. Receipt PO/MO/PHP SHA-256 parity: 87/87.
- Active caches: 28 translated-locale caches match their PO forms. en_IE intentionally uses 204 in-memory en_GB source-variant rows absent from cache; the other 404 entries match. Of 325 modified old cache rows, 297 are active and now match the preserved PO; 28 are stale. No active PO preservation failure results.
- New provenance: 5,712 rows explicitly marked agent:codex / machine_draft / native_review_pending; 204 en_IE rows honestly marked en_GB_source_variant. Newly owner-approved rows: 0. Native review pending.
- Independent semantic review: 15 new rows each for nl_NL, de_DE, fr_FR, pl_PL, es_ES (75 total), distributed across the 204 new rows. Encoding damage is blocking. No added claim, offer, or urgency was found in this sample. No native or legal sign-off claimed.
- Review CSVs: 608 keyed entries per locale, no missing PO keys. Reviewer ZIP: 15 members, CRC failure 0, unsafe path 0; one directly matching live artifact was byte-identical.
- Secret-pattern scan of changed text, MO bytes and decompressed reviewer ZIP members: 0 findings for private-key, AWS access-key, GitHub-token and OpenAI-key patterns. No .env or credential file opened; no network calls.
- Scope: 181 candidate changed files, all within the card scope, plus this verdict. PHP diffs are two gettext-context substitutions and a three-line _x stub addition; no newly added risky execution operation.
- pytest: 24 passed / 3 failed, run once. Failures are the expected unchanged test_offline_replay.py fixtures: stale soft-warning count (15 versus 8), stale removed placeholder key expecting one blocked row, and missing removed key 3211411d7222d73d.
- Packager: 284/301 self-tests, exactly 17 failures; PHP lint 78/78, DMCC 1742/1742, smoke 20/20, packs 29/29. Run once. Counts agree with the supplied baseline. No baseline rerun was performed because the card caps the packager at one execution. The 17 names and output are retained below for comparison.
- Required pdp-v2.php lint passed. Generated manifest.json, assets/css/theme.min.css and screenshot.png restored byte-for-byte from HEAD: 3/3.

## Execution limitations and change log

The project graph is absent and graphify query failed at its uv trampoline; the shared-brain directory was inaccessible in this environment. No graph was created and no shared-brain data was modified. PHP and the verification commands ran through approved elevated execution after the initial sandbox denied PHP. Python comparison scripts printed counts; the semantic sample was read from this verdict through the read-only file tool.

The global change log is attempted after this report is frozen, with task ID NL-LOC-PACKS-20261208, agents Claude and Codex, verdict REJECT, no commit and the complete changed-file manifest. Its verified outcome is reported in the final result packet; this report does not pre-claim a successful workbook update.

## Per-pack structural evidence

| Locale | Entries | Added | Removed | Preservation/structure/parity errors |
|---|---:|---:|---:|---:|
| bg_BG | 608 | 204 | 62 | 0 |
| cs_CZ | 608 | 204 | 62 | 0 |
| da_DK | 608 | 204 | 62 | 0 |
| de_AT | 608 | 204 | 62 | 0 |
| de_CH | 608 | 204 | 62 | 0 |
| de_DE | 608 | 204 | 62 | 0 |
| el | 608 | 204 | 62 | 0 |
| en_IE | 608 | 204 | 62 | 0 |
| es_ES | 608 | 204 | 62 | 0 |
| et | 608 | 204 | 62 | 0 |
| fi | 608 | 204 | 62 | 0 |
| fr_BE | 608 | 204 | 62 | 0 |
| fr_FR | 608 | 204 | 62 | 0 |
| ga | 608 | 204 | 62 | 0 |
| hr | 608 | 204 | 62 | 0 |
| hu_HU | 608 | 204 | 62 | 0 |
| it_IT | 608 | 204 | 62 | 0 |
| lt_LT | 608 | 204 | 62 | 0 |
| lv | 608 | 204 | 62 | 0 |
| mt_MT | 608 | 204 | 62 | 0 |
| nb_NO | 608 | 204 | 62 | 0 |
| nl_BE | 608 | 204 | 62 | 0 |
| nl_NL | 608 | 204 | 62 | 0 |
| pl_PL | 608 | 204 | 62 | 0 |
| pt_PT | 608 | 204 | 62 | 0 |
| ro_RO | 608 | 204 | 62 | 0 |
| sk_SK | 608 | 204 | 62 | 0 |
| sl_SI | 608 | 204 | 62 | 0 |
| sv_SE | 608 | 204 | 62 | 0 |

## Independent semantic sample

15 new rows per requested locale; indices distributed across the new-row sequence. Native review remains pending.


### nl_NL

{"row": 0, "po_line": 2231, "source": "Ready to order online", "context": null, "draft": ["Klaar om online te bestellen"]}
{"row": 14, "po_line": 2318, "source": "%1$s-%2$s of %3$s results for", "context": null, "draft": ["%1$s-%2$s van %3$s resultaten voor"]}
{"row": 29, "po_line": 2397, "source": "Off until you have replaced the starting wording below with your own published terms.", "context": null, "draft": ["Uitgeschakeld totdat je de onderstaande voorbeeldtekst hebt vervangen door je eigen gepubliceerde voorwaarden."]}
{"row": 44, "po_line": 2474, "source": "Part number", "context": null, "draft": ["Fabrikantnummer"]}
{"row": 58, "po_line": 2544, "source": "Security updates and support life", "context": null, "draft": ["Beveiligingsupdates en ondersteuningsduur"]}
{"row": 72, "po_line": 2620, "source": "Source", "context": null, "draft": ["Bron"]}
{"row": 87, "po_line": 2705, "source": "Played from the manufacturer’s own file, only when you press play.", "context": null, "draft": ["Wordt afgespeeld vanuit het eigen bestand van de fabrikant, pas als je op afspelen drukt."]}
{"row": 102, "po_line": 2786, "source": "Sign in to buy", "context": null, "draft": ["Log in om te kopen"]}
{"row": 116, "po_line": 2860, "source": "Search by department, brand or model.", "context": null, "draft": ["Zoek op categorie, merk of model."]}
{"row": 130, "po_line": 2930, "source": "The plugin package is missing from the theme. Upload theme2exsel-core.zip from Plugins → Add New.", "context": null, "draft": ["Het plug-inpakket ontbreekt in het thema. Upload theme2exsel-core.zip via Plug-ins ? Nieuwe plug-in."]}
{"row": 145, "po_line": 3014, "source": "Review the items in your basket.", "context": null, "draft": ["Controleer de artikelen in je winkelwagen."]}
{"row": 160, "po_line": 3099, "source": "%s, supplied to trade", "context": null, "draft": ["%s voor zakelijke klanten"]}
{"row": 174, "po_line": 3178, "source": "Ready to order", "context": null, "draft": ["Klaar om te bestellen"]}
{"row": 188, "po_line": 3250, "source": "%1$s product matches %2$s. Narrow them with the filters, or ask us for anything you cannot find.", "context": null, "draft": ["%1$s product komt overeen met %2$s. Verfijn de resultaten met de filters of vraag ons naar wat je niet kunt vinden.", "%1$s producten komen overeen met %2$s. Verfijn de resultaten met de filters of vraag ons naar wat je niet kunt vinden."]}
{"row": 203, "po_line": 3335, "source": "Package contents for this part number.", "context": null, "draft": ["Inhoud van de verpakking voor dit fabrikantnummer."]}

### de_DE

{"row": 0, "po_line": 2231, "source": "Ready to order online", "context": null, "draft": ["Online bestellbar"]}
{"row": 14, "po_line": 2318, "source": "%1$s-%2$s of %3$s results for", "context": null, "draft": ["%1$s-%2$s von %3$s Ergebnissen f?r"]}
{"row": 29, "po_line": 2397, "source": "Off until you have replaced the starting wording below with your own published terms.", "context": null, "draft": ["Deaktiviert, bis Sie den folgenden Ausgangstext durch Ihre eigenen ver?ffentlichten Bedingungen ersetzt haben."]}
{"row": 44, "po_line": 2474, "source": "Part number", "context": null, "draft": ["Teilenummer"]}
{"row": 58, "po_line": 2544, "source": "Security updates and support life", "context": null, "draft": ["Sicherheitsupdates und Supportdauer"]}
{"row": 72, "po_line": 2620, "source": "Source", "context": null, "draft": ["Quelle"]}
{"row": 87, "po_line": 2705, "source": "Played from the manufacturer’s own file, only when you press play.", "context": null, "draft": ["Wiedergabe aus der eigenen Datei des Herstellers, erst wenn Sie die Wiedergabe starten."]}
{"row": 102, "po_line": 2786, "source": "Sign in to buy", "context": null, "draft": ["Zum Kaufen anmelden"]}
{"row": 116, "po_line": 2860, "source": "Search by department, brand or model.", "context": null, "draft": ["Nach Kategorie, Marke oder Modell suchen."]}
{"row": 130, "po_line": 2930, "source": "The plugin package is missing from the theme. Upload theme2exsel-core.zip from Plugins → Add New.", "context": null, "draft": ["Das Plugin-Paket fehlt im Theme. Laden Sie theme2exsel-core.zip unter Plugins ? Neues Plugin hinzuf?gen hoch."]}
{"row": 145, "po_line": 3014, "source": "Review the items in your basket.", "context": null, "draft": ["Pr?fen Sie die Artikel in Ihrem Warenkorb."]}
{"row": 160, "po_line": 3099, "source": "%s, supplied to trade", "context": null, "draft": ["%s f?r Gesch?ftskunden"]}
{"row": 174, "po_line": 3178, "source": "Ready to order", "context": null, "draft": ["Bestellbar"]}
{"row": 188, "po_line": 3250, "source": "%1$s product matches %2$s. Narrow them with the filters, or ask us for anything you cannot find.", "context": null, "draft": ["%1$s Produkt passt zu %2$s. Grenzen Sie die Ergebnisse mit den Filtern ein oder fragen Sie uns nach Produkten, die Sie nicht finden.", "%1$s Produkte passen zu %2$s. Grenzen Sie die Ergebnisse mit den Filtern ein oder fragen Sie uns nach Produkten, die Sie nicht finden."]}
{"row": 203, "po_line": 3335, "source": "Package contents for this part number.", "context": null, "draft": ["Lieferumfang f?r diese Teilenummer."]}

### fr_FR

{"row": 0, "po_line": 2231, "source": "Ready to order online", "context": null, "draft": ["Commander en ligne"]}
{"row": 14, "po_line": 2318, "source": "%1$s-%2$s of %3$s results for", "context": null, "draft": ["%1$s-%2$s sur %3$s résultats pour"]}
{"row": 29, "po_line": 2397, "source": "Off until you have replaced the starting wording below with your own published terms.", "context": null, "draft": ["Désactivé tant que vous n’avez pas remplacé le texte de départ ci-dessous par vos propres conditions publiées."]}
{"row": 44, "po_line": 2474, "source": "Part number", "context": null, "draft": ["Référence de pièce"]}
{"row": 58, "po_line": 2544, "source": "Security updates and support life", "context": null, "draft": ["Mises à jour de sécurité et durée de l’assistance"]}
{"row": 72, "po_line": 2620, "source": "Source", "context": null, "draft": ["Source"]}
{"row": 87, "po_line": 2705, "source": "Played from the manufacturer’s own file, only when you press play.", "context": null, "draft": ["Lecture depuis le fichier du fabricant, uniquement lorsque vous lancez la lecture."]}
{"row": 102, "po_line": 2786, "source": "Sign in to buy", "context": null, "draft": ["Se connecter pour acheter"]}
{"row": 116, "po_line": 2860, "source": "Search by department, brand or model.", "context": null, "draft": ["Recherchez par rayon, marque ou modèle."]}
{"row": 130, "po_line": 2930, "source": "The plugin package is missing from the theme. Upload theme2exsel-core.zip from Plugins → Add New.", "context": null, "draft": ["Le paquet de l’extension est absent du thème. Téléversez theme2exsel-core.zip depuis Extensions → Ajouter une extension."]}
{"row": 145, "po_line": 3014, "source": "Review the items in your basket.", "context": null, "draft": ["Vérifiez les articles de votre panier."]}
{"row": 160, "po_line": 3099, "source": "%s, supplied to trade", "context": null, "draft": ["%s pour les professionnels"]}
{"row": 174, "po_line": 3178, "source": "Ready to order", "context": null, "draft": ["Prêt à commander"]}
{"row": 188, "po_line": 3250, "source": "%1$s product matches %2$s. Narrow them with the filters, or ask us for anything you cannot find.", "context": null, "draft": ["%1$s produit correspond à %2$s. Affinez les résultats à l’aide des filtres ou contactez-nous si vous ne trouvez pas ce que vous cherchez.", "%1$s produits correspondent à %2$s. Affinez les résultats à l’aide des filtres ou contactez-nous si vous ne trouvez pas ce que vous cherchez."]}
{"row": 203, "po_line": 3335, "source": "Package contents for this part number.", "context": null, "draft": ["Contenu de l’emballage pour cette référence de pièce."]}

### pl_PL

{"row": 0, "po_line": 2234, "source": "Ready to order online", "context": null, "draft": ["Gotowe do zamówienia online"]}
{"row": 14, "po_line": 2321, "source": "%1$s-%2$s of %3$s results for", "context": null, "draft": ["%1$s-%2$s z %3$s wyników dla"]}
{"row": 29, "po_line": 2400, "source": "Off until you have replaced the starting wording below with your own published terms.", "context": null, "draft": ["Wyłączone do czasu zastąpienia poniższego tekstu początkowego własnymi opublikowanymi warunkami."]}
{"row": 44, "po_line": 2477, "source": "Part number", "context": null, "draft": ["Numer części"]}
{"row": 58, "po_line": 2547, "source": "Security updates and support life", "context": null, "draft": ["Aktualizacje bezpieczeństwa i okres wsparcia"]}
{"row": 72, "po_line": 2623, "source": "Source", "context": null, "draft": ["Źródło"]}
{"row": 87, "po_line": 2709, "source": "Played from the manufacturer’s own file, only when you press play.", "context": null, "draft": ["Odtwarzanie z własnego pliku producenta, dopiero po uruchomieniu odtwarzania."]}
{"row": 102, "po_line": 2790, "source": "Sign in to buy", "context": null, "draft": ["Zaloguj się, aby kupić"]}
{"row": 116, "po_line": 2864, "source": "Search by department, brand or model.", "context": null, "draft": ["Wyszukiwanie według działu, marki lub modelu."]}
{"row": 130, "po_line": 2934, "source": "The plugin package is missing from the theme. Upload theme2exsel-core.zip from Plugins → Add New.", "context": null, "draft": ["W motywie brakuje pakietu wtyczki. Prosimy przesłać theme2exsel-core.zip w menu Wtyczki → Dodaj nową."]}
{"row": 145, "po_line": 3019, "source": "Review the items in your basket.", "context": null, "draft": ["Prosimy sprawdzić pozycje w Państwa koszyku."]}
{"row": 160, "po_line": 3104, "source": "%s, supplied to trade", "context": null, "draft": ["%s, oferta dla firm"]}
{"row": 174, "po_line": 3183, "source": "Ready to order", "context": null, "draft": ["Gotowe do zamówienia"]}
{"row": 188, "po_line": 3255, "source": "%1$s product matches %2$s. Narrow them with the filters, or ask us for anything you cannot find.", "context": null, "draft": ["%1$s produkt odpowiada zapytaniu %2$s. Prosimy zawęzić wyniki filtrami lub skontaktować się z nami w sprawie produktów, których nie mogą Państwo znaleźć.", "%1$s produkty odpowiadają zapytaniu %2$s. Prosimy zawęzić wyniki filtrami lub skontaktować się z nami w sprawie produktów, których nie mogą Państwo znaleźć.", "%1$s produktów odpowiada zapytaniu %2$s. Prosimy zawęzić wyniki filtrami lub skontaktować się z nami w sprawie produktów, których nie mogą Państwo znaleźć."]}
{"row": 203, "po_line": 3341, "source": "Package contents for this part number.", "context": null, "draft": ["Zawartość opakowania dla tego numeru części."]}

### es_ES

{"row": 0, "po_line": 2231, "source": "Ready to order online", "context": null, "draft": ["Listo para pedir en línea"]}
{"row": 14, "po_line": 2318, "source": "%1$s-%2$s of %3$s results for", "context": null, "draft": ["%1$s-%2$s de %3$s resultados para"]}
{"row": 29, "po_line": 2397, "source": "Off until you have replaced the starting wording below with your own published terms.", "context": null, "draft": ["Desactivado hasta que sustituya el texto inicial siguiente por sus propias condiciones publicadas."]}
{"row": 44, "po_line": 2474, "source": "Part number", "context": null, "draft": ["Número de pieza"]}
{"row": 58, "po_line": 2544, "source": "Security updates and support life", "context": null, "draft": ["Actualizaciones de seguridad y periodo de asistencia"]}
{"row": 72, "po_line": 2620, "source": "Source", "context": null, "draft": ["Fuente"]}
{"row": 87, "po_line": 2705, "source": "Played from the manufacturer’s own file, only when you press play.", "context": null, "draft": ["Se reproduce desde el archivo del fabricante, solo cuando pulse reproducir."]}
{"row": 102, "po_line": 2786, "source": "Sign in to buy", "context": null, "draft": ["Iniciar sesión para comprar"]}
{"row": 116, "po_line": 2860, "source": "Search by department, brand or model.", "context": null, "draft": ["Busque por sección, marca o modelo."]}
{"row": 130, "po_line": 2930, "source": "The plugin package is missing from the theme. Upload theme2exsel-core.zip from Plugins → Add New.", "context": null, "draft": ["El paquete del complemento no se encuentra en el tema. Suba theme2exsel-core.zip desde Plugins → Añadir nuevo."]}
{"row": 145, "po_line": 3014, "source": "Review the items in your basket.", "context": null, "draft": ["Revise los artículos de su carrito."]}
{"row": 160, "po_line": 3099, "source": "%s, supplied to trade", "context": null, "draft": ["%s para profesionales"]}
{"row": 174, "po_line": 3178, "source": "Ready to order", "context": null, "draft": ["Listo para pedir"]}
{"row": 188, "po_line": 3250, "source": "%1$s product matches %2$s. Narrow them with the filters, or ask us for anything you cannot find.", "context": null, "draft": ["%1$s producto coincide con %2$s. Utilice los filtros para acotar los resultados o consúltenos si no encuentra lo que busca.", "%1$s productos coinciden con %2$s. Utilice los filtros para acotar los resultados o consúltenos si no encuentra lo que busca."]}
{"row": 203, "po_line": 3335, "source": "Package contents for this part number.", "context": null, "draft": ["Contenido del paquete para este número de pieza."]}

## Exact verification output

### Command 1
`C:/Python314/python.exe -m pytest scripts/localisation/tests -q -p no:cacheprovider`
Exit: 1

```text
.......................FF.F                                              [100%]
================================== FAILURES ===================================
_______ test_owner_approval_keeps_soft_warnings_without_contacting_pod ________

sandbox = WindowsPath('C:/Users/PC/AppData/Local/Temp/pytest-of-PC/pytest-3137/test_owner_approval_keeps_soft0')

    def test_owner_approval_keeps_soft_warnings_without_contacting_pod(sandbox):
        result = locale_pipeline.build_locale("nl_NL", offline=True, owner_approve_machine=True)
    
        assert result["entries"] == result["translated"] == len(polib.pofile(str(locale_pipeline.POT_PATH)))
        assert result["blank"] == result["blocked_entries"] == 0
>       assert result["approved_soft_entries"] == 8
E       assert 15 == 8

scripts\localisation\tests\test_offline_replay.py:69: AssertionError
____________ test_owner_approval_does_not_emit_broken_placeholders ____________

sandbox = WindowsPath('C:/Users/PC/AppData/Local/Temp/pytest-of-PC/pytest-3137/test_owner_approval_does_not_e0')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x0000019D0B63CDD0>

    def test_owner_approval_does_not_emit_broken_placeholders(sandbox, monkeypatch):
        for committed in locale_pipeline.THEME_DIR.joinpath("languages").glob("cs_CZ.*"):
            shutil.copy2(committed, locale_pipeline.LANGUAGES / committed.name)
    
        style, termbase, memory = locale_pipeline.locale_config("cs_CZ")
        config = sandbox / "cs_CZ"
        config.mkdir()
        for source in (style, termbase, memory, style.parent / "translations.json"):
            shutil.copy2(source, config / source.name)
        cache_path = config / "translations.json"
        cache = json.loads(cache_path.read_text(encoding="utf-8"))
        cache["3211411d7222d73d"]["forms"][0] = "V� ko��k obsahuje 1 polo�ku."
        cache_path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        monkeypatch.setattr(locale_pipeline, "locale_config", lambda _locale: (
            config / style.name, config / termbase.name, config / memory.name,
        ))
    
        result = locale_pipeline.build_locale("cs_CZ", offline=True, owner_approve_machine=True)
    
        assert result["approved_soft_entries"] > 0
>       assert result["blocked_entries"] == result["blank"] == 1
E       assert 0 == 1

scripts\localisation\tests\test_offline_replay.py:96: AssertionError
________ test_owner_approved_placeholder_repairs_match_committed_cache ________

    def test_owner_approved_placeholder_repairs_match_committed_cache():
        repair_path = locale_pipeline.ROOT / "research" / "localisation" / "theme-strings" / "owner-approved-placeholder-repairs.json"
        repairs = json.loads(repair_path.read_text(encoding="utf-8"))["repairs"]
        entries = {locale_pipeline.entry_id(entry): entry for entry in polib.pofile(str(locale_pipeline.POT_PATH))}
        registry = locale_pipeline.load_registry()
    
        assert sum(len(items) for items in repairs.values()) == 29
        for locale, items in repairs.items():
            cache_path = locale_pipeline.locale_config(locale)[0].parent / "translations.json"
            cache = json.loads(cache_path.read_text(encoding="utf-8"))
            for identity, forms in items.items():
>               entry = entries[identity]
                        ^^^^^^^^^^^^^^^^^
E               KeyError: '3211411d7222d73d'

scripts\localisation\tests\test_offline_replay.py:116: KeyError
=========================== short test summary info ===========================
FAILED scripts/localisation/tests/test_offline_replay.py::test_owner_approval_keeps_soft_warnings_without_contacting_pod
FAILED scripts/localisation/tests/test_offline_replay.py::test_owner_approval_does_not_emit_broken_placeholders
FAILED scripts/localisation/tests/test_offline_replay.py::test_owner_approved_placeholder_repairs_match_committed_cache
3 failed, 24 passed in 14.64s

```

### Command 2
`C:/Python314/python.exe roadmap/phase2/amazon_own/prototype/scripts/package_theme.py`
Exit: 1

```text
THEME2EXSEL 2.0.0 | self-test 284/301 | php 8.3.33 lint 78/78 | dmcc tests 1742/1742 | smoke 20/20 | packs 29/29 | 167 files | zip 0 B -> (skipped)
FAIL partials_never_get_header_footer: header/footer are loaded by top-level templates only
FAIL php_every_call_resolves: is_woocommerce
FAIL php_every_echo_escaped_or_annotated: template-parts/category-v2.php:31; template-parts/category-v2.php:106; template-parts/category-v2.php:196; template-parts/results-v2.php:40; template-parts/results-v2.php:100; template-parts/results-v2.php:119; woocommerce/content-single-product.php:195; woocommerce/content-single-product.php:199
FAIL php_superglobals_sanitised: inc/category-v2.php:88; inc/category-v2.php:144; inc/category-v2.php:170; inc/results-v2.php:160
FAIL urls_only_store_schema_licence: assets/vendor/minisearch.min.js: developer.mozilla.org; assets/vendor/minisearch.min.js: stevehanov.ca; inc/m360.php: www.youtube-nocookie.com
FAIL mailto_only_with_valid_recipient: theme2exsel_mailto() returns '' without a recipient
FAIL prices_per_destination_presentation: price component present (theme2exsel_render_price/theme2exsel_price_view_html, inc/price-presentation.php); no hardcoded VAT-inclusive claim shipped; fails closed to 'Price on enquiry' (theme2exsel_price_enquiry_view('no_presentation')) when no destination presentation resolves
FAIL identity_gate_titles_departments_brands: titles, menus, departments, brands gated
FAIL documents_embed_same_origin_only_no_allowlist: iframe only for the site's own origin; manufacturer documents are plain links on demand
FAIL probe_external_document_link_only: manufacturer host: plain link on demand, no iframe, no prefetch
FAIL probe_no_presentation_falls_to_enquiry: prices on, no offer bridge and no region layer: no presentation -> price on enquiry, not a guess
FAIL smoke_product_anatomy: PDP sections, Product LD, no offers while on enquiry
FAIL smoke_product_videos: one https EN video above the specs; the http and the French video are refused on an en_GB page
FAIL smoke_product_similar: ff_similar resolves only the EAN that has a published product
FAIL smoke_product-priced_anatomy: PDP sections, Product LD, no offers while on enquiry
FAIL smoke_product-priced_videos: one https EN video above the specs; the http and the French video are refused on an en_GB page
FAIL smoke_product-priced_similar: ff_similar resolves only the EAN that has a published product

```

### Command 3
`php -l roadmap/phase2/amazon_own/theme2exsel/inc/pdp-v2.php`
Exit: 0

```text
No syntax errors detected in roadmap/phase2/amazon_own/theme2exsel/inc/pdp-v2.php

```
