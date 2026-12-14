"""Private stdin/stdout IPC for the managed H04 cost port; never a public report."""
import contextlib
import io
import json
import sys


def main():
    try:
        packet = json.load(sys.stdin)
        # Source adapters' diagnostic output must never cross the private IPC schema.
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            from . import set_prices
            snapshot = packet.get('snapshot')
            if snapshot is None:
                snapshot = set_prices._h04_sources.acquire_pricing_snapshot(
                    packet['eans'], packet['settings'], now=set_prices.now_stamp()[0],
                    receipts=packet.get('source_receipts'))
            rows = set_prices.read_pricing_source_rows(packet['eans'], packet['settings'], snapshot=snapshot)
            rows = set_prices.refresh_pricing_plan({'rows':rows}, packet['settings'], read_only=True)['rows']
        json.dump(rows, sys.stdout, default=str)
        return 0
    except Exception:
        return 2  # No provider messages or values in errors.


if __name__ == '__main__':
    raise SystemExit(main())
