"""Command line for the Envision Connect email DRAFT WRITER. Run: python scripts/envision_mail/run.py <command> ...

Nothing here ever sends an email (founder ruling R29). dry-run renders to local files. write-drafts puts complete drafts into a local
folder or, with --sink imap, into the Drafts folder of the mailbox (IMAP APPEND only). The founder reads each draft and presses Send.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from . import config, credential, db, drafts, intake, intro_gate, intro_register, intro_sender, intro_templates, primary_rule, state, store, warm


def _print(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=1, default=str))


def _read_leads(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as handle:
        return [{k: (v or "").strip() for k, v in r.items() if k} for r in csv.DictReader(handle)]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="envision_mail")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init", help="create the local suppression database, draft ledger and token secret (idempotent)")
    sub.add_parser("status", help="suppression counts, drafts today and last unsubscribe sync age")
    p = sub.add_parser("store-credential", help="FOUNDER runs this once in his own terminal: stores the mailbox password in Windows Credential Manager (hidden prompt)")
    p.add_argument("--mailbox", required=True, choices=sorted(config.MAILBOXES))
    p.add_argument("--purpose", default="drafts", choices=["drafts", "send"], help="drafts = the Drafts-folder (IMAP) credential; send = the SMTP credential for approved introductions (main mailbox only)")
    p = sub.add_parser("import-list", help="add a CSV column of addresses or @domains to the suppression list")
    p.add_argument("csv"); p.add_argument("--reason", required=True, choices=store.REASONS); p.add_argument("--column", default="email"); p.add_argument("--source")
    p = sub.add_parser("ingest-mail", help="read exported .eml files (bounces, STOP mails, replies to our drafts) into the suppression list; hard-filtered")
    p.add_argument("folder")
    p = sub.add_parser("init-sync-key", help="make the store list key (kept in Windows Credential Manager) and print ONLY its SHA-256 for the site; --rotate replaces it")
    p.add_argument("--rotate", action="store_true")
    sub.add_parser("sync-unsubscribes", help="mirror the store's opaque unsubscribe tokens (run through via_uk.py)")
    p = sub.add_parser("adapt-warm", help="build a draft batch from the warm-pipeline drafts")
    p.add_argument("--drafts", required=True); p.add_argument("--pipeline", required=True); p.add_argument("--out", required=True)
    p.add_argument("--consolidated", help="the consolidated send-ready CSV; --drafts is then the per-row drafts file")
    p.add_argument("--own-systems", default="", help="comma list of pipeline 'kind' values that are Envision Connect's OWN record systems")
    p = sub.add_parser("build-never-list", help="write the local never-list (other businesses' names and domains) for the primary email rule")
    p.add_argument("--names", help="text file, one name or domain per line"); p.add_argument("--csv"); p.add_argument("--column", default="source_business")
    p = sub.add_parser("build-evidence-index", help="merge record ids that exist in Envision Connect's OWN systems into the local evidence index the primary-rule gate verifies against")
    p.add_argument("--csv", required=True, help="read-only export from the system's owner"); p.add_argument("--column", required=True); p.add_argument("--system", required=True, help="the system name as written in the batch (it must also be in own_systems_envision-connect.txt)")
    p = sub.add_parser("mark", help="the founder records what he did with drafts: sent, replied or cancelled")
    p.add_argument("--campaign", required=True); p.add_argument("--status", required=True, choices=["sent", "replied", "cancelled"])
    p.add_argument("--emails", required=True, help="text file, one address per line"); p.add_argument("--note", default="")
    for name in ("dry-run", "write-drafts"):
        p = sub.add_parser(name)
        p.add_argument("batch"); p.add_argument("--campaign", required=True); p.add_argument("--mailbox", default="trade", choices=sorted(config.MAILBOXES))
        p.add_argument("--out", help="folder for the .eml files (default: <home>/drafts/<campaign>)")
        if name == "write-drafts":
            p.add_argument("--sink", default="folder", choices=["folder", "imap"], help="folder = local .eml files (default); imap = APPEND to the mailbox's Drafts")
    sub.add_parser("intro-init", help="create the local introduction ledger (R48); idempotent")
    p = sub.add_parser("intro-register-load", help="load the public company register's BasicCompanyData CSV into the local copy")
    p.add_argument("csv")
    p = sub.add_parser("intro-check", help="gate a leads CSV (email,company,company_number,source_kind=own_website,source_url,source_seen,trade): counts by trade, refusal reasons, no send")
    p.add_argument("leads"); p.add_argument("--show-refusals", type=int, default=0)
    p = sub.add_parser("intro-approve", help="record the founder's approval of one template's exact text")
    p.add_argument("--trade", required=True, choices=sorted(intro_templates.TEMPLATES)); p.add_argument("--sha", required=True); p.add_argument("--by", required=True)
    p = sub.add_parser("intro-start", help="record the controller's relay of the founder's 'start' (sending is refused until it exists)")
    p.add_argument("--by", required=True); p.add_argument("--ref", required=True)
    p = sub.add_parser("intro-privacy-confirmed", help="record that the privacy notice's 'Business prospects' paragraph is live (start is refused without it)")
    p.add_argument("--by", required=True); p.add_argument("--ref", required=True)
    sub.add_parser("intro-stop", help="withdraw 'start': sending is refused again")
    p = sub.add_parser("intro-send", help="send approved introductions from sales@ (dry-run unless --live); a live run opens SMTP, then syncs the website unsubscribe list (run through via_uk.py), before any send; caps, hours, halts and the primary email rule apply")
    p.add_argument("leads", nargs="?", help="CSV path for sqlite; postgres reads the lead_pool table")
    p.add_argument("--live", action="store_true"); p.add_argument("--smtp-profile", default="titan", choices=sorted(intro_sender.SMTP_PROFILES))
    p = sub.add_parser("load-leads", help="import an introduction leads CSV into the configured lead pool")
    p.add_argument("csv")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "init":
            _print({"db": str(store.init_db()), "home": str(config.mail_home())})
        elif args.cmd == "status":
            _print({**store.counts(), "unsub_sync_age_hours": store.unsub_sync_age_hours(), "drafts_last_24h": store.drafts_last_day(), "hard_ceiling": config.MAX_DRAFTS_PER_DAY,
                    "mailboxes": {k: {"address": v["address"], "purpose": v["purpose"], "daily_cap": config.daily_cap(k), "drafts_last_24h": store.drafts_last_day(k)} for k, v in config.MAILBOXES.items()}})
        elif args.cmd == "store-credential":
            if args.purpose == "send" and args.mailbox != intro_sender.MAILBOX:
                raise ValueError(f"the send credential is only for the {intro_sender.MAILBOX} mailbox")
            target = intro_sender.SEND_CREDENTIAL_TARGET if args.purpose == "send" else config.MAILBOXES[args.mailbox]["credential_target"]
            credential.prompt_and_store(target, config.MAILBOXES[args.mailbox]["address"])
            print("stored")
        elif args.cmd == "import-list":
            _print(intake.import_list(Path(args.csv), args.reason, args.column, args.source))
        elif args.cmd == "ingest-mail":
            result = intake.ingest_mail_dir(Path(args.folder))
            store.mark_optout_check()
            _print(result)
        elif args.cmd == "init-sync-key":
            _print(intake.init_sync_key(args.rotate))
        elif args.cmd == "sync-unsubscribes":
            _print(intake.sync_unsubscribes())
        elif args.cmd == "adapt-warm":
            own = frozenset(x.strip().lower() for x in args.own_systems.split(",") if x.strip())
            if args.consolidated:
                rows, skipped = warm.from_consolidated(Path(args.consolidated), Path(args.drafts), Path(args.pipeline), own)
            else:
                rows, skipped = warm.from_drafts(Path(args.drafts), Path(args.pipeline), own)
            warm.write_batch(rows, Path(args.out))
            _print({"rows": len(rows), "skipped": skipped, "out": args.out})
        elif args.cmd == "build-never-list":
            names: list[str] = []
            if args.names:
                names += Path(args.names).read_text(encoding="utf-8-sig").splitlines()
            if args.csv:
                with open(args.csv, encoding="utf-8-sig", newline="") as handle:
                    reader = csv.DictReader(handle)
                    if args.column not in (reader.fieldnames or []):
                        raise ValueError(f"column {args.column!r} not in {Path(args.csv).name}")
                    names += [r[args.column] for r in reader if (r[args.column] or "").strip()]
            _print(primary_rule.build_never_list(names))
        elif args.cmd == "build-evidence-index":
            with open(args.csv, encoding="utf-8-sig", newline="") as handle:
                reader = csv.DictReader(handle)
                if args.column not in (reader.fieldnames or []):
                    raise ValueError(f"column {args.column!r} not in {Path(args.csv).name}")
                ids = [r[args.column] for r in reader if (r[args.column] or "").strip()]
            _print(primary_rule.build_evidence_index("envision-connect", args.system, ids))
        elif args.cmd == "intro-init":
            store.init_db()
            intro_gate.init_intro_db()
            _print({"intro_db": str(intro_gate.intro_db_path())})
        elif args.cmd == "intro-register-load":
            _print(intro_register.load_basic_company_data(Path(args.csv)))
        elif args.cmd == "intro-check":
            decisions = intro_sender.decide(_read_leads(Path(args.leads)), intro_sender.load_lots())
            by_trade: dict = {}
            for d in decisions:
                if d["status"] == "ok":
                    by_trade[d["lead"]["trade"]] = by_trade.get(d["lead"]["trade"], 0) + 1
            reasons: dict = {}
            for d in decisions:
                if d["status"] != "ok":
                    reasons[d["stage"]] = reasons.get(d["stage"], 0) + 1
            _print({"eligible": sum(by_trade.values()), "by_trade": by_trade, "refused_by_stage": reasons,
                    "refused_examples": [{"n": d["n"], "to": intro_sender._mask(d["lead"].get("email", "")), "stage": d["stage"], "reason": d["reason"][:160]} for d in decisions if d["status"] != "ok"][:args.show_refusals]})
        elif args.cmd == "intro-approve":
            intro_templates.approve(args.trade, args.sha, args.by)
            _print({"approved": args.trade})
        elif args.cmd == "intro-start":
            intro_templates.start(args.by, args.ref)
            _print({"started": True})
        elif args.cmd == "intro-privacy-confirmed":
            intro_templates.confirm_privacy(args.by, args.ref)
            _print({"privacy_prospects": True})
        elif args.cmd == "intro-stop":
            intro_templates.stop()
            _print({"started": False})
        elif args.cmd == "intro-send":
            if db.backend() == "postgres" and args.leads:
                raise SystemExit("postgres mode sends the lead pool; load a CSV into it with load-leads")
            leads = state.load_leads(Path(args.leads)) if args.leads else state.load_leads()
            _print(intro_sender.send_batch(leads, intro_sender.SmtpTransport(args.smtp_profile), dry_run=not args.live))
        elif args.cmd == "load-leads":
            _print(state.import_leads(Path(args.csv)))
        elif args.cmd == "mark":
            emails = [x.strip() for x in Path(args.emails).read_text(encoding="utf-8-sig").splitlines() if x.strip()]
            _print(store.mark_by_email(emails, args.campaign, args.status, args.note))
        elif args.cmd == "dry-run":
            batch = drafts.load_batch(Path(args.batch))
            out = Path(args.out) if args.out else config.mail_home() / "dryrun" / args.campaign
            decisions = drafts.dry_run(batch.rows, args.campaign, out, args.mailbox)
            _print({"out": str(out), "rendered": sum(1 for d in decisions if d["file"]), "would_write": sum(1 for d in decisions if d["status"] == "ok"),
                    "refused": [{"n": d["n"], "to": drafts.mask_email(d["email"]), "stage": d["stage"], "reason": d["reason"]} for d in decisions if d["status"] != "ok"], "batch_sha256": batch.sha})
        elif args.cmd == "write-drafts":
            batch = drafts.load_batch(Path(args.batch))
            out = Path(args.out) if args.out else config.mail_home() / "drafts" / args.campaign
            sink = drafts.FolderSink(out) if args.sink == "folder" else drafts.ImapDraftsSink(args.mailbox)
            try:
                results = drafts.write_drafts(batch, args.campaign, sink, args.mailbox)
            finally:
                sink.close()
            _print({"sink": args.sink, "mailbox": args.mailbox, "written": sum(1 for r in results if r["status"] == "drafted"),
                    "not_written": [{"n": r["n"], "to": r["to"], "status": r["status"], "stage": r["stage"], "reason": r["reason"]} for r in results if r["status"] != "drafted"]})
    except (drafts.DraftRefused, store.SuppressionUnavailable, primary_rule.GateUnavailable, credential.CredentialUnavailable, intro_register.RegisterUnavailable, intro_sender.SendRefused, ValueError, OSError) as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
