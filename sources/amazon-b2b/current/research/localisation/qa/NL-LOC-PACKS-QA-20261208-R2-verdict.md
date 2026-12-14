# NL-LOC-PACKS-QA-20261208-R2: ACCEPT

agent: codex

Completed UTC: 2026-12-08T15:33:50.089045+00:00
Branch: `feat/l10n-packs-t2x200-20261208`.
Compared with `origin/main` (`4ecf070ddb2638e0803a7160aef0fcd4a7db8d9a`); commit parent is `46f82a15263680c66aec0648b82e64aa723c0fb2`. The remote-tracking ref advanced since Round 1 through an unrelated pricing change in seven files; the localisation baseline is unchanged. No fetch or network call was made.

Accepted up to native review. No high-severity defect found in changed lines. No native or legal approval is implied. Codex independently reviewed Claude's assembled work, with no subagents and no translation/application edits in this session. Round 1 evidence is retained unchanged. Commit identifier is supplied in the final result and global log, since this report is included in that commit.

## Findings and follow-ups

- Round 1 P1 resolved: every pack's new rows was scanned for replacement characters, question marks between letters, unexpected question marks and common UTF-8 mojibake/control markers. Zero suspects across 5,916 new entries. The four repaired locales were sampled again, including restored `f?r`, `Pr?fen`, `Gesch?ftskunden` and navigation arrows. Structural parity propagates the repaired text into MO/PHP artifacts. This heuristic scan is not native linguistic certification.
- P3 / native-review follow-up: `roadmap/phase2/amazon_own/theme2exsel/languages/fr_FR.po:2231` translates "Ready to order online" as "Commander en ligne", an action label rather than an availability state. No fabricated availability, offer or urgency claim was found; confirm the wording in its UI context during native review.
- P3 / register follow-up: `roadmap/phase2/amazon_own/theme2exsel/languages/pl_PL.po:2790` uses "Zaloguj si?" while `:3019` uses the more formal "Pa?stwa". Native review should reconcile register across CTAs and explanatory text. This does not block the draft commit under Round 2's high-severity-only rule.
- Existing test/packager failures remain follow-ups outside this card. They do not originate in the two narrow PHP changes or repaired translations.

## Acceptance evidence

- 29 packs, 608 active template keys each, 17,632 entries; 204 added and 62 stale keys removed per pack (5,916 additions total).
- Existing active translations preserved against origin/main: 29/29. No current key wrongly removed. Coverage, duplicates, empty strings, exact plural slots, placeholder parity and HTML tag parity: zero errors.
- MO/PO parity 29/29; deterministic PHP render parity 29/29; receipt SHA-256 parity 87/87. Non-English new cache forms match PO forms. en_IE uses the explicitly identified en_GB source variant.
- Provenance: 5,712 additions explicitly marked `agent:codex/machine_draft/native_review_pending/2026-12-08`; 204 en_IE additions marked `en_GB_source_variant`. No new owner approval is claimed; December provenance in receipts scopes approval to false/native review pending.
- Independent semantic samples: 15 additions each in nl_NL, de_DE, fr_FR, pl_PL, es_ES, de_AT and nl_BE, 105 entries total, spanning the new rows and plural forms. No high-severity meaning error, fabricated commercial offer or urgency found. Sample evidence is included below.
- Review CSVs: exact template keys, 608 per pack. Reviewer ZIP: 15 members, zero CRC errors or unsafe paths. Complete nl_NL review CSV is byte-identical to the live CSV; all 204 new-string CSV records exactly match the live review records.
- Secret-pattern scan: zero findings across changed files and decompressed ZIP members (private-key, AWS, GitHub and OpenAI token patterns). No .env or credentials opened.
- Scope: 182 pre-verdict candidate files, zero outside the card boundary. Own repository mutation is only this R2 verdict; both QA verdict files are included in the commit. `git diff --check` passed.
- PHP changes reviewed: two gettext calls acquire the `video title` context; the test stub adds `_x` returning its string. Escaping and call paths are preserved; no new input, network or execution surface.
- pytest: 24 passed, 3 failed. Identical unchanged offline-replay fixture failures: soft-warning count 15 vs 8, removed placeholder fixture expecting a blocked row, missing removed key `3211411d7222d73d`.
- Packager: 284/301 self-tests, exactly the same 17 failure names as Round 1; lint 78/78, DMCC 1742/1742, smoke 20/20, packs 29/29. All packager failure names matched automatically. Required pdp-v2.php lint passed.
- Generated manifest.json, assets/css/theme.min.css and screenshot.png restored and verified byte-for-byte against HEAD: 3/3.

## Execution constraints and log

The first sandbox attempt could not access PHP and failed before packager checks; pytest also encountered sandbox fixture errors. One effective full verification run followed with approved access. No further test or packager reruns occurred. The raw effective outputs are preserved below. The project graph was absent and graphify's uv launcher failed; shared-brain search and reuse gate succeeded with approved access. Reuse classification: extend_existing (existing parsers/compiler helpers reused in temporary, read-only QA automation).

Global change-log task ID: `NL-LOC-PACKS-20261208-R2`, agents Claude and Codex. The append is performed after committing this frozen report, covering every committed file with exact text patches or binary hashes; its read-back result is reported in the final packet. This report does not pre-claim a successful workbook update. No push, PR, merge or deployment.

## Per-pack counts

| Locale | Entries | New | Removed | New forms with non-ASCII | Errors |
|---|---:|---:|---:|---:|---:|
| bg_BG | 608 | 204 | 62 | 207 | 0 |
| cs_CZ | 608 | 204 | 62 | 176 | 0 |
| da_DK | 608 | 204 | 62 | 87 | 0 |
| de_AT | 608 | 204 | 62 | 89 | 0 |
| de_CH | 608 | 204 | 62 | 87 | 0 |
| de_DE | 608 | 204 | 62 | 91 | 0 |
| el | 608 | 204 | 62 | 207 | 0 |
| en_IE | 608 | 204 | 62 | 11 | 0 |
| es_ES | 608 | 204 | 62 | 114 | 0 |
| et | 608 | 204 | 62 | 109 | 0 |
| fi | 608 | 204 | 62 | 110 | 0 |
| fr_BE | 608 | 204 | 62 | 129 | 0 |
| fr_FR | 608 | 204 | 62 | 129 | 0 |
| ga | 608 | 204 | 62 | 200 | 0 |
| hr | 608 | 204 | 62 | 117 | 0 |
| hu_HU | 608 | 204 | 62 | 203 | 0 |
| it_IT | 608 | 204 | 62 | 57 | 0 |
| lt_LT | 608 | 204 | 62 | 157 | 0 |
| lv | 608 | 204 | 62 | 181 | 0 |
| mt_MT | 608 | 204 | 62 | 148 | 0 |
| nb_NO | 608 | 204 | 62 | 89 | 0 |
| nl_BE | 608 | 204 | 62 | 22 | 0 |
| nl_NL | 608 | 204 | 62 | 22 | 0 |
| pl_PL | 608 | 204 | 62 | 144 | 0 |
| pt_PT | 608 | 204 | 62 | 125 | 0 |
| ro_RO | 608 | 204 | 62 | 170 | 0 |
| sk_SK | 608 | 204 | 62 | 186 | 0 |
| sl_SI | 608 | 204 | 62 | 114 | 0 |
| sv_SE | 608 | 204 | 62 | 136 | 0 |

# Round 2 semantic sample evidence


## de_AT

{"line": 2231, "source": "Ready to order online", "context": null, "draft": ["Online bestellbar"]}

{"line": 2318, "source": "%1$s-%2$s of %3$s results for", "context": null, "draft": ["%1$s-%2$s von %3$s Ergebnissen für"]}

{"line": 2397, "source": "Off until you have replaced the starting wording below with your own published terms.", "context": null, "draft": ["Deaktiviert, bis Sie den Ausgangstext unten durch Ihre eigenen veröffentlichten Geschäftsbedingungen ersetzt haben."]}

{"line": 2474, "source": "Part number", "context": null, "draft": ["Teilenummer"]}

{"line": 2544, "source": "Security updates and support life", "context": null, "draft": ["Sicherheitsupdates und Supportdauer"]}

{"line": 2620, "source": "Source", "context": null, "draft": ["Quelle"]}

{"line": 2705, "source": "Played from the manufacturer’s own file, only when you press play.", "context": null, "draft": ["Wird aus der eigenen Datei des Herstellers abgespielt, sobald Sie die Wiedergabe starten."]}

{"line": 2786, "source": "Sign in to buy", "context": null, "draft": ["Zum Kaufen anmelden"]}

{"line": 2860, "source": "Search by department, brand or model.", "context": null, "draft": ["Nach Produktbereich, Marke oder Modell suchen."]}

{"line": 2930, "source": "The plugin package is missing from the theme. Upload theme2exsel-core.zip from Plugins → Add New.", "context": null, "draft": ["Das Plugin-Paket fehlt im Theme. Laden Sie theme2exsel-core.zip unter Plugins → Installieren hoch."]}

{"line": 3014, "source": "Review the items in your basket.", "context": null, "draft": ["Prüfen Sie die Artikel in Ihrem Warenkorb."]}

{"line": 3099, "source": "%s, supplied to trade", "context": null, "draft": ["%s für Geschäftskunden"]}

{"line": 3178, "source": "Ready to order", "context": null, "draft": ["Bestellbar"]}

{"line": 3250, "source": "%1$s product matches %2$s. Narrow them with the filters, or ask us for anything you cannot find.", "context": null, "draft": ["%1$s Produkt entspricht %2$s. Grenzen Sie die Ergebnisse mit den Filtern ein oder fragen Sie uns, wenn Sie etwas nicht finden.", "%1$s Produkte entsprechen %2$s. Grenzen Sie die Ergebnisse mit den Filtern ein oder fragen Sie uns, wenn Sie etwas nicht finden."]}

{"line": 3335, "source": "Package contents for this part number.", "context": null, "draft": ["Lieferumfang für diese Teilenummer."]}


## de_DE

{"line": 2231, "source": "Ready to order online", "context": null, "draft": ["Online bestellbar"]}

{"line": 2318, "source": "%1$s-%2$s of %3$s results for", "context": null, "draft": ["%1$s-%2$s von %3$s Ergebnissen für"]}

{"line": 2397, "source": "Off until you have replaced the starting wording below with your own published terms.", "context": null, "draft": ["Deaktiviert, bis Sie den Ausgangstext unten durch Ihre eigenen veröffentlichten Geschäftsbedingungen ersetzt haben."]}

{"line": 2474, "source": "Part number", "context": null, "draft": ["Teilenummer"]}

{"line": 2544, "source": "Security updates and support life", "context": null, "draft": ["Sicherheitsupdates und Supportdauer"]}

{"line": 2620, "source": "Source", "context": null, "draft": ["Quelle"]}

{"line": 2705, "source": "Played from the manufacturer’s own file, only when you press play.", "context": null, "draft": ["Wird aus der eigenen Datei des Herstellers abgespielt, sobald Sie die Wiedergabe starten."]}

{"line": 2786, "source": "Sign in to buy", "context": null, "draft": ["Zum Kaufen anmelden"]}

{"line": 2860, "source": "Search by department, brand or model.", "context": null, "draft": ["Nach Produktbereich, Marke oder Modell suchen."]}

{"line": 2930, "source": "The plugin package is missing from the theme. Upload theme2exsel-core.zip from Plugins → Add New.", "context": null, "draft": ["Das Plugin-Paket fehlt im Theme. Laden Sie theme2exsel-core.zip unter Plugins → Installieren hoch."]}

{"line": 3014, "source": "Review the items in your basket.", "context": null, "draft": ["Prüfen Sie die Artikel in Ihrem Warenkorb."]}

{"line": 3099, "source": "%s, supplied to trade", "context": null, "draft": ["%s für Geschäftskunden"]}

{"line": 3178, "source": "Ready to order", "context": null, "draft": ["Bestellbar"]}

{"line": 3250, "source": "%1$s product matches %2$s. Narrow them with the filters, or ask us for anything you cannot find.", "context": null, "draft": ["%1$s Produkt entspricht %2$s. Grenzen Sie die Ergebnisse mit den Filtern ein oder fragen Sie uns, wenn Sie etwas nicht finden.", "%1$s Produkte entsprechen %2$s. Grenzen Sie die Ergebnisse mit den Filtern ein oder fragen Sie uns, wenn Sie etwas nicht finden."]}

{"line": 3335, "source": "Package contents for this part number.", "context": null, "draft": ["Lieferumfang für diese Teilenummer."]}


## es_ES

{"line": 2231, "source": "Ready to order online", "context": null, "draft": ["Listo para pedir en línea"]}

{"line": 2318, "source": "%1$s-%2$s of %3$s results for", "context": null, "draft": ["%1$s-%2$s de %3$s resultados para"]}

{"line": 2397, "source": "Off until you have replaced the starting wording below with your own published terms.", "context": null, "draft": ["Desactivado hasta que sustituya el texto inicial siguiente por sus propias condiciones publicadas."]}

{"line": 2474, "source": "Part number", "context": null, "draft": ["Número de pieza"]}

{"line": 2544, "source": "Security updates and support life", "context": null, "draft": ["Actualizaciones de seguridad y periodo de asistencia"]}

{"line": 2620, "source": "Source", "context": null, "draft": ["Fuente"]}

{"line": 2705, "source": "Played from the manufacturer’s own file, only when you press play.", "context": null, "draft": ["Se reproduce desde el archivo del fabricante, solo cuando pulse reproducir."]}

{"line": 2786, "source": "Sign in to buy", "context": null, "draft": ["Iniciar sesión para comprar"]}

{"line": 2860, "source": "Search by department, brand or model.", "context": null, "draft": ["Busque por sección, marca o modelo."]}

{"line": 2930, "source": "The plugin package is missing from the theme. Upload theme2exsel-core.zip from Plugins → Add New.", "context": null, "draft": ["El paquete del complemento no se encuentra en el tema. Suba theme2exsel-core.zip desde Plugins → Añadir nuevo."]}

{"line": 3014, "source": "Review the items in your basket.", "context": null, "draft": ["Revise los artículos de su carrito."]}

{"line": 3099, "source": "%s, supplied to trade", "context": null, "draft": ["%s para profesionales"]}

{"line": 3178, "source": "Ready to order", "context": null, "draft": ["Listo para pedir"]}

{"line": 3250, "source": "%1$s product matches %2$s. Narrow them with the filters, or ask us for anything you cannot find.", "context": null, "draft": ["%1$s producto coincide con %2$s. Utilice los filtros para acotar los resultados o consúltenos si no encuentra lo que busca.", "%1$s productos coinciden con %2$s. Utilice los filtros para acotar los resultados o consúltenos si no encuentra lo que busca."]}

{"line": 3335, "source": "Package contents for this part number.", "context": null, "draft": ["Contenido del paquete para este número de pieza."]}


## fr_FR

{"line": 2231, "source": "Ready to order online", "context": null, "draft": ["Commander en ligne"]}

{"line": 2318, "source": "%1$s-%2$s of %3$s results for", "context": null, "draft": ["%1$s-%2$s sur %3$s résultats pour"]}

{"line": 2397, "source": "Off until you have replaced the starting wording below with your own published terms.", "context": null, "draft": ["Désactivé tant que vous n’avez pas remplacé le texte de départ ci-dessous par vos propres conditions publiées."]}

{"line": 2474, "source": "Part number", "context": null, "draft": ["Référence de pièce"]}

{"line": 2544, "source": "Security updates and support life", "context": null, "draft": ["Mises à jour de sécurité et durée de l’assistance"]}

{"line": 2620, "source": "Source", "context": null, "draft": ["Source"]}

{"line": 2705, "source": "Played from the manufacturer’s own file, only when you press play.", "context": null, "draft": ["Lecture depuis le fichier du fabricant, uniquement lorsque vous lancez la lecture."]}

{"line": 2786, "source": "Sign in to buy", "context": null, "draft": ["Se connecter pour acheter"]}

{"line": 2860, "source": "Search by department, brand or model.", "context": null, "draft": ["Recherchez par rayon, marque ou modèle."]}

{"line": 2930, "source": "The plugin package is missing from the theme. Upload theme2exsel-core.zip from Plugins → Add New.", "context": null, "draft": ["Le paquet de l’extension est absent du thème. Téléversez theme2exsel-core.zip depuis Extensions → Ajouter une extension."]}

{"line": 3014, "source": "Review the items in your basket.", "context": null, "draft": ["Vérifiez les articles de votre panier."]}

{"line": 3099, "source": "%s, supplied to trade", "context": null, "draft": ["%s pour les professionnels"]}

{"line": 3178, "source": "Ready to order", "context": null, "draft": ["Prêt à commander"]}

{"line": 3250, "source": "%1$s product matches %2$s. Narrow them with the filters, or ask us for anything you cannot find.", "context": null, "draft": ["%1$s produit correspond à %2$s. Affinez les résultats à l’aide des filtres ou contactez-nous si vous ne trouvez pas ce que vous cherchez.", "%1$s produits correspondent à %2$s. Affinez les résultats à l’aide des filtres ou contactez-nous si vous ne trouvez pas ce que vous cherchez."]}

{"line": 3335, "source": "Package contents for this part number.", "context": null, "draft": ["Contenu de l’emballage pour cette référence de pièce."]}


## nl_BE

{"line": 2231, "source": "Ready to order online", "context": null, "draft": ["Direct online te bestellen"]}

{"line": 2318, "source": "%1$s-%2$s of %3$s results for", "context": null, "draft": ["%1$s-%2$s van %3$s resultaten voor"]}

{"line": 2397, "source": "Off until you have replaced the starting wording below with your own published terms.", "context": null, "draft": ["Uitgeschakeld totdat je de voorbeeldtekst hieronder hebt vervangen door je eigen gepubliceerde voorwaarden."]}

{"line": 2474, "source": "Part number", "context": null, "draft": ["Onderdeelnummer"]}

{"line": 2544, "source": "Security updates and support life", "context": null, "draft": ["Beveiligingsupdates en ondersteuningsduur"]}

{"line": 2620, "source": "Source", "context": null, "draft": ["Bron"]}

{"line": 2705, "source": "Played from the manufacturer’s own file, only when you press play.", "context": null, "draft": ["Afgespeeld vanuit het eigen bestand van de fabrikant, pas wanneer je op afspelen drukt."]}

{"line": 2786, "source": "Sign in to buy", "context": null, "draft": ["Log in om te kopen"]}

{"line": 2860, "source": "Search by department, brand or model.", "context": null, "draft": ["Zoek op categorie, merk of model."]}

{"line": 2930, "source": "The plugin package is missing from the theme. Upload theme2exsel-core.zip from Plugins → Add New.", "context": null, "draft": ["Het pluginpakket ontbreekt in het thema. Upload theme2exsel-core.zip via Plugins → Nieuwe plugin toevoegen."]}

{"line": 3014, "source": "Review the items in your basket.", "context": null, "draft": ["Controleer de artikelen in je winkelwagen."]}

{"line": 3099, "source": "%s, supplied to trade", "context": null, "draft": ["%s voor zakelijke klanten"]}

{"line": 3178, "source": "Ready to order", "context": null, "draft": ["Direct te bestellen"]}

{"line": 3250, "source": "%1$s product matches %2$s. Narrow them with the filters, or ask us for anything you cannot find.", "context": null, "draft": ["%1$s product komt overeen met %2$s. Verfijn de resultaten met de filters of vraag ons naar wat je niet kunt vinden.", "%1$s producten komen overeen met %2$s. Verfijn de resultaten met de filters of vraag ons naar wat je niet kunt vinden."]}

{"line": 3335, "source": "Package contents for this part number.", "context": null, "draft": ["Inhoud van de verpakking voor dit onderdeelnummer."]}


## nl_NL

{"line": 2231, "source": "Ready to order online", "context": null, "draft": ["Direct online te bestellen"]}

{"line": 2318, "source": "%1$s-%2$s of %3$s results for", "context": null, "draft": ["%1$s-%2$s van %3$s resultaten voor"]}

{"line": 2397, "source": "Off until you have replaced the starting wording below with your own published terms.", "context": null, "draft": ["Uitgeschakeld totdat je de voorbeeldtekst hieronder hebt vervangen door je eigen gepubliceerde voorwaarden."]}

{"line": 2474, "source": "Part number", "context": null, "draft": ["Fabrikantnummer"]}

{"line": 2544, "source": "Security updates and support life", "context": null, "draft": ["Beveiligingsupdates en ondersteuningsduur"]}

{"line": 2620, "source": "Source", "context": null, "draft": ["Bron"]}

{"line": 2705, "source": "Played from the manufacturer’s own file, only when you press play.", "context": null, "draft": ["Afgespeeld vanuit het eigen bestand van de fabrikant, pas wanneer je op afspelen drukt."]}

{"line": 2786, "source": "Sign in to buy", "context": null, "draft": ["Log in om te kopen"]}

{"line": 2860, "source": "Search by department, brand or model.", "context": null, "draft": ["Zoek op categorie, merk of model."]}

{"line": 2930, "source": "The plugin package is missing from the theme. Upload theme2exsel-core.zip from Plugins → Add New.", "context": null, "draft": ["Het pluginpakket ontbreekt in het thema. Upload theme2exsel-core.zip via Plugins → Nieuwe plugin toevoegen."]}

{"line": 3014, "source": "Review the items in your basket.", "context": null, "draft": ["Controleer de artikelen in je winkelwagen."]}

{"line": 3099, "source": "%s, supplied to trade", "context": null, "draft": ["%s voor zakelijke klanten"]}

{"line": 3178, "source": "Ready to order", "context": null, "draft": ["Direct te bestellen"]}

{"line": 3250, "source": "%1$s product matches %2$s. Narrow them with the filters, or ask us for anything you cannot find.", "context": null, "draft": ["%1$s product komt overeen met %2$s. Verfijn de resultaten met de filters of vraag ons naar wat je niet kunt vinden.", "%1$s producten komen overeen met %2$s. Verfijn de resultaten met de filters of vraag ons naar wat je niet kunt vinden."]}

{"line": 3335, "source": "Package contents for this part number.", "context": null, "draft": ["Inhoud van de verpakking voor dit fabrikantnummer."]}


## pl_PL

{"line": 2234, "source": "Ready to order online", "context": null, "draft": ["Gotowe do zamówienia online"]}

{"line": 2321, "source": "%1$s-%2$s of %3$s results for", "context": null, "draft": ["%1$s-%2$s z %3$s wyników dla"]}

{"line": 2400, "source": "Off until you have replaced the starting wording below with your own published terms.", "context": null, "draft": ["Wyłączone do czasu zastąpienia poniższego tekstu początkowego własnymi opublikowanymi warunkami."]}

{"line": 2477, "source": "Part number", "context": null, "draft": ["Numer części"]}

{"line": 2547, "source": "Security updates and support life", "context": null, "draft": ["Aktualizacje bezpieczeństwa i okres wsparcia"]}

{"line": 2623, "source": "Source", "context": null, "draft": ["Źródło"]}

{"line": 2709, "source": "Played from the manufacturer’s own file, only when you press play.", "context": null, "draft": ["Odtwarzanie z własnego pliku producenta, dopiero po uruchomieniu odtwarzania."]}

{"line": 2790, "source": "Sign in to buy", "context": null, "draft": ["Zaloguj się, aby kupić"]}

{"line": 2864, "source": "Search by department, brand or model.", "context": null, "draft": ["Wyszukiwanie według działu, marki lub modelu."]}

{"line": 2934, "source": "The plugin package is missing from the theme. Upload theme2exsel-core.zip from Plugins → Add New.", "context": null, "draft": ["W motywie brakuje pakietu wtyczki. Prosimy przesłać theme2exsel-core.zip w menu Wtyczki → Dodaj nową."]}

{"line": 3019, "source": "Review the items in your basket.", "context": null, "draft": ["Prosimy sprawdzić pozycje w Państwa koszyku."]}

{"line": 3104, "source": "%s, supplied to trade", "context": null, "draft": ["%s, oferta dla firm"]}

{"line": 3183, "source": "Ready to order", "context": null, "draft": ["Gotowe do zamówienia"]}

{"line": 3255, "source": "%1$s product matches %2$s. Narrow them with the filters, or ask us for anything you cannot find.", "context": null, "draft": ["%1$s produkt odpowiada zapytaniu %2$s. Prosimy zawęzić wyniki filtrami lub skontaktować się z nami w sprawie produktów, których nie mogą Państwo znaleźć.", "%1$s produkty odpowiadają zapytaniu %2$s. Prosimy zawęzić wyniki filtrami lub skontaktować się z nami w sprawie produktów, których nie mogą Państwo znaleźć.", "%1$s produktów odpowiada zapytaniu %2$s. Prosimy zawęzić wyniki filtrami lub skontaktować się z nami w sprawie produktów, których nie mogą Państwo znaleźć."]}

{"line": 3341, "source": "Package contents for this part number.", "context": null, "draft": ["Zawartość opakowania dla tego numeru części."]}


## Character scan suspects

## Effective verification outputs

### pytest

```text
.......................FF.F                                              [100%]
================================== FAILURES ===================================
_______ test_owner_approval_keeps_soft_warnings_without_contacting_pod ________

sandbox = WindowsPath('C:/Users/PC/AppData/Local/Temp/pytest-of-PC/pytest-3140/test_owner_approval_keeps_soft0')

    def test_owner_approval_keeps_soft_warnings_without_contacting_pod(sandbox):
        result = locale_pipeline.build_locale("nl_NL", offline=True, owner_approve_machine=True)
    
        assert result["entries"] == result["translated"] == len(polib.pofile(str(locale_pipeline.POT_PATH)))
        assert result["blank"] == result["blocked_entries"] == 0
>       assert result["approved_soft_entries"] == 8
E       assert 16 == 8

scripts\localisation\tests\test_offline_replay.py:69: AssertionError
____________ test_owner_approval_does_not_emit_broken_placeholders ____________

sandbox = WindowsPath('C:/Users/PC/AppData/Local/Temp/pytest-of-PC/pytest-3140/test_owner_approval_does_not_e0')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x0000017F4D3E0F50>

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
============================== warnings summary ===============================
C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-9fc74e5d-441c-4dc2-bb94-b7e3d3ae6248\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-9fc74e5d-441c-4dc2-bb94-b7e3d3ae6248\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-dbfa4bf5-3bb6-4c1c-8c01-fbc35e52072c\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-dbfa4bf5-3bb6-4c1c-8c01-fbc35e52072c\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-f604380e-8368-4c50-9b5c-9b78d68fdf69\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-f604380e-8368-4c50-9b5c-9b78d68fdf69\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-9b90966b-0fac-4fe3-b412-d8296c0c14f4\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-9b90966b-0fac-4fe3-b412-d8296c0c14f4\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-70518cb6-3b96-434f-96f6-ac2302aacf72\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-70518cb6-3b96-434f-96f6-ac2302aacf72\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-e56b5040-8be0-490d-ab57-39b41dbd99bd\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-e56b5040-8be0-490d-ab57-39b41dbd99bd\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-8ad93821-38b1-480e-a5e8-dc771cba82a6\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-8ad93821-38b1-480e-a5e8-dc771cba82a6\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-a01fb4c3-c8ba-4156-b4ce-3374d68c285f\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-a01fb4c3-c8ba-4156-b4ce-3374d68c285f\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-f95d2fbb-f841-4ff3-b989-9de33899377e\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-f95d2fbb-f841-4ff3-b989-9de33899377e\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-a6049c73-4dc5-43c7-a3b8-3bd07021242b\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-a6049c73-4dc5-43c7-a3b8-3bd07021242b\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-7dda130b-9f1d-4087-ab12-c80f5dba7447\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-7dda130b-9f1d-4087-ab12-c80f5dba7447\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-955e3ff1-f7a1-4b75-86cb-506ef1b17431\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-955e3ff1-f7a1-4b75-86cb-506ef1b17431\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-c43cf436-0c32-46f0-bb61-8623882bc911\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-c43cf436-0c32-46f0-bb61-8623882bc911\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-fd741dc4-9ab2-4be2-9a31-327c69eafea2\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-fd741dc4-9ab2-4be2-9a31-327c69eafea2\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-244adef9-8fde-4ea0-a4d7-1663482d874c\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-244adef9-8fde-4ea0-a4d7-1663482d874c\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-33346383-c49c-43dd-96d1-3a9f7ea7d562\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-33346383-c49c-43dd-96d1-3a9f7ea7d562\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-7fb5345d-e1e4-4c35-a3f7-d86bfdc375a0\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-7fb5345d-e1e4-4c35-a3f7-d86bfdc375a0\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-888cf945-8813-43a4-9367-53d0c85bc3f4\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-888cf945-8813-43a4-9367-53d0c85bc3f4\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-de848dfe-55a4-4f13-9e09-73f23c630129\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-de848dfe-55a4-4f13-9e09-73f23c630129\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-4d78a1dc-2678-4759-a66c-3140353f0341\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-4d78a1dc-2678-4759-a66c-3140353f0341\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-5fd06e7c-8046-4855-bb78-31d8db33d8d6\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-5fd06e7c-8046-4855-bb78-31d8db33d8d6\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-20a6fca7-0f09-4502-90d1-3974a774bb8d\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-20a6fca7-0f09-4502-90d1-3974a774bb8d\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-7b793798-ddf2-4df7-8ec8-31a5bac0f729\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-7b793798-ddf2-4df7-8ec8-31a5bac0f729\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-82b49e3f-ae6a-47cc-afb0-b64b03235d18\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-82b49e3f-ae6a-47cc-afb0-b64b03235d18\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-0e0f62b8-5df8-400b-be93-8222c60667e1\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-0e0f62b8-5df8-400b-be93-8222c60667e1\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-7beae323-049b-4ebd-8f03-71d2efce74fc\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-7beae323-049b-4ebd-8f03-71d2efce74fc\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-01bf63a1-df3f-4a73-a700-b0816038153d\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-01bf63a1-df3f-4a73-a700-b0816038153d\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-bcd8a5ba-f897-4d1f-89f2-fa2263989faf\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-bcd8a5ba-f897-4d1f-89f2-fa2263989faf\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-1021aece-eb8e-4330-8b25-698649691cff\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-1021aece-eb8e-4330-8b25-698649691cff\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-51e524bc-e8e1-4bed-a545-588da8db3b56\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-51e524bc-e8e1-4bed-a545-588da8db3b56\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-e90eb433-31d9-49bd-b45e-e631841eed90\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-e90eb433-31d9-49bd-b45e-e631841eed90\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-ce7aee4e-5851-446b-b1c8-69758ef51127\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-ce7aee4e-5851-446b-b1c8-69758ef51127\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-a05cec72-44b6-4512-b3c5-a22ec81b5802\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-a05cec72-44b6-4512-b3c5-a22ec81b5802\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-a060666b-e3e6-4f39-a3f6-a22dc1b967fc\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-a060666b-e3e6-4f39-a3f6-a22dc1b967fc\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-846489a5-c828-4c45-98c2-901e1646555b\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-846489a5-c828-4c45-98c2-901e1646555b\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-1b516c30-c22b-4cfb-aec9-e1955de79a78\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-1b516c30-c22b-4cfb-aec9-e1955de79a78\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-8bba4597-70d6-4706-8615-f8d6ce1e93b5\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-8bba4597-70d6-4706-8615-f8d6ce1e93b5\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-44287c5c-cea3-425d-a9e7-6af3aee6ed69\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-44287c5c-cea3-425d-a9e7-6af3aee6ed69\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-5d055eb4-8140-47a6-ba72-b6d00b62028e\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-5d055eb4-8140-47a6-ba72-b6d00b62028e\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-83dab3bf-bfb6-473f-ad94-dcd0230b2dfd\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-83dab3bf-bfb6-473f-ad94-dcd0230b2dfd\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-ab8699fd-438a-4dbb-82f4-f01c10a4dd1a\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-ab8699fd-438a-4dbb-82f4-f01c10a4dd1a\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-e2525533-f958-4f18-881a-24d10150731e\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-e2525533-f958-4f18-881a-24d10150731e\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-b0a87873-68ea-4366-968f-51b76b281952\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-b0a87873-68ea-4366-968f-51b76b281952\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-39de796a-c5d9-46bc-9aea-a2e65d7f7f0a\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-39de796a-c5d9-46bc-9aea-a2e65d7f7f0a\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-3102361b-2d1a-4474-80e0-6ac7ac59c40b\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-3102361b-2d1a-4474-80e0-6ac7ac59c40b\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-76da0403-744e-4005-8e09-1ca52940adee\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-76da0403-744e-4005-8e09-1ca52940adee\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-3819385b-eba8-4d2b-b74b-c5397edf58ae\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-3819385b-eba8-4d2b-b74b-c5397edf58ae\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-17c46806-bd05-43b5-b939-b70768f12576\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-17c46806-bd05-43b5-b939-b70768f12576\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-472d487b-ed4d-4547-b628-25825dfb384b\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-472d487b-ed4d-4547-b628-25825dfb384b\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-96519aee-f325-423a-b432-797464a06176\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-96519aee-f325-423a-b432-797464a06176\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-c0980758-0715-4b53-8ed9-20752bafe9ad\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-c0980758-0715-4b53-8ed9-20752bafe9ad\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-be18c991-fd33-48c8-a7df-065c2e16933d\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-be18c991-fd33-48c8-a7df-065c2e16933d\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-78ef6f2d-a6b5-400c-9384-027118cb8a02\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-78ef6f2d-a6b5-400c-9384-027118cb8a02\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-9391082c-1da3-42a4-95c4-47dab889a95b\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-9391082c-1da3-42a4-95c4-47dab889a95b\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-1850524c-05c6-4ba2-9a7e-723d54f20ee0\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-1850524c-05c6-4ba2-9a7e-723d54f20ee0\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-4c0b8d43-3f95-4f5a-b422-92ef160dd7eb\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-4c0b8d43-3f95-4f5a-b422-92ef160dd7eb\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-bb7d36ad-b978-49d2-9894-a0475dfa6388\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-bb7d36ad-b978-49d2-9894-a0475dfa6388\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-48f510f6-b32b-4f0a-b7ed-29e6831ada68\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-48f510f6-b32b-4f0a-b7ed-29e6831ada68\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-6ab990d7-8080-4b0c-94d2-13480dcb9a98\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-6ab990d7-8080-4b0c-94d2-13480dcb9a98\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-793fbe28-057c-4024-852a-78fe3d9ad53a\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-793fbe28-057c-4024-852a-78fe3d9ad53a\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-4817453e-6dfd-487e-be4b-ab11415b2094\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-4817453e-6dfd-487e-be4b-ab11415b2094\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-08dfffa1-919b-438d-a517-de461e957424\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-08dfffa1-919b-438d-a517-de461e957424\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-d0920548-6a8a-41eb-930c-5a440e707132\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-d0920548-6a8a-41eb-930c-5a440e707132\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-1525ead4-b49a-4732-8a05-ea5bc0dff778\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-1525ead4-b49a-4732-8a05-ea5bc0dff778\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-68c3e1b8-6208-435a-8fa3-280a1dd2b391\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-68c3e1b8-6208-435a-8fa3-280a1dd2b391\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-09712f10-1290-4c0a-9b21-2ee01b564cd8\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-09712f10-1290-4c0a-9b21-2ee01b564cd8\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-473c1d00-b1e0-4884-9c77-b9da221c4e7b\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-473c1d00-b1e0-4884-9c77-b9da221c4e7b\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-ea950edb-8f7f-4d65-b960-e0cc702a8b62\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-ea950edb-8f7f-4d65-b960-e0cc702a8b62\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-7ea54e40-d43e-4eda-b133-14da3b2aef70\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-7ea54e40-d43e-4eda-b133-14da3b2aef70\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-6d9efdce-db31-4224-83fb-7026bab8d06f\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-6d9efdce-db31-4224-83fb-7026bab8d06f\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-90ff20d1-f9c1-429c-b516-7c7ec672be7f\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-90ff20d1-f9c1-429c-b516-7c7ec672be7f\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-594fa7d1-1a11-428a-b2ad-3ff196989ab9\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-594fa7d1-1a11-428a-b2ad-3ff196989ab9\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-be8c5cce-731b-4f80-aef8-bf8d020696f2\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-be8c5cce-731b-4f80-aef8-bf8d020696f2\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-53ae46ce-8146-4995-bea4-c6ebc50c2af9\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-53ae46ce-8146-4995-bea4-c6ebc50c2af9\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-c6c474b0-edf2-47ef-89f8-853c4de30fd2\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-c6c474b0-edf2-47ef-89f8-853c4de30fd2\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-934ac684-298c-4a84-955e-f0e9c9f4e5a0\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-934ac684-298c-4a84-955e-f0e9c9f4e5a0\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-5a82419b-11a4-41a0-a1af-a713531ce289\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-5a82419b-11a4-41a0-a1af-a713531ce289\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-eddfbf01-8685-4b89-9b0c-b7f8e9167719\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-eddfbf01-8685-4b89-9b0c-b7f8e9167719\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-2cd637e4-da43-41cd-a43d-b44ec4586928\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-2cd637e4-da43-41cd-a43d-b44ec4586928\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-b7a536a5-3751-4f7f-bac3-92ee659d4df1\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-b7a536a5-3751-4f7f-bac3-92ee659d4df1\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-ac4724d2-df86-42ea-836d-9d1463ccc452\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-ac4724d2-df86-42ea-836d-9d1463ccc452\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-db8d9d7f-05b7-41fa-ad06-eecc90e41709\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-db8d9d7f-05b7-41fa-ad06-eecc90e41709\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-59608f34-1fd8-4bbc-9faa-b7e0b0662088\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-59608f34-1fd8-4bbc-9faa-b7e0b0662088\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-c852e975-7ae2-418c-8a2e-2b1e7d04212f\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-c852e975-7ae2-418c-8a2e-2b1e7d04212f\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-12554d12-7205-47b0-b54c-30b58594e232\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-12554d12-7205-47b0-b54c-30b58594e232\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-24e54d47-3a27-4520-ad01-63793198777c\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-24e54d47-3a27-4520-ad01-63793198777c\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-ac3f35af-c841-4ff0-a748-115acde6e891\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-ac3f35af-c841-4ff0-a748-115acde6e891\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-7b7f18b4-134f-4b22-8e28-f3bc34e96e67\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-7b7f18b4-134f-4b22-8e28-f3bc34e96e67\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-8404b68b-1a62-411a-ad9b-c4da26773737\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-8404b68b-1a62-411a-ad9b-c4da26773737\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-acebe10b-22a6-4900-be97-3c3ebd38b7fa\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-acebe10b-22a6-4900-be97-3c3ebd38b7fa\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-258bfe62-bdab-44da-9556-c93ce11688fc\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-258bfe62-bdab-44da-9556-c93ce11688fc\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-0f050e81-66b7-4ab1-856f-d279f68efffa\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-0f050e81-66b7-4ab1-856f-d279f68efffa\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-697ce52f-f6df-4390-b1ad-730a1fe13187\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-697ce52f-f6df-4390-b1ad-730a1fe13187\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-11c37772-63a8-4371-98ed-aeb01739b738\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-11c37772-63a8-4371-98ed-aeb01739b738\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-482ee547-7d74-4827-84e2-ca61d9ada204\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-482ee547-7d74-4827-84e2-ca61d9ada204\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-2f3a5b0a-cd91-4850-9d4f-aa51c1bfb644\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-2f3a5b0a-cd91-4850-9d4f-aa51c1bfb644\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-9fc24e74-1d29-4882-b279-08431c1e1882\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-9fc24e74-1d29-4882-b279-08431c1e1882\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-a568756c-2ed8-46f0-bce7-06af0162507f\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-a568756c-2ed8-46f0-bce7-06af0162507f\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102
  C:\Users\PC\AppData\Roaming\Python\Python314\site-packages\_pytest\pathlib.py:102: PytestWarning: (rm_rf) unknown function <built-in function scandir> when removing \\?\C:\Users\PC\AppData\Local\Temp\pytest-of-PC\garbage-47a8cc7a-a510-43d0-8fbc-9e96fc02690d\test_screen_refuses_unreadable0\old\locked:
  <class 'PermissionError'>: [WinError 5] Access is denied: '\\\\?\\C:\\Users\\PC\\AppData\\Local\\Temp\\pytest-of-PC\\garbage-47a8cc7a-a510-43d0-8fbc-9e96fc02690d\\test_screen_refuses_unreadable0\\old\\locked'
    warnings.warn(

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
FAILED scripts/localisation/tests/test_offline_replay.py::test_owner_approval_keeps_soft_warnings_without_contacting_pod
FAILED scripts/localisation/tests/test_offline_replay.py::test_owner_approval_does_not_emit_broken_placeholders
FAILED scripts/localisation/tests/test_offline_replay.py::test_owner_approved_placeholder_repairs_match_committed_cache
3 failed, 24 passed, 99 warnings in 8.35s

```

### packager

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

### php

```text
No syntax errors detected in roadmap/phase2/amazon_own/theme2exsel/inc/pdp-v2.php

```