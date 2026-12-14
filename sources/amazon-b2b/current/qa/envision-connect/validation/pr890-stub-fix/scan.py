"""Narrow declaration and last-commit call audit; run from repository root."""
from pathlib import Path
from collections import defaultdict
import re
import subprocess

files = [Path('qa/envision-connect/test_assistant_bridge.php'), Path('qa/envision-connect/test_assistant_bridge_runtime.php'), Path('roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-assistant-bridge.php')]
texts = [p.read_text(encoding='utf-8') for p in files]
patterns = {'function': r'^function\s+([\w]+)', 'class/trait/interface': r'^\s*(?:abstract\s+|final\s+)?(?:class|trait|interface)\s+(\w+)', 'constant': r"^\s*(?:define\(\s*['\"](\w+)['\"]|const\s+(\w+))"}
for p, s in zip(files, texts):
    print(p)
    for kind, pattern in patterns.items():
        found = defaultdict(list)
        for m in re.finditer(pattern, s, re.M):
            found[next(g for g in m.groups() if g).lower()].append(s.count('\n', 0, m.start())+1)
        duplicates = {k:v for k,v in found.items() if len(v)>1}
        print(f'  {kind}: {len(found)} names; duplicates={duplicates}')
    print(f'  CRLF={p.read_bytes().count(bytes([13,10]))}')
# Candidate calls on added bridge lines; exclude methods/static calls and PHP syntax.
diff = subprocess.check_output(['git','show','HEAD','--format=','--',str(files[2])], text=True, encoding='utf-8')
added = '\n'.join(l[1:] for l in diff.splitlines() if l.startswith('+') and not l.startswith('+++'))
calls = set(re.findall(r'(?<![\w:>$])\b(\w+)\s*\(', added))
keywords = set('if foreach array return empty isset function string int bool max null finally try'.split())
known = set(re.findall(r'\bfunction\s+(\w+)\s*\(', '\n'.join(texts)))
print('Added-line calls requiring PHP built-in or manual review:', sorted(calls-known-keywords))
print('Added-line calls defined in harness/bridge:', sorted(calls & known))
# Runtime/bridge share a process; unit/runtime test files are separate executables.
for p, s in zip(files[:2], texts[:2]):
    for kind, pattern in patterns.items():
        names = lambda text: {next(g for g in m.groups() if g).lower() for m in re.finditer(pattern, text, re.M)}
        print(f'{p.name} + bridge {kind} collisions:', sorted(names(s) & names(texts[2])))
