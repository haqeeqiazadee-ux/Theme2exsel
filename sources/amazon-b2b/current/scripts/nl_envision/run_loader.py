"""Upload the loader and the Dutch drafts to ~/nlload and run it against staging or live.  run_loader.py <stg|live> <plan|apply|rollback>"""
import pathlib, shlex, sys
from ssh_lib2 import HOME, SITES, client, run
target, mode = (sys.argv[1:3] + ['', ''])[:2]
if target not in ('stg', 'live') or mode not in ('plan', 'apply', 'rollback', 'polish', 'polish-rollback'):
    sys.exit('usage: run_loader.py <stg|live> <plan|apply|rollback|polish|polish-rollback> [slugs]')
root = f"{HOME}/{SITES['envision']}" + ('/stg-nl' if target == 'stg' else '')
d = f'{HOME}/nlload'
import hashlib, json
sums = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(pathlib.Path('envision-content/nl').glob('*.json')) if not f.name.startswith('_')}
pathlib.Path('receipts').mkdir(exist_ok=True)
pathlib.Path(f'receipts/content-sha256-{target}-{mode}.json').write_text(json.dumps(sums, indent=1))   # exactly what is uploaded
c = client(); s = c.open_sftp()
run(c, f'umask 077 && mkdir -p {d}/nl')
for f in pathlib.Path('envision-content/nl').glob('*.json'):
    if not f.name.startswith('_'):
        s.put(str(f), f'{d}/nl/{f.name}')
s.put('load_nl_pages.php', f'{d}/load_nl_pages.php'); s.close()
run(c, f'php -l {d}/load_nl_pages.php')
rcpt = f'{d}/receipt-{target}.json'
extra = sys.argv[3] if len(sys.argv) > 3 else ''
assert all(ch.isalnum() or ch in '-,()_@' for ch in extra), 'bad slug list'
code, out, _ = run(c, f'cd {root} && wp --skip-themes eval-file {d}/load_nl_pages.php {mode} {d} {rcpt} {shlex.quote(extra)} > {d}/last-{target}.log 2>&1; rc=$?; tail -25 {d}/last-{target}.log; exit $rc', 1800, check=False)   # loader status is kept, not the pipe's
print(out[:2500])
if code != 0:
    sys.exit(f'loader failed with exit {code}')
if mode != 'plan':
    data = run(c, f'cat {rcpt}', check=False)[1]
    pathlib.Path(f'receipts/envision-nlpages-{target}-{mode}.json').write_text(data, encoding='utf-8')
c.close()
