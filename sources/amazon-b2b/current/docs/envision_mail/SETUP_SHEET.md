# Setup sheet: the campaign mailbox trade@envision-connect.com (founder does the GoDaddy steps; no session creates anything there)

Founder decision (2 Dec 16:00 UTC, R29 amended): a new mailbox **`trade@envision-connect.com`** on the main domain. No subdomain, no DNS change.

Two identities, two purposes (the draft writer and the primary-email-rule gate enforce this):

| Mailbox | Purpose | Drafts go to | From / Reply-To |
|---|---|---|---|
| `trade@envision-connect.com` | introductions to business contacts (campaign mail) | trade@'s own Drafts | trade@ / trade@ (replies return to trade@, apart from staff mail) |
| `sales@envision-connect.com` | one-to-one mail to proven Envision Connect customers, and all store mail (R24) | sales@'s own Drafts (only if you choose) | sales@ / sales@ |

The gate refuses a draft written from `trade@` that claims a proven past dealing (that is a one-to-one customer mail: use `--mailbox main`), and a draft from `sales@` that is an introduction with no proven dealing.

## 1. What a second mailbox needs (nothing in DNS)

- **DNS: nothing new.** SPF is a record for the domain, DKIM signs per domain, and DMARC is a record for the domain; all three already pass for `envision-connect.com` through GoDaddy (proven from a real header on 2 Dec 2026). A new mailbox on the same domain inherits them. Do not add or change any record.
- **One check after the mailbox exists:** from `trade@envision-connect.com` send one message to a Gmail address you own, open it, "Show original": `SPF: PASS`, `DKIM: PASS` with `d=envision-connect.com`, `DMARC: PASS`. (If DKIM is only enabled per mailbox in your product, switch it on for `trade@` in the same screen where it is on for `sales@`.)
- **The mailbox itself:** GoDaddy > Email & Office > envision-connect.com > add a user/mailbox `trade`, display name **Envision Connect Trade Desk**. Choose its password yourself and keep it to yourself.
- **Shared reputation.** `trade@` sends under the same domain as staff mail, so a bad campaign hurts everyone. That is why volume stays low (section 3) and the stop rules below are firm.

## 2. Which product is it, and how do drafts get in

Question 1 below decides this. Product types: Professional Email (Titan; IMAP host `imap.secureserver.net` if bought at GoDaddy, `imap.titan.email` if direct), older Workspace Email, or Microsoft 365 (IMAP password sign-in is switched off there).

**Option A: straight into trade@'s Drafts (IMAP).** Titan / Professional Email with IMAP on. Store the password yourself, once, in your own PowerShell window in the repo folder:
```powershell
python scripts/envision_mail/run.py store-credential --mailbox trade
```
Hidden prompt; saved in Windows Credential Manager as `Exsel:EnvisionMail:TradeDrafts` for `trade@envision-connect.com`; never printed, never in a file, no session sees it. Then `write-drafts --mailbox trade --sink imap`. Only login, add-to-Drafts and logout are ever sent to the mailbox: nothing is read, moved, answered or deleted. Sessions never need `sales@`'s password for campaigns, and the writer refuses a credential that belongs to another address.
If the server refuses the sign-in, IMAP is off or the product blocks it (Microsoft 365): use Option B.

**Option B: `.eml` files (always works, no password).** `write-drafts --mailbox trade --sink folder --out C:\q\envision-drafts\<date>` writes one file per draft. Double-click a file: Outlook opens it as an editable draft with To, Subject, From (trade@), body and unsubscribe line in place; you read it and press Send. If the From box shows another account, pick `trade@`.

First proof once Option A is set: one TEST draft addressed to `sales@envision-connect.com` itself. Until then the dry-run render is the test.

## 3. Volume: 5 a day, then 10, never above 20 without you

`trade@` shares the main domain's reputation, so it starts low. The writer's per-mailbox cap for `trade` starts at **5 drafts a day** and you press Send on every one.

| Period | Drafts per day | Who |
|---|---|---|
| Week 1 (days 1-7) | 5 | the warmest business contacts, people most likely to reply |
| From week 2 | 10 | business contacts with a quote, order or enquiry on record, then new introductions to company addresses only |
| After that | stays at 10 until you say otherwise; the hard ceiling in the code is 20 a day across both mailboxes | raising it is your decision, made by editing one number in `scripts/envision_mail/config.py` |

Send the day's drafts spread over the working day, not in one burst. Reply to real replies the same day.

**Stop rules (stop writing drafts, look, and tell the Master Controller):**
- any spam complaint, even one;
- more than 2 hard bounces in one day, or a hard-bounce rate above 2% of the last 50 sent;
- a GoDaddy warning or a sudden rise in mail from `sales@` going to spam (ask staff);
- DMARC or header check failing (section 1).
Bounces come back to you through the export in section 4; the writer suppresses every hard-bounced address automatically.

## 4. Unsubscribes, bounces and replies (nobody reads your mailbox)

- **Unsubscribe:** every draft has a visible footer link and a `List-Unsubscribe` header whose mailto points at `trade@`. A person who clicks the link is recorded on the store as an opaque token (no address); the writer syncs that list before each run (`sync-unsubscribes`, runs on this PC, refuses if older than 24 h). Nobody has to open a mailbox for this.
- **Bounces and replies:** replies and bounces arrive in `trade@`, which only you (or staff you choose) open. Once a week and before each send day, in webmail select the bounce messages (Mail Delivery Subsystem / MAILER-DAEMON) and any replies to campaign mail, save them as `.eml` files into a folder (open the message, "..." > Download / Save as) and run `python scripts/envision_mail/run.py ingest-mail <folder>`. Extra mail in the folder is safe: only bounces of our drafts, `STOP xxxxxxxx` subjects and replies from the people we drafted for are used; everything else is listed by file name and never read.
- **After sending:** list the addresses you sent in a text file (one per line): `python scripts/envision_mail/run.py mark --campaign <name> --status sent --emails <file>`; the same with `--status replied` or `--status cancelled` for drafts you deleted.

## 5. The questions only you can answer

1. Which product is `sales@envision-connect.com` on (Professional Email / Titan, Workspace Email, or Microsoft 365), and which webmail address do you open it at? (The new `trade@` mailbox is created in the same product.)
2. IMAP on for `trade@`, and are you happy to type its password yourself into `store-credential` (Option A), or do you prefer `.eml` files (Option B)?
3. Start at 5 drafts a day in week 1 and 10 from week 2, with the stop rules above?
