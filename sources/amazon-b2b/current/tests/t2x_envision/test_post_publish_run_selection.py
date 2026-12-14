"""Offline execution of post_publish's IDS block, with no store commands."""
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

import pytest

OPS = Path(__file__).resolve().parents[2] / 'scripts/t2x_envision/m360_t0t2'


def run_ids(tmp_path):
    source = (OPS / 'post_publish.sh').read_text(encoding='utf-8')
    start = source.index('IDS=$(python')
    end = source.index('(cd C:/q/m360_t0t2', start)
    # Run the actual shell assignment AND its status guard from a copied ops folder.
    ops = tmp_path / 'copied ops'
    ops.mkdir()
    shutil.copyfile(OPS / 'batch_runs.py', ops / 'batch_runs.py')
    block = source[start:end].replace('IDS=$(python ', f'IDS=$({shlex.quote(Path(sys.executable).as_posix())} ', 1)
    script = ops / 'post_publish.sh'
    script.write_text('set -uo pipefail\nB="$1"\n' + block + '\nprintf "REACHED:%s\\n" "$IDS"\n', encoding='utf-8')
    bash = shutil.which('bash')
    assert bash, 'bash required to exercise the actual shell status guard'
    return subprocess.run([bash, script.as_posix(), tmp_path.as_posix()], capture_output=True, text=True,
                          env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})


def run(tmp_path, name, rows=None, mode=False):
    folder = tmp_path / 'publish' / f'envision_{name}'
    folder.mkdir(parents=True)
    if mode is not None:
        (folder / 'mode.json').write_text(json.dumps({'dry_run': mode}), encoding='utf-8')
    if rows is not None:
        (folder / 'receipts.jsonl').write_text('\n'.join(json.dumps(r) for r in rows), encoding='utf-8')


@pytest.mark.parametrize('rows', [None, [], [{'post_id': ''}]])
def test_newest_live_run_cannot_fall_back(tmp_path, rows):
    run(tmp_path, '001', [{'post_id': 99, 'dry_run': False}])
    run(tmp_path, '002', rows)
    result = run_ids(tmp_path)
    assert result.returncode != 0
    assert 'ABORT' in result.stdout + result.stderr
    assert 'REACHED:' not in result.stdout


def test_every_receipt_id_preserved_and_newer_dry_run_ignored(tmp_path):
    run(tmp_path, '001', [{'post_id': 99, 'dry_run': False}])
    run(tmp_path, '002', [{'post_id': 7, 'ok': False, 'action': 'update', 'dry_run': False},
                          {'post_id': 7}, {'post_id': None}, {'post_id': 0}])
    run(tmp_path, '003', [{'post_id': 88, 'dry_run': True}], mode=True)
    result = run_ids(tmp_path)
    assert result.returncode == 0, result.stderr
    assert result.stdout == 'REACHED:7,7,None,0\n'


def test_legacy_receipts_without_mode_still_work(tmp_path):
    run(tmp_path, '001', [{'post_id': 42, 'dry_run': False}], mode=None)
    result = run_ids(tmp_path)
    assert result.returncode == 0, result.stderr
    assert result.stdout == 'REACHED:42\n'


def test_missing_post_id_still_fails_before_downstream(tmp_path):
    run(tmp_path, '001', [{'post_id': 42, 'dry_run': False}, {'ok': False}])
    result = run_ids(tmp_path)
    assert result.returncode != 0
    assert 'ABORT' in result.stdout + result.stderr
    assert 'REACHED:' not in result.stdout


def test_guard_precedes_all_downstream_actions():
    source = (OPS / 'post_publish.sh').read_text(encoding='utf-8')
    guard = source.index('ABORT post-publish receipt ids')
    assert all(guard < source.index(action) for action in
               ('clear_legacy_prices.py', '$T/audit.py', 'gate_batch.sh'))
