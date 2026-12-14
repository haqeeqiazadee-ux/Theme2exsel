"""Set the dictation switch on envision-connect.com (on | off), read it back and purge the page cache.

Run with C:/Users/PC/.browser-use-env/Scripts/python.exe. One option row; undo = run again with the other value.
"""
import json
import shlex
import sys

sys.path.insert(0, "C:/Users/PC/Projects/amazon-dropship-scoring/scripts/storelink")
import remote  # noqa: E402

value = sys.argv[1] if len(sys.argv) > 1 else ""
if value not in ("on", "off", "read"):
    raise SystemExit("usage: set_voice.py on|off|read")
s = remote.site("envision-connect.com")
c = remote.sl_client()
remote.check_binding(c, "envision-connect.com", s)
d = shlex.quote(remote.sl_site_dir(c, s))
out = {"before": remote.run(c, f"cd {d} && wp option get t2x_widget_voice 2>/dev/null || echo '(unset)'", 120).strip()}
if value != "read":
    out["update"] = remote.run(c, f"cd {d} && wp option update t2x_widget_voice {shlex.quote(value)} 2>&1 | tail -1", 120).strip()
    out["after"] = remote.run(c, f"cd {d} && wp option get t2x_widget_voice", 120).strip()
    out["purge"] = remote.run(c, f"cd {d} && wp litespeed-purge all 2>&1 | tail -1", 180).strip()
out["mode"] = remote.run(c, f"cd {d} && wp option get t2x_widget_mode", 120).strip()
out["php"] = remote.run(c, f"cd {d} && wp eval 'echo PHP_VERSION;'", 120).strip()
print(json.dumps(out))
