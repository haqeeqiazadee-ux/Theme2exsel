"""Deploy the search edition with private backups; do not open package or payment gates."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import yousell_e5_build as B
import yousell_onepage_build as D

ROOT = Path(__file__).resolve().parents[2]
QA = ROOT / 'qa/yousell-search-20261028'
FILES = {
    'integrations/yousell/mu-plugins/yousell-search.php': 'wp-content/mu-plugins/yousell-search.php',
    'integrations/yousell/mu-plugins/yousell-e5.css': 'wp-content/mu-plugins/yousell-e5.css',
    'integrations/yousell/theme2exsel-services/onepage.js': 'wp-content/themes/theme2exsel-services/onepage.js',
    'integrations/yousell/theme2exsel-services/functions.php': 'wp-content/themes/theme2exsel-services/functions.php',
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    D.RETIRE = {}
    data = D.payload()
    if not args.apply:
        print(json.dumps({'files': list(FILES), 'offers': len(data['offers']), 'home_bytes': len(data['home'].encode())}))
        return
    QA.mkdir(parents=True, exist_ok=True)
    work = 'ys_search_' + dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    c = B.connect()
    try:
        s = c.open_sftp()
        s.mkdir(work); s.chmod(work, 0o700)
        def run(command):
            _, output, _ = c.exec_command(command, timeout=120)
            text = output.read().decode('utf8', errors='replace')
            if output.channel.recv_exit_status():
                raise RuntimeError('Remote deployment command failed; inspect scoped private backup')
            return text
        run(f'tar -czf ~/{work}/presentation-before.tgz -C {B.DOCROOT}/wp-content themes/theme2exsel-services mu-plugins')
        for name, value in [('apply.php', D.PHP), ('payload.json', json.dumps(data, ensure_ascii=False))]:
            with s.open(f'{work}/{name}', 'w') as f:
                f.write(value)
        run(f'php -l ~/{work}/apply.php')
        for local in FILES:
            name = Path(local).name
            s.put(str(ROOT / local), f'{work}/{name}')
            if name.endswith('.php'):
                run(f'php -l ~/{work}/{name}')
        # Install the shortcode handler before WordPress expands the new homepage.
        for local, target in FILES.items():
            run(f'cp ~/{work}/{Path(local).name} {B.DOCROOT}/{target}')
        result = run(f'cd {B.DOCROOT} && wp eval-file ~/{work}/apply.php ~/{work}/payload.json ~/{work}/content-before.json')
        run(f'cd {B.DOCROOT} && wp cache flush && wp litespeed-purge all')
        hashes = {}
        for local, target in FILES.items():
            expected = hashlib.sha256((ROOT / local).read_bytes()).hexdigest()
            with s.open(f'{B.DOCROOT}/{target}', 'rb') as f:
                assert hashlib.sha256(f.read()).hexdigest() == expected
            hashes[local] = expected
        (QA / 'deployment.json').write_text(json.dumps({'backup': work, 'sha256': hashes, 'result': result}, indent=2), encoding='utf8')
        print(json.dumps({'backup': work, 'files_verified': len(hashes), 'gates': 'preserved'}))
    finally:
        c.close()


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        raise SystemExit(f'Search deployment stopped: {type(exc).__name__}; raw errors withheld')
