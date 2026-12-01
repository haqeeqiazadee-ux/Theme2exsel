<?php
/**
 * Lists every echo / print / <?= statement of the PHP source read from STDIN, as JSON [{"line": n, "expr": "..."}].
 *
 * Used by build/package_suite.py's escaping gate. PHP's own tokenizer finds the statements, so keyword case
 * (ECHO), strings, comments, inline HTML and multi-line statements are all handled exactly as PHP reads them:
 * "print_r", "->echo()" and the text "Print / save" in HTML are not statements. Each expression is the source text
 * between the keyword and the ';' at bracket depth 0 (or the closing tag), comments removed.
 *
 * A double-quoted, backtick or heredoc string that interpolates anything (a variable of any spelling, {$...},
 * ${...}) is written out as "{$__interpolated__}", so the Python side never has to guess what PHP would interpolate.
 * A string with no interpolation is written out as it appears.
 */
$src    = stream_get_contents( STDIN );
$tokens = token_get_all( $src );
$count  = count( $tokens );
$out    = array();
$interp = array( T_VARIABLE, T_CURLY_OPEN, T_DOLLAR_OPEN_CURLY_BRACES, T_STRING_VARNAME );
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
		// An interpolating-capable string: '"' ... '"', `...`, or <<<ID ... ID.
		$open = is_array( $x ) ? ( T_START_HEREDOC === $x[0] ? 'heredoc' : '' ) : ( '"' === $x ? '"' : ( '`' === $x ? '`' : '' ) );
		if ( '' !== $open ) {
			$k       = $j + 1;
			$text    = is_array( $x ) ? $x[1] : $x;
			$has_var = false;
			for ( ; $k < $count; $k++ ) {
				$y = $tokens[ $k ];
				if ( is_array( $y ) && in_array( $y[0], $interp, true ) ) {
					$has_var = true;
				}
				$text .= is_array( $y ) ? $y[1] : $y;
				if ( 'heredoc' === $open ? ( is_array( $y ) && T_END_HEREDOC === $y[0] ) : ( ! is_array( $y ) && $y === $open ) ) {
					break;
				}
			}
			// A backtick string runs a shell command whatever it contains, so it always counts as interpolating.
			$expr .= ( $has_var || '`' === $open ) ? '"{$__interpolated__}"' : ( 'heredoc' === $open ? '""' : $text );
			$j     = $k;
			continue;
		}
		if ( is_array( $x ) ) {
			if ( T_CLOSE_TAG === $x[0] ) {
				break;
			}
			if ( T_COMMENT === $x[0] || T_DOC_COMMENT === $x[0] ) {
				continue;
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
