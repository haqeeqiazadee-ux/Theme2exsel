<?php
/** Offline tests for theme2exsel_search_publish (Codex backlog PR 222 P2: one generation). Run: php qa/theme2exsel/test_search_publish.php */
$pass = 0; $fail = 0;
function check( $n, $ok ) { global $pass, $fail; if ( $ok ) { $pass++; } else { $fail++; echo "FAIL $n\n"; } }
$src = (string) file_get_contents( dirname( __DIR__, 2 ) . '/roadmap/phase2/amazon_own/theme2exsel/inc/search-ai.php' );
check( 'function found', 1 === preg_match( '/function theme2exsel_search_publish\(.*?\n}\n/s', $src, $m ) );
eval( $m[0] );
function fresh() { $d = sys_get_temp_dir() . '/t2xsp_' . bin2hex( random_bytes( 4 ) ) . '/'; mkdir( $d ); return $d; }
function listing( $d ) { $l = array_values( array_diff( scandir( $d ), array( '.', '..' ) ) ); sort( $l ); return $l; }
function rrm( $d ) { foreach ( array_diff( scandir( $d ), array( '.', '..' ) ) as $f ) { is_dir( $d . $f ) ? rrm( $d . $f . '/' ) : unlink( $d . $f ); if ( is_dir( $d . $f ) ) { @rmdir( $d . $f ); } } @rmdir( $d ); }

/* first publish into an empty directory */
$d = fresh();
check( 'first publish returns true', true === theme2exsel_search_publish( $d, '<?php return 1;', '{"v":1}' ) );
check( 'both files in place, no temporaries', array( 'index.json', 'index.php' ) === listing( $d ) && '{"v":1}' === file_get_contents( $d . 'index.json' ) && '<?php return 1;' === file_get_contents( $d . 'index.php' ) );
/* second publish replaces both as a pair */
check( 'second publish true', true === theme2exsel_search_publish( $d, '<?php return 2;', '{"v":2}' ) );
check( 'generation 2 in both files, no temporaries', '{"v":2}' === file_get_contents( $d . 'index.json' ) && '<?php return 2;' === file_get_contents( $d . 'index.php' ) && 2 === count( listing( $d ) ) );
/* the json move fails: the php file goes back to generation 2 so both files agree */
unlink( $d . 'index.json' ); mkdir( $d . 'index.json' ); file_put_contents( $d . 'index.json/keep', 'x' );
$r = @theme2exsel_search_publish( $d, '<?php return 3;', '{"v":3}' );
check( 'failed json move reports publish failed', 'publish failed' === $r );
check( 'php restored to the previous generation (never new php with old json)', '<?php return 2;' === file_get_contents( $d . 'index.php' ) );
check( 'no temporary or backup files left', array( 'index.json', 'index.php' ) === listing( $d ) );
rrm( $d );
/* json exists but php does not: a failed json move leaves no new php beside the old json */
$d = fresh(); mkdir( $d . 'index.json' ); file_put_contents( $d . 'index.json/keep', 'x' );
$r = @theme2exsel_search_publish( $d, '<?php return 9;', '{"v":9}' );
check( 'no previous php: failed json move removes the new php again', 'publish failed' === $r && ! is_file( $d . 'index.php' ) && 1 === count( listing( $d ) ) );
rrm( $d );
/* the backup of the current php cannot be written: nothing is replaced */
$d = fresh(); theme2exsel_search_publish( $d, '<?php return 1;', '{"v":1}' );
mkdir( $d . 'index.TAGX.prev.php' );   // the backup name is taken by a directory: the copy fails
$r = @theme2exsel_search_publish( $d, '<?php return 2;', '{"v":2}', 'TAGX' );
check( 'backup failure aborts before any rename', 'backup failed' === $r && '<?php return 1;' === file_get_contents( $d . 'index.php' ) && '{"v":1}' === file_get_contents( $d . 'index.json' ) );
check( 'backup failure leaves no new temporaries', array( 'index.TAGX.prev.php', 'index.json', 'index.php' ) === listing( $d ) );
rmdir( $d . 'index.TAGX.prev.php' ); rrm( $d );
/* an unwritable target: short write, nothing left behind */
set_error_handler( function () { return true; } );
$r = theme2exsel_search_publish( sys_get_temp_dir() . '/t2xsp_missing_' . bin2hex( random_bytes( 4 ) ) . '/', 'a', 'b' );
restore_error_handler();
check( 'unwritable directory -> short write', 'short write' === $r );
check( 'build calls the helper; the only renames left are the three inside it', false !== strpos( $src, 'theme2exsel_search_publish( $dir, $php, $json )' ) && 3 === substr_count( $src, 'rename(' ) );
echo $fail ? "FAILED ($pass checks, $fail failures)\n" : "OK ($pass checks, 0 failures)\n";
exit( $fail ? 1 : 0 );
