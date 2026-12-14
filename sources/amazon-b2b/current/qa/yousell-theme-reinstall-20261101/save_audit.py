"""Create an immutable audit snapshot without changing the shared branch/index."""
import datetime
import json
import os
import subprocess
import tempfile
from pathlib import Path

Q=Path(__file__).resolve().parent;ROOT=Q.parents[1]
base=json.loads((Q/'audit-base.json').read_text())['base']
paths=['scripts/oneshot/yousell_e5_build.py','scripts/oneshot/yousell_live_design.py','tests/test_yousell_host_target.py','integrations/yousell/theme2exsel-services','docs/prompts/yousell-new-host-review-20261101.md',Q.relative_to(ROOT).as_posix()]
paths += [p.relative_to(ROOT).as_posix() for p in (ROOT/'qa/prompt-validation/2026-11-01').glob('yousell-new-host-review-20261101*')]
files=[]
for value in paths:
    path=ROOT/value
    files.extend([p for p in path.rglob('*') if p.is_file() and '__pycache__' not in p.parts] if path.is_dir() else [path])
relative=sorted(set(p.relative_to(ROOT).as_posix() for p in files))
index=Path(tempfile.gettempdir())/'yousell-reinstall-audit-index'
assert not index.exists(),'Unexpected existing temporary index'
env=dict(os.environ,GIT_INDEX_FILE=str(index))
def git(*args,input=None):return subprocess.check_output(['git','-C',str(ROOT),*args],input=input,env=env).decode().strip()
try:
    git('read-tree',base)
    git('add','--',*relative)
    tree=git('write-tree')
    head=git('commit-tree',tree,'-p',base,input=b'agent: codex; immutable YouSell Nov1 restore audit snapshot\n')
    changed=git('diff','--name-only',base,head).splitlines()
finally:index.unlink(missing_ok=True)
packet={'task_id':'YS-THEME-RESTORE-20261101-01','title':'Restore approved search-centred YouSell theme to new Hostinger account; repair worker target and migrated mail DNS','agent':'codex','project':'YouSell.Online','checkout':str(ROOT),'status':'COMPLETED','base':base,'head':head,'completed_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'files':changed,'qa':'49 YouSell tests passed; independent review approved; 25 deployed hashes; 4 viewport public checks; actual signup to TEST checkout; Stripe TEST decline/success + signed webhook + worker report + owner-only downloads; synthetic cleanup. Public mail MX/SPF/DKIM/DMARC restored, website records preserved. Email inbox verification remains pending: provider Transient/General relay bounce after DNS migration.','notes':'No real-money charge. Browser checkout submission was not clicked; separate genuine TEST intent/webhook covered payment. Product prices/availability and public LIVE Stripe mode preserved. Exact remote theme before/after diffs/hashes in remote-file-changes.json; DNS snapshots before/intermediate/final included. Private backups retained. Branch and shared index untouched. This completes theme restoration; mail delivery follow-up remains explicitly open.'}
destination=Path('C:/Users/PC/.config/ai-code-change-log/pending')/(packet['task_id']+'.json')
destination.write_text(json.dumps(packet,indent=2),encoding='utf8')
print(json.dumps({'packet':str(destination),'files':len(changed),'head':head}))
