"""Hourly Set Prices entry with the 48-hour ad test price freeze (founder 2026-11-25: "Freeze prices, do it").

The pricing code is the repo's own, unchanged (scripts/t2x_envision, imported relative to this file). During the test window
the Envision-Hourly-Pricing task calls a freeze entry in place of set_prices_hourly.py:

    via_uk.py <checkout>\\scripts\\t2x_envision\\launch48h\\hourly_freeze.py [--execute]

Repository copy since 2026-11-28 (PROVENANCE.md). The live task still runs the original copy; repointing it is a separate
step (README.md).

- Outside freeze.json's window it is a pass-through: exactly set_prices_hourly.main()'s run over the repo scope.
- Inside the window, in the reprice hours (06:xx and 07:xx Europe/London), it is also the plain run, so the advertised products
  are priced fresh each morning while the day's DHL quotes are available.
- Inside the window, at every other hour, it runs the repo scope minus the frozen store ids. The apply step writes only the
  products in its plan, so a frozen product keeps the price, MOQ and stock the morning run set, until the next morning run.
Each call appends one line to freeze_log.jsonl. FREEZE_CONFIG (env) points at another config, for tests only.
"""
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

# scripts/t2x_envision/launch48h/hourly_freeze.py -> the repo's pricing modules live one folder up
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import moq_sync  # noqa: E402
import set_prices_hourly as hourly  # noqa: E402

HERE = Path(__file__).absolute().parent
LONDON = ZoneInfo("Europe/London")


def frozen_ids(config: dict, now: datetime) -> set[int]:
    """The store ids to leave out of this run: empty outside the window and in the reprice hours."""
    start, end = datetime.fromisoformat(config["start"]), datetime.fromisoformat(config["end"])
    if not (start <= now < end) or now.astimezone(LONDON).hour in set(config["reprice_hours_london"]):
        return set()
    return {int(i) for i in config["store_ids"]}


def scope_for(config: dict, now: datetime) -> tuple[Path, int]:
    """(scope file to run, number of products left out). The repo scope is read on every call, so its edits still apply."""
    freeze = frozen_ids(config, now)
    if not freeze:
        return hourly.SCOPE, 0
    full = json.loads(Path(hourly.SCOPE).read_text(encoding="utf-8"))
    keep = [p for p in full["products"] if int(p["store_id"]) not in freeze]
    out = HERE / "hourly_scope_frozen.json"
    out.write_text(json.dumps({"why": f"{full.get('why', '')} | minus the 48h-test frozen products", "products": keep}, indent=1),
                   encoding="utf-8")
    return out, len(full["products"]) - len(keep)


def main() -> int:
    execute = "--execute" in sys.argv
    now = datetime.now().astimezone()
    try:
        config = json.loads(Path(os.environ.get("FREEZE_CONFIG") or HERE / "freeze.json").read_text(encoding="utf-8"))
        frozen_ids(config, now)   # a config missing its keys fails here, before any pricing
    except (OSError, ValueError, KeyError, TypeError) as exc:
        # Fail closed and visibly: without a readable freeze config the run cannot tell which advertised prices to hold,
        # so it does not price at all this hour. One log line, exit 2; the task shows the failure.
        line = {"utc": now.astimezone(ZoneInfo("UTC")).isoformat(timespec="seconds"), "execute": execute, "code": 2,
                "freeze": None, "priced": None, "scope_n": None, "skipped": None, "error": f"freeze config unreadable: {type(exc).__name__}"}
        with (HERE / "freeze_log.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(line) + "\n")
        print(json.dumps(line))
        return 2
    scope, left_out = scope_for(config, now)
    moq_sync.moq_load_env()
    if left_out and not json.loads(scope.read_text(encoding="utf-8"))["products"]:
        receipt, code = {"step": "set_prices_hourly", "skipped": "every product is frozen"}, 0
    else:
        try:
            receipt, code = hourly.run(execute, scope_path=Path(scope))
        except SystemExit as stop:
            receipt, code = {"step": "set_prices_hourly", "error": str(stop)}, 2
        except Exception as exc:  # noqa: BLE001 - the type only, as set_prices_hourly.main()
            receipt, code = {"step": "set_prices_hourly", "error": type(exc).__name__}, 1
    receipt["freeze"] = {"active": bool(left_out), "left_out": left_out, "scope": Path(scope).name}
    line = {"utc": now.astimezone(ZoneInfo("UTC")).isoformat(timespec="seconds"), "execute": execute, "code": code,
            "freeze": receipt["freeze"], "priced": receipt.get("priced"), "scope_n": receipt.get("scope"),
            "skipped": receipt.get("skipped"), "error": receipt.get("error")}
    with (HERE / "freeze_log.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(line) + "\n")
    print(json.dumps({k: v for k, v in receipt.items() if k != "rows"}, default=str)[:2000])
    return code


if __name__ == "__main__":
    sys.exit(main())
