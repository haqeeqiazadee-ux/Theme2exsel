"""Set the assistant widget switch on envision-connect.com (off | staff | on), read it back and purge the page cache.

Run with C:/Users/PC/.browser-use-env/Scripts/python.exe. One option row; undo = run again with the previous mode.
"""
import json
import shlex
import sys

sys.path.insert(0, "C:/Users/PC/Projects/amazon-dropship-scoring/scripts/storelink")
import remote  # noqa: E402

mode = sys.argv[1] if len(sys.argv) > 1 else ""
if mode not in ("off", "staff", "on", "read"):
    raise SystemExit("usage: set_mode.py off|staff|on|read")
s = remote.site("envision-connect.com")
c = remote.sl_client()
remote.check_binding(c, "envision-connect.com", s)
d = shlex.quote(remote.sl_site_dir(c, s))
out = {"before": remote.run(c, f"cd {d} && wp option get t2x_widget_mode 2>/dev/null || echo '(unset)'", 120).strip()}
if mode != "read":
    out["update"] = remote.run(c, f"cd {d} && wp option update t2x_widget_mode {shlex.quote(mode)} 2>&1 | tail -1", 120).strip()
    out["after"] = remote.run(c, f"cd {d} && wp option get t2x_widget_mode", 120).strip()
    out["purge"] = remote.run(c, f"cd {d} && wp litespeed-purge all 2>&1 | tail -1", 180).strip()
out["plugin_files"] = remote.run(c, f"cd {d} && ls -la wp-content/mu-plugins/envision-assistant-widget.* 2>&1 | awk '{{print $5, $9}}'", 60).strip().splitlines()
print(json.dumps(out))
