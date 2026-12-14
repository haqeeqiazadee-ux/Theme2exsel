"""NL-LOC-CONTENT-DRAFTS-20260925: reviewer-ready nl_NL content drafts.

Three draft sets: B2B legal pages, theme2exsel customizer content strings, and
WooCommerce transactional email subjects/headings. Every draft carries a
"DRAFT - requires native + legal review" banner and is never treated as final.

This package writes its own minimal Ollama HTTP client (ollama_client.py) per the
task card's mutation boundary. It does not import scripts/localisation/ollama_client.py,
which another lane is writing concurrently.
"""
