# Envision Connect business email (S13): DRAFT WRITER, suppression, unsubscribe, bounces

**Nothing in this code sends an email (founder ruling R29).** It writes complete drafts (To, Subject, body, From, Reply-To,
List-Unsubscribe header and a visible unsubscribe line) into a local folder or the Drafts folder of a mailbox. The founder reads each
draft and presses Send himself, in small batches (5 a day from trade@ in week 1, 10 from week 2, never above 20 across both mailboxes without his say).

Two identities, each with one purpose (founder R29 amended, 2 Dec 2026: no subdomain, a new mailbox on the main domain):
- `trade@envision-connect.com` (`--mailbox trade`, the default): introductions to business contacts. From and Reply-To are trade@, so replies return to trade@, apart from staff mail.
- `sales@envision-connect.com` (`--mailbox main`): one-to-one mail to proven Envision Connect customers (store mail stays here too, R24). Sessions never need sales@'s credential for campaigns.
The gate refuses a trade@ draft that claims a proven past dealing and a sales@ draft that is an introduction. Setup, warm-up and stop rules: `SETUP_SHEET.md` (no DNS change is needed: SPF, DKIM and DMARC are per domain and already pass).

Customer data stays on this PC: the suppression list, token key and draft ledger live in `ENVISION_MAIL_HOME`
(default `%LOCALAPPDATA%\EnvisionMail`), outside the repo. Nothing is uploaded to a third-party service.

Code: `scripts/envision_mail/` (run `python scripts/envision_mail/run.py <command>`). Tests: `tests/envision_mail/`,
`qa/envision-connect/test_unsubscribe.php`. Store side: `mu-plugins/envision-unsubscribe.php`.

## 0. Primary email rule (founder directive, 2 Dec 2026): one business per email

Full text: `C:\Users\PC\skill-webhook\pc-maintenance\PRIMARY-EMAIL-RULE.md`. A draft speaks only as the business it is written for.
It never names, hints at, links to or compares with any other business the founder owns or owned, and never claims a past dealing
the sending business's own records do not prove. `scripts/envision_mail/primary_rule.py` is a hard, fail-closed gate that runs
**first** (before suppression, in `dry-run` and in `write-drafts`; a refused draft writes no file and nothing to a mailbox).

Every batch row carries (the `adapt-warm` command fills them; an empty or mismatched value refuses the draft):
`represented_business` (`envision-connect`), `relationship_business` (`envision-connect` only when this business's own record proves a dealing, otherwise `none`; any other value refuses),
`evidence_system` + `evidence_record_id` (the system and record id of that dealing), `context_summary` (what the draft was written from, at least 30 characters),
`offer_evidence` + `offer_checked_utc` (see the offer rule below).

The gate refuses a draft when:
- a past-dealing phrase ("your quote", "your last order", "again", "returning", "re-order", "previous", "as before", "formerly", "we have changed", "welcome back", "been a while", "you bought", "we supplied", "last year", "as discussed", "when we spoke", "your enquiry" and similar: a deliberately broad net, a false positive costs a rewrite) appears without same-business evidence in a system listed in `<home>/own_systems_envision-connect.txt` (empty by default: the founder or Master Controller names which record systems ARE Envision Connect's own);
- a claimed past dealing's `evidence_system` + `evidence_record_id` is not found in the local **evidence index** `<home>/evidence_index_envision-connect.csv` (columns `system,record_id`; built read-only from exports of Envision Connect's own systems with `build-evidence-index --csv <export> --column <id column> --system "<system name>"`). Own systems (Master Controller, 2 Dec): DM CRM orders and deals in the Envision workspace (`app.sales_order`, `app.deal`, orders from July 2026), `app.website_enquiry` (ENQ ids) and envision-connect.com WooCommerce orders. A tracker `open_quote` row counts only when it carries or links to one of those ids; a `past_buyer_12m` row with no Envision order id does not pass. The batch column is never trusted; a missing or malformed index refuses (fail closed) any draft that claims a past dealing, while plain introductions need no index;
- the lawful basis is "existing customer" without that evidence;
- the subject, body, signature, footer, campaign name, UTM values or any row field contains a name or domain on the local **never-list** (`<home>/never_list.txt`, other businesses' names and domains, built on this PC with `build-never-list --names <file> [--csv <file> --column <col>]`, never committed; a missing or empty list refuses everything);
- any capitalised organisation-like name appears that is not the sending business, the recipient's own company, or a product/manufacturer brand in `allowlists/brands.txt` (plus `<home>/extra_brands.txt`);
- a link or text host is not envision-connect.com (the one exception is the website-number wa.me link in its fixed signature; the automation-only number +44 7888 659535 is refused everywhere), or a stray address of another domain appears;
- From is not the chosen mailbox's address and display name, Reply-To is not that mailbox's own address, the signature is not that identity's fixed one, the draft's purpose does not match the mailbox (see above), there is more than one recipient, or there is an attachment;
- **offer rule (R29): the draft states an offer** (a price, "in stock", a discount, a percentage, free delivery, a delivery time in days) **without `offer_evidence` and an `offer_checked_utc` no older than 7 days.** An offer in a draft must be true and currently available (real price, stock, delivery terms); the evidence is recorded in the ledger. `adapt-warm` fills the evidence only when the source file's `refreshed` column starts with an ISO date, so an undated source claims no offer.

The checker is a net, not a proof: a second reviewer (Codex) reads every template and a sample of every batch for hints the checker cannot see.
Nothing is written on a failed or skipped check. The first run on the warm emails refuses them until the own-record systems are named: that is the rule working.

## 1. What a draft goes through (in this order)

1. Primary email rule gate (section 0)
2. suppression list (address, domain, unsubscribe token; fail closed if the list cannot be read)
3. company-only filter (R29): free-mail addresses (gmail, hotmail, outlook, yahoo, icloud and similar) and rows with no company name are refused; introductions go to business contacts
4. daily cap, counted from the ledger across runs: per mailbox (`MAILBOXES[...]["daily_cap"]`: trade 5, main 20) and the hard ceiling `MAX_DRAFTS_PER_DAY` = 20 across both; the founder raises them by editing `config.py`
5. duplicate check: one draft per recipient per campaign

A refused draft is logged in the local `refusals` table with the stage and reason (the address only as a hash) and is not written. A draft that
is written gets one ledger line: campaign, recipient hash, batch, UTM, mailbox, offer evidence, status. A suppression that lands between the checks and the write is honoured:
the decision is re-checked inside the write transaction and once more just before the draft is stored. `write-drafts` refuses to run unless the store's unsubscribe list was synced in the last 24 hours.

## 2. Writing drafts

```
python scripts/envision_mail/run.py init
python scripts/envision_mail/run.py adapt-warm --drafts <followup_drafts.csv> --pipeline <warm_pipeline.csv> --out <batch.csv> [--consolidated <send-ready.csv>] [--own-systems open_quote]
python scripts/envision_mail/run.py dry-run <batch.csv> --campaign warm-followup-20261202 --mailbox trade --out <folder>
python -B C:/q/envision-hourly-stock/via_uk.py scripts/envision_mail/run.py sync-unsubscribes
python scripts/envision_mail/run.py write-drafts <batch.csv> --campaign warm-followup-20261202 --mailbox trade [--sink imap | --sink folder --out <folder>]
```
- `dry-run` renders every row that passes all five gates to `<folder>/NN_draft_<ref>.eml` plus `manifest.csv` (why each other row was refused). It writes nothing to any mailbox or ledger.
- `write-drafts --sink folder` (the default) writes the same `.eml` files into a folder; Outlook opens one as an editable draft because it carries `X-Unsent: 1`. This always works and needs no credential.
- `write-drafts --sink imap` appends each draft to the Drafts folder of the chosen mailbox. **The only IMAP commands ever issued are login, APPEND (with the \Draft flag) and logout** (imaplib's automatic CAPABILITY command after connecting is switched off; a test runs the real client against a loopback IMAP server and asserts exactly LOGIN, APPEND, LOGOUT). It never selects, lists, searches, fetches, stores, copies, moves, expunges or deletes anything, so no other mail is read or changed (R24). A test fails if any other command is used.
- The mailbox password is read from Windows Credential Manager, where the **founder** stores it himself: `python scripts/envision_mail/run.py store-credential --mailbox trade` (trade@ only; sales@ is stored only if he wants one-to-one drafts written into its Drafts) (hidden prompt, in his own terminal). The code never prints it, never writes it to a file, and I never type or see it. The stored user must equal the mailbox address, so a credential for another mailbox is refused.
- If the server says NO, the ledger line is `failed`. If the connection drops during an append, the outcome is unknown: the line stays `drafting` (it counts for the cap and for duplicates, so it is never re-drafted automatically) and the run stops; look in the Drafts folder by hand.
- Microsoft 365 / Exchange Online mailboxes have IMAP password sign-in switched off; use the folder sink, or a Graph app registration (a founder decision, not built here). See `SETUP_SHEET.md`.

## 3. After the founder sends

Record what happened so replies and bounces can be matched and nobody is drafted twice:
```
python scripts/envision_mail/run.py mark --campaign warm-followup-20261202 --status sent --emails <sent.txt>     # one address per line
python scripts/envision_mail/run.py mark --campaign warm-followup-20261202 --status replied --emails <replied.txt>
python scripts/envision_mail/run.py mark --campaign warm-followup-20261202 --status cancelled --emails <deleted-drafts.txt>
```
A `cancelled` draft frees the recipient for a fresh draft in the same campaign. `status` shows the counts and drafts in the last 24 hours.

## 4. Unsubscribe (works without any session reading a mailbox)

Each draft carries `List-Unsubscribe: <https://envision-connect.com/envision-unsubscribe/?t=TOKEN>, <mailto:trade@envision-connect.com?subject=STOP%20xxxxxxxx> (the sending mailbox)`, `List-Unsubscribe-Post: List-Unsubscribe=One-Click`, and a visible footer line "reply STOP, or open: <link>". The visible link is the guaranteed path: a mail server may rewrite headers when the founder presses Send, the footer text stays.
- TOKEN = first 32 hex of HMAC-SHA256(local key, address). The store sees only the token, never the address.
- GET shows a confirm page and records nothing (mail scanners open links). POST (the one-click request, or the button) records the token.
- `sync-unsubscribes` mirrors the store's opaque list (`/wp-json/envision/v1/unsub-list`) into the local suppression list. Run it through `python -B C:/q/envision-hourly-stock/via_uk.py ...` because the store blocks this PC's IP. `write-drafts` refuses if the last sync is older than 24 hours.
- Residual risk, accepted: the store cannot verify a token, so anyone can add junk tokens. They match nobody, are limited per IP (120 an hour) and capped (50,000); at the cap a real unsubscribe gets a 503 asking the person to reply STOP.
- The store plugin `mu-plugins/envision-unsubscribe.php` is deployed only under the R5 deploy lock (backup, Codex ACCEPT, green CI, live verify).

## 5. Bounces and replies: the founder exports, no session reads the mailbox (R24)

This code never connects to a mailbox to read, and never opens, answers, moves, labels or deletes anything in it. The founder (or staff) saves the
bounce messages and any replies to our drafts as `.eml` files into a folder (Outlook / webmail: open the message, "..." > Download or Save as), and then:
```
python scripts/envision_mail/run.py ingest-mail C:\q\envision-mail-in\2026-12-03
```
Selecting more mail than needed is safe because of the hard filter. The mailbox also holds colleagues' mail (Sonia, accounts, k.raja) and
customer mail to them; only three kinds of message are ever acted on, and every other message is listed by file name in `not_ours` and never read past its headers (a test fails if it is):
1. a bounce or complaint report (multipart/report, or from MAILER-DAEMON / postmaster) that quotes one of our drafts (Message-ID or `X-Envision-Send-Ref`) or names an address we drafted to. A bounce of a colleague's mail to someone we never drafted for is `bounce_unmatched`;
2. a message whose subject is exactly `STOP <8 hex>`, the 8 hex being the token of one of our drafts (the mailto of the List-Unsubscribe header): that token is suppressed;
3. a reply from a person we drafted for: `In-Reply-To` is one of our Message-IDs, **or** (the Message-ID may change when the founder sends) the sender is that person, the mail is addressed only to our own mailboxes (never to a colleague) and its subject is the draft's subject. A reply in our thread from anyone else is listed in `reply_review` and its body is not read. A reply from the right person is read only for opt-out wording (first 8 unquoted lines); anything else goes to `reply_review` for staff, never guessed at.

Hard bounces (5.x except 5.7.x and 5.2.2) and spam complaints are suppressed. Soft bounces (4.x.x) are counted and ignored; policy blocks and full mailboxes are listed in `review`.
Read the printed lists; staff handle each in the mailbox as they normally would, and add a manual opt-out with `import-list --reason manual`.

## 6. Lawful basis per recipient (PECR)

Every batch row carries `basis` and `basis_evidence` (an order, quote or company record). Accepted:
- `existing_customer_soft_optin`: the person bought from us or asked for a quote (negotiation of a sale), we are writing about similar products, and every message offers a free opt-out (the footer and header do).
- `corporate_subscriber`: a business email address of a company (limited company, LLP, public body).
Refused: `unknown`, empty, anything else, and a basis with no evidence. Sole traders and partnerships are individual subscribers under PECR: use the soft opt-in only, never `corporate_subscriber`.

## 7. UTM tags

Every link to envision-connect.com gets `utm_source=email&utm_medium=email&utm_campaign=<campaign>&utm_content=<send_ref>`
(the enquiry JS and `envision-enquiry-record.php` keep all five). `send_ref` is an opaque id that maps to the local ledger
row, so an enquiry can be tied to the draft without any address in a URL. The unsubscribe link is not tagged.

## 8. One-time setup of the lists

```
python scripts/envision_mail/run.py import-list <defunct-accounts.csv> --reason defunct
python scripts/envision_mail/run.py import-list <no-offers.csv> --reason do_not_contact
```
A CSV needs an `email` column (`--column` to change it); a whole domain is written `@example.com`. Import only adds.

## Interim email opt-out (controller ruling 2 Dec 2026)

REMOVED 2 Dec 2026 (~17:25 UTC): the store's one-click unsubscribe endpoint is live and `config.OPT_OUT_MAILTO_UNTIL` is empty, so every campaign uses the web link AND the visible "reply STOP" line (both write to the same suppression list) and the store-sync gate. The five day-1 drafts saved before the removal keep the older wording. The mechanism below stays for a future interim need. Until the store's endpoint is deployed and verified, a listed campaign runs in `mailto` opt-out mode (`config.OPT_OUT_MAILTO_UNTIL`):
each draft carries the line "If you would rather not hear from us, reply STOP or email trade@envision-connect.com and we will not contact you again." and a mailto-only `List-Unsubscribe` header
(a draft saved by hand in webmail carries the visible line only). The store-sync gate is not required in this mode; the ledger line says `opt_out_mode=mailto (controller ruling 2 Dec, mailto opt-out)`.
Every LATER batch of the campaign is refused unless STOP/bounce/reply .eml files were read with `ingest-mail` in the last 24 hours. Every other gate is unchanged. After the endpoint is live, remove the entry and the web link returns.

## Introduction emails from sales@ (founder ruling R48, 3 Dec 2026)

The one exception to "drafts only": a session may SEND approved introductions from `sales@envision-connect.com`, never more than 20 in 24 hours, Monday to Friday 09:00 to 17:00 UK time. Every gate is in code and fails closed.

- Load the public company register once: `intro-register-load BasicCompanyData.csv`; then `intro-init`. Leads CSV columns: `email,company,company_number,source_kind,source_url,source_seen,trade` (trade: office-supplies, it-support, cctv-dashcam, print-photo; source_kind: own_website only; source_seen = date the address was seen on that page of the company's own site, at most 7 days old at send time; CRM-only leads are refused).
- `intro-check leads.csv` gates without sending (counts by trade, masked refusal reasons). Lot links come only from `<home>/intro_lots.json` (steady, page-gated, checked within 7 days).
- Nothing sends until BOTH `intro-approve --trade T --sha SHA --by founder` (per template; any edit of the template text voids it) and `intro-start --by <who relayed> --ref <ref>` exist. `intro-stop` withdraws "start" at once.
- `intro-send leads.csv` is a dry run; `--live` sends over authenticated SMTP using the mailbox password the FOUNDER stores himself under `Exsel:EnvisionMail:SalesSend` (`store-credential --mailbox main --purpose send` (hidden prompt); no session types or sees it; M365 needs basic SMTP AUTH switched on, which is the founder's call). It only submits outgoing mail: no webmail, no other mail is opened.
- One email per company ever, every send logged (time, company number, address, template sha, lot link) in `<home>/intro.sqlite`; the log row is written before the message leaves. Two hard bounces or any complaint among the last 24 hours' introductions halt the day (run `ingest-mail` on bounce/STOP mail first).
