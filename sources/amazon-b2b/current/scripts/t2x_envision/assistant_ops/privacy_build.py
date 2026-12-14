"""Build the updated privacy notice from the live copy: one new section and four small edits (exact, single-match)."""
import hashlib
from pathlib import Path

D = Path("S:/q/envision-widget")
raw = (D / "privacy_live_before.html").read_bytes().decode("utf-8")
LF, CR = chr(10), chr(13)
if raw.count(LF) != raw.count(CR + LF):
    raise SystemExit("mixed line endings: not handled")
CRLF = (CR + LF) in raw
old = raw.replace(CR + LF, LF)

SECTION = """<h2>14. Our Website Assistant</h2>
Our website has an automated assistant that answers questions about our products and our published terms. It uses artificial intelligence and its answers can be wrong: prices, stock and delivery times are confirmed on the product page and in your order confirmation, not in the chat. Using the assistant is optional. You can always contact us by email or through the enquiry form instead.
<ul>
 	<li><strong>What we process:</strong> the questions you type, any photo or voice note you send, the answers given, and a session identifier that links the messages of one visit. Barcodes and the text on a photo are read in your own browser. If you ask about an order, the order number, your email address and the one-time code are checked by our own website and are not sent to the assistant's providers.</li>
 	<li><strong>Why, and on what basis:</strong> to answer the enquiry you choose to make, and to keep the assistant secure and working (legitimate interests, Art. 6(1)(f)).</li>
 	<li><strong>Who receives it:</strong> the assistant service runs on servers in the European Union (Railway). To produce an answer, your question and the conversation are sent to our AI model provider, Groq, which also turns a voice note into text. Your question, and a reduced copy of a photo, are sent to Voyage AI to be matched against our catalogue. Technical records of each exchange, with email addresses and telephone numbers removed, are kept by our monitoring providers, Langfuse and LangSmith.</li>
 	<li><strong>International transfers:</strong> Groq, Voyage AI, Langfuse and LangSmith process this data in the United States. Section 8 applies to these transfers.</li>
 	<li><strong>Retention:</strong> the assistant service keeps a conversation for the session only. A session ends after 30 minutes without activity and at most 24 hours after it started. A voice note is discarded as soon as it has been turned into text. The technical records are kept by the monitoring providers only for as long as we need them to investigate faults and improve the assistant.</li>
 	<li><strong>Your choices:</strong> "Clear this chat" in the assistant deletes the conversation from the assistant service and from your browser. It does not remove the technical records described above; to have those deleted, or to object to this processing, contact us as described in section 10.</li>
 	<li><strong>No automated decisions:</strong> the assistant does not make decisions about you.</li>
</ul>
"""

TAB = chr(9)
ITEM = " " + TAB + "<li>"
EDITS = [
    ("<em>Last updated: 22 June 2026</em>", "<em>Last updated: 17 November 2026</em>"),
    (ITEM + "<strong>Tax authorities, auditors, and advisers</strong> where legally required.</li>" + LF,
     ITEM + "<strong>Website assistant providers:</strong> Railway, Groq, Voyage AI, Langfuse and LangSmith (see section 14)</li>" + LF
     + ITEM + "<strong>Tax authorities, auditors, and advisers</strong> where legally required.</li>" + LF),
    ("We do not transfer your personal data outside the European Economic Area (EEA).",
     "Apart from the website assistant described in section 14, we do not transfer your personal data outside the EEA."),
    (ITEM + "<strong>Server/technical logs:</strong> 12 months.</li>" + LF,
     ITEM + "<strong>Server/technical logs:</strong> 12 months.</li>" + LF
     + ITEM + "<strong>Website assistant conversations:</strong> see section 14.</li>" + LF),
    ('We may update this Privacy Policy. The current version is always available on envision-connect.com with the "last updated" date.' + LF,
     'We may update this Privacy Policy. The current version is always available on envision-connect.com with the "last updated" date.' + LF + SECTION),
]
new = old
for a, b in EDITS:
    if new.count(a) != 1:
        raise SystemExit("count %d for: %s" % (new.count(a), a[:70]))
    new = new.replace(a, b)
if CRLF:
    new = new.replace(LF, CR + LF)
(D / "privacy_live_after.html").write_bytes(new.encode("utf-8"))
print({"old_sha256": hashlib.sha256(raw.encode("utf-8")).hexdigest(), "new_sha256": hashlib.sha256(new.encode("utf-8")).hexdigest(),
       "old_chars": len(raw), "new_chars": len(new), "h2_before": raw.count("<h2>"), "h2_after": new.count("<h2>"), "crlf": CRLF})
