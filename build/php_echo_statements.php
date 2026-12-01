<?php
/**
 * Lists every statement of the PHP source read from STDIN that prints something, as JSON
 * [{"line": n, "expr": "..."}], for build/package_suite.py's escaping gate.
 *
 * PHP's own tokenizer finds them, so keyword case (ECHO), strings, comments, inline HTML and multi-line statements
 * are all read exactly as PHP reads them: "print_r", "->echo()" and the text "Print / save" in HTML are not
 * statements. Statements covered:
 *   echo / print / <?=          the expression up to the ';' at bracket depth 0 (or the closing tag)
 *   printf( ... )               reported as sprintf( ... ), so it is judged like sprintf
 *   exit( ... ) / die( ... )    a string argument is printed: the argument is reported (exit; and exit( 0 ) are safe)
 *   vprintf, print_r, var_dump, var_export, readfile, fpassthru, passthru
 *                               reported as __direct_output__( ... ), which is never safe
 *
 * A double-quoted string that interpolates anything (a variable of any spelling, {$...}, ${...}), a heredoc that does,
 * and every backtick string (it runs a shell command) is written out as "{$__interpolated__}", so the Python side
 * never has to guess what PHP would interpolate. A string with no interpolation is written out as it appears.
 */
$src    = stream_get_contents( STDIN );
$tokens = token_get_all( $src );
$count  = count( $tokens );
$interp = array( T_VARIABLE, T_CURLY_OPEN, T_DOLLAR_OPEN_CURLY_BRACES, T_STRING_VARNAME );

/**
 * Renders tokens from $from until $stop( $depth, $token ) says to stop; returns [ text, index of the stop token ].
 * Comments are dropped and interpolating strings are replaced by the marker.
 */
function t2x_render( $tokens, $count, $from, $stop_at_semicolon, $call_mode ) {
	global $interp;
	$expr  = '';
	$depth = 0;
	for ( $j = $from; $j < $count; $j++ ) {
		$x    = $tokens[ $j ];
		$open = is_array( $x ) ? ( T_START_HEREDOC === $x[0] ? 'heredoc' : '' ) : ( '"' === $x ? '"' : ( '`' === $x ? '`' : '' ) );
		if ( '' !== $open ) {
			$k       = $j + 1;
			$text    = is_array( $x ) ? $x[1] : $x;
			$body    = '';
			$has_var = false;
			for ( ; $k < $count; $k++ ) {
				$y = $tokens[ $k ];
				if ( is_array( $y ) && in_array( $y[0], $interp, true ) ) {
					$has_var = true;
				}
				$text .= is_array( $y ) ? $y[1] : $y;
				if ( is_array( $y ) && T_ENCAPSED_AND_WHITESPACE === $y[0] ) {
					$body .= $y[1];
				}
				if ( 'heredoc' === $open ? ( is_array( $y ) && T_END_HEREDOC === $y[0] ) : ( ! is_array( $y ) && $y === $open ) ) {
					break;
				}
			}
			// A backtick string runs a shell command whatever it contains, so it always counts as interpolating.
			$expr .= ( $has_var || '`' === $open ) ? '"{$__interpolated__}"' : ( 'heredoc' === $open ? "'" . addcslashes( $body, "'\\" ) . "'" : $text );
			$j     = $k;
			continue;
		}
		if ( is_array( $x ) ) {
			if ( T_CLOSE_TAG === $x[0] && $stop_at_semicolon ) {
				return array( $expr, $j );
			}
			if ( T_COMMENT === $x[0] || T_DOC_COMMENT === $x[0] ) {
				// A comment separates tokens: "$x/**/or/**/1" is $x or 1, so it leaves a space, never nothing.
				$expr .= ' ';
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
			if ( $call_mode && 0 === $depth ) {
				return array( $expr . $x, $j );
			}
		} elseif ( ';' === $x && $depth <= 0 && $stop_at_semicolon ) {
			return array( $expr, $j );
		}
		$expr .= $x;
	}
	return array( $expr, $count );
}

/** Index of the next token that is not whitespace or a comment. */
function t2x_next( $tokens, $count, $i ) {
	for ( $j = $i + 1; $j < $count; $j++ ) {
		$x = $tokens[ $j ];
		if ( is_array( $x ) && in_array( $x[0], array( T_WHITESPACE, T_COMMENT, T_DOC_COMMENT ), true ) ) {
			continue;
		}
		return $j;
	}
	return $count;
}

/** Index of the previous token that is not whitespace or a comment, or -1. */
function t2x_prev( $tokens, $i ) {
	for ( $j = $i - 1; $j >= 0; $j-- ) {
		$x = $tokens[ $j ];
		if ( is_array( $x ) && in_array( $x[0], array( T_WHITESPACE, T_COMMENT, T_DOC_COMMENT ), true ) ) {
			continue;
		}
		return $j;
	}
	return -1;
}

$direct = array( 'vprintf', 'print_r', 'var_dump', 'var_export', 'readfile', 'fpassthru', 'passthru' );
$out    = array();
for ( $i = 0; $i < $count; $i++ ) {
	$tok = $tokens[ $i ];
	if ( ! is_array( $tok ) ) {
		continue;
	}
	$line = $tok[2];
	if ( in_array( $tok[0], array( T_ECHO, T_PRINT, T_OPEN_TAG_WITH_ECHO ), true ) ) {
		list( $expr ) = t2x_render( $tokens, $count, $i + 1, true, false );
		$out[]        = array( 'line' => $line, 'expr' => trim( $expr ) );
		continue;
	}
	// A function name is T_STRING (printf) or, fully qualified, T_NAME_FULLY_QUALIFIED (\printf).
	$is_name = T_STRING === $tok[0] || ( defined( 'T_NAME_FULLY_QUALIFIED' ) && T_NAME_FULLY_QUALIFIED === $tok[0] );
	if ( T_EXIT === $tok[0] || $is_name ) {
		$name = strtolower( ltrim( $tok[1], '\\' ) );
		if ( $is_name && 'printf' !== $name && ! in_array( $name, $direct, true ) ) {
			continue;
		}
		// Not a method, a static call, a declaration or a "new": ->printf(), ::printf(), function printf, new printf.
		$p = t2x_prev( $tokens, $i );
		if ( $p >= 0 && is_array( $tokens[ $p ] ) && in_array( $tokens[ $p ][0], array( T_OBJECT_OPERATOR, T_NULLSAFE_OBJECT_OPERATOR, T_DOUBLE_COLON, T_FUNCTION, T_NEW ), true ) ) {
			continue;
		}
		$n = t2x_next( $tokens, $count, $i );
		if ( $n >= $count || '(' !== $tokens[ $n ] ) {
			continue; // exit; or a constant called like the function
		}
		list( $call ) = t2x_render( $tokens, $count, $n, false, true );
		if ( T_EXIT === $tok[0] ) {
			$inner = trim( substr( $call, 1, -1 ) );
			if ( '' !== $inner ) {
				$out[] = array( 'line' => $line, 'expr' => $inner );
			}
		} elseif ( 'printf' === $name ) {
			$out[] = array( 'line' => $line, 'expr' => 'sprintf' . $call );
		} elseif ( in_array( $name, array( 'print_r', 'var_export' ), true ) && preg_match( '/,\s*true\s*\)$/i', $call ) ) {
			continue; // print_r( $x, true ) and var_export( $x, true ) return a string and print nothing
		} else {
			$out[] = array( 'line' => $line, 'expr' => '__direct_output__' . $call );
		}
	}
}
echo json_encode( $out );
