"""Verify final deployed theme bytes and update exact remote-change evidence."""
import difflib
import hashlib
import json
import sys
import tarfile
from pathlib import Path

Q=Path(__file__).resolve().parent;ROOT=Q.parents[1]
T=ROOT/'integrations/yousell/theme2exsel-services'
sys.path.insert(0,str(ROOT/'scripts/oneshot'))
import yousell_e5_build as B

manifest=json.loads((Q/'remote-file-changes.json').read_text())
rows=[];verified={}
c=B.connect()
try:
    s=c.open_sftp()
    with tarfile.open(Q/'theme-before.tgz') as archive:
        for file in sorted(p for p in T.rglob('*') if p.is_file()):
            rel=file.relative_to(T).as_posix();after=file.read_bytes()
            remote=B.DOCROOT+'/wp-content/themes/theme2exsel-services/'+rel
            with s.open(remote,'rb') as stream:actual=stream.read()
            assert actual==after,rel
            verified[rel]=hashlib.sha256(after).hexdigest()
            try:before=archive.extractfile('theme2exsel-services/'+rel).read()
            except KeyError:before=b''
            if before==after:continue
            row={'remote_path':'/home/u589424892/'+remote,'before_sha256':hashlib.sha256(before).hexdigest() if before else None,'after_sha256':verified[rel]}
            try:row['unified_diff']=''.join(difflib.unified_diff(before.decode('utf8').splitlines(keepends=True),after.decode('utf8').splitlines(keepends=True),fromfile='before/theme2exsel-services/'+rel,tofile='after/theme2exsel-services/'+rel))
            except UnicodeDecodeError:row['binary']=True
            rows.append(row)
    manifest['files']=rows
    (Q/'remote-file-changes.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
    (Q/'final-theme-hashes.json').write_text(json.dumps({'agent':'codex','verified':len(verified),'sha256':verified},indent=2),encoding='utf8')
    print('PASS: '+str(len(verified))+' deployed files match local release; exact remote changes recorded')
finally:c.close()
