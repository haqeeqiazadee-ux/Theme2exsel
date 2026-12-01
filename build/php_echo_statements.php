<?php
/**
 * Lists every echo / print / <?= statement of the PHP source read from STDIN, as JSON [{"line": n, "expr": "..."}].
 *
 * Used by build/package_suite.py's escaping gate. PHP's own tokenizer finds the statements, so keyword case
 * (ECHO), strings, comments, inline HTML and multi-line statements are all handled exactly as PHP reads them:
 * "print_r", "->echo()" and the text "Print / save" in HTML are not statements. Each expression is the source text
 * between the keyword and the ';' at bracket depth 0 (or the closing tag), comments removed.
 */
$src    = stream_get_contents( STDIN );
$tokens = token_get_all( $src );
$count  = count( $tokens );
$out    = array();
for ( $i = 0; $i < $count; $i++ ) {
	$tok = $tokens[ $i ];
	if ( ! is_array( $tok ) || ! in_array( $tok[0], array( T_ECHO, T_PRINT, T_OPEN_TAG_WITH_ECHO ), true ) ) {
		continue;
	}
	$line  = $tok[2];
	$expr  = '';
	$depth = 0;
	for ( $j = $i + 1; $j < $count; $j++ ) {
		$x = $tokens[ $j ];
		if ( is_array( $x ) ) {
			if ( T_CLOSE_TAG === $x[0] ) {
				break;
			}
			if ( T_COMMENT === $x[0] || T_DOC_COMMENT === $x[0] ) {
				continue;
			}
			if ( T_CURLY_OPEN === $x[0] || T_DOLLAR_OPEN_CURLY_BRACES === $x[0] ) {
				$depth++;
			}
			$expr .= $x[1];
			continue;
		}
		if ( '(' === $x || '[' === $x || '{' === $x ) {
			$depth++;
		} elseif ( ')' === $x || ']' === $x || '}' === $x ) {
			$depth--;
		} elseif ( ';' === $x && $depth <= 0 ) {
			break;
		}
		$expr .= $x;
	}
	$out[] = array( 'line' => $line, 'expr' => trim( $expr ) );
}
echo json_encode( $out );
