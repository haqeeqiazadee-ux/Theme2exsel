import sys, types
sys.path.insert(0, "C:/q/envision-tier-pricing")
import m360_busy as m


def fake(out="", rc=0, exc=None):
    def run(*a, **k):
        if exc:
            raise exc
        return types.SimpleNamespace(stdout=out, returncode=rc)
    return run


ok = 0
for out, rc, want in [("Running\r\n", 0, True), ("Ready\n", 0, False), ("", 0, False), ("Running\n", 1, False), ("Disabled", 0, False)]:
    m.subprocess.run = fake(out, rc)
    ok += (m.media360_running() is want)
m.subprocess.run = fake(exc=OSError())
ok += (m.media360_running() is False)
calls = iter([True, True, False])
m.media360_running = lambda: next(calls)
m.time.sleep = lambda s: None
ok += (m.wait_for_media360(600, 60) == 120)
m.media360_running = lambda: True
ok += (m.wait_for_media360(600, 60) == 600)
print(f"{ok}/8")
