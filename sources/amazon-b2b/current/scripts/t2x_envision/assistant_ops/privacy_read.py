"""Read-only: the live privacy page as WordPress stores it (id, how it is built, its headings). Saves the content locally."""
import json
import shlex
import sys

sys.path.insert(0, "C:/Users/PC/Projects/amazon-dropship-scoring/scripts/storelink")
import remote  # noqa: E402

PHP = r"""<?php
$p = get_page_by_path( 'privacy-policy' );
$out = array( 'found' => (bool) $p );
if ( $p ) {
	$c = (string) $p->post_content;
	preg_match_all( '/<h([1-4])[^>]*>(.*?)<\/h\1>/is', $c, $m, PREG_SET_ORDER );
	$out += array(
		'id' => (int) $p->ID, 'status' => $p->post_status, 'modified' => $p->post_modified_gmt, 'chars' => strlen( $c ),
		'template' => (string) get_post_meta( $p->ID, '_wp_page_template', true ),
		'elementor' => (string) get_post_meta( $p->ID, '_elementor_edit_mode', true ),
		'has_blocks' => false !== strpos( $c, '<!-- wp:' ),
		'privacy_page_option' => (int) get_option( 'wp_page_for_privacy_policy' ),
		'headings' => array_map( static function ( $h ) { return 'h' . $h[1] . ': ' . trim( wp_strip_all_tags( $h[2] ) ); }, $m ),
		'revisions' => count( wp_get_post_revisions( $p->ID ) ),
		'content_b64' => base64_encode( $c ),
	);
}
echo wp_json_encode( $out );
"""
s = remote.site("envision-connect.com")
c = remote.sl_client()
remote.check_binding(c, "envision-connect.com", s)
d = remote.sl_site_dir(c, s)
home = remote.run(c, "echo $HOME", 60).strip()
target = home + "/staging/privacy_read.php"
sftp = c.open_sftp()
with sftp.open(target, "w") as fh:
    fh.write(PHP)
sftp.close()
raw = remote.run(c, f"cd {shlex.quote(d)} && wp eval-file {shlex.quote(target)} 2>/dev/null | tail -1; rm -f {shlex.quote(target)}", 300)
data = json.loads(raw.strip().splitlines()[-1])
if data.get("content_b64"):
    import base64
    open("S:/q/envision-widget/privacy_live_before.html", "wb").write(base64.b64decode(data.pop("content_b64")))
print(json.dumps(data, indent=1, ensure_ascii=False))
