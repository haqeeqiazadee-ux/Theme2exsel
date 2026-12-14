"""Entry point: python scripts/envision_mail/run.py <command> ... (see cli.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from envision_mail.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
