"""Publish the updated privacy notice on envision-connect.com (page 17024).

Refuses unless the live content is byte-for-byte the copy the update was built from. Keeps the old content in the
store's backup folder (WordPress also keeps a revision). Reads the result back and purges the page cache.
Run with C:/Users/PC/.browser-use-env/Scripts/python.exe. Usage: privacy_publish.py dry|apply
"""
import hashlib
import json
import shlex
import sys
from pathlib import Path

sys.path.insert(0, "C:/Users/PC/Projects/amazon-dropship-scoring/scripts/storelink")
import remote  # noqa: E402

D = Path("S:/q/envision-widget")
mode = sys.argv[1] if len(sys.argv) > 1 else ""
if mode not in ("dry", "apply"):
    raise SystemExit("usage: privacy_publish.py dry|apply")
old = (D / "privacy_live_before.html").read_bytes()
new = (D / "privacy_live_after.html").read_bytes()
OLD_SHA, NEW_SHA = hashlib.sha256(old).hexdigest(), hashlib.sha256(new).hexdigest()

PHP = r"""<?php
$id = 17024; $apply = %APPLY%; $old_sha = '%OLD%'; $new_sha = '%NEW%'; $new_file = '%FILE%'; $backup = '%BACKUP%';
$p = get_post( $id );
$out = array( 'id' => $id, 'found' => (bool) $p, 'applied' => false );
if ( ! $p || 'page' !== $p->post_type || 'privacy-policy' !== $p->post_name ) { $out['error'] = 'not the privacy page'; echo wp_json_encode( $out ); return; }
$cur = (string) $p->post_content;
$out['live_sha_matches_source'] = hash( 'sha256', $cur ) === $old_sha;
$new = (string) file_get_contents( $new_file );
$out['new_file_ok'] = hash( 'sha256', $new ) === $new_sha;
$out['can_edit'] = current_user_can( 'unfiltered_html' ) && current_user_can( 'edit_post', $id );
if ( ! $out['live_sha_matches_source'] || ! $out['new_file_ok'] || ! $out['can_edit'] ) { echo wp_json_encode( $out ); return; }
if ( $apply ) {
	if ( ! is_dir( dirname( $backup ) ) ) { wp_mkdir_p( dirname( $backup ) ); }
	$out['backup_written'] = strlen( $cur ) === file_put_contents( $backup, $cur ) && hash_file( 'sha256', $backup ) === $old_sha;
	if ( ! $out['backup_written'] ) { echo wp_json_encode( $out ); return; }
	$r = wp_update_post( wp_slash( array( 'ID' => $id, 'post_content' => $new ) ), true );
	$out['update'] = is_wp_error( $r ) ? $r->get_error_code() : (int) $r;
	clean_post_cache( $id );
	$after = (string) get_post( $id )->post_content;
	$out['readback_sha_matches_new'] = hash( 'sha256', $after ) === $new_sha;
	$out['applied'] = ! is_wp_error( $r ) && $out['readback_sha_matches_new'];
	$out['readback_chars'] = strlen( $after );
	$out['revisions'] = count( wp_get_post_revisions( $id ) );
	if ( $out['applied'] ) { do_action( 'litespeed_purge_post', $id ); }
}
echo wp_json_encode( $out );
"""
s = remote.site("envision-connect.com")
c = remote.sl_client()
remote.check_binding(c, "envision-connect.com", s)
d = remote.sl_site_dir(c, s)
home = remote.run(c, "echo $HOME", 60).strip()
php_path, new_path = home + "/staging/privacy_publish.php", home + "/staging/privacy_new.html"
backup = home + "/t2x-backups/20261117T130102Z/privacy_17024_before.html"
sftp = c.open_sftp()
with sftp.open(new_path, "wb") as fh:
    fh.write(new)
with sftp.open(php_path, "w") as fh:
    fh.write(PHP.replace("%APPLY%", "true" if mode == "apply" else "false").replace("%OLD%", OLD_SHA).replace("%NEW%", NEW_SHA)
             .replace("%FILE%", new_path).replace("%BACKUP%", backup))
sftp.close()
raw = remote.run(c, f"cd {shlex.quote(d)} && wp eval-file {shlex.quote(php_path)} --user=1 2>/dev/null | tail -1; rm -f {shlex.quote(php_path)} {shlex.quote(new_path)}", 300)
out = json.loads(raw.strip().splitlines()[-1])
if mode == "apply" and out.get("applied"):
    out["purge"] = remote.run(c, f"cd {shlex.quote(d)} && wp litespeed-purge all 2>&1 | tail -1", 180).strip()
print(json.dumps(out))
