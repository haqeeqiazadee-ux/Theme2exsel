"""Offline regression tests; no production requests or credentials."""
import urllib.request
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest

import audit_public
from audit_public import Client, SameOriginRedirect, allowed, inspect_html, sitemap_urls


@pytest.mark.parametrize("url", [
    "http://envision-connect.com/", "https://envision-connect.com.evil.test/",
    "https://envision-connect.com@evil.test/", "https://envision-connect.com/?add-to-cart=1",
    "https://envision-connect.com/#x", "https://localhost/", "file:///etc/passwd",
])
def test_rejects_out_of_scope_urls(url):
    assert not allowed(url)


def test_sitemap_ignores_image_urls_and_deduplicates_pages():
    xml = b'''<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
      xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">
      <url><loc>https://envision-connect.com/about-us/</loc>
        <image:image><image:loc>https://cdn.example/image.jpg</image:loc></image:image></url>
      <url><loc>https://envision-connect.com/about-us/</loc></url></urlset>'''
    assert sitemap_urls(xml, "url") == ["https://envision-connect.com/about-us/"]


def test_sitemap_rejects_cross_origin_entry():
    xml = b'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://evil.test/</loc></url></urlset>'
    with pytest.raises(ValueError):
        sitemap_urls(xml, "url")


def test_redirect_does_not_contact_another_origin():
    handler = SameOriginRedirect()
    req = urllib.request.Request("https://envision-connect.com/about-us/")
    with pytest.raises(ValueError):
        handler.redirect_request(req, None, 302, "Found", {}, "https://evil.test/")


def test_redirect_chain_obeys_the_same_request_start_limit(monkeypatch):
    clock = [10.0]
    monkeypatch.setattr(audit_public.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(audit_public.time, "sleep", lambda delay: clock.__setitem__(0, clock[0] + delay))
    client = Client(interval=0.5)
    client.throttle()
    starts = [clock[0]]
    handler = SameOriginRedirect(client.throttle)
    req = urllib.request.Request("https://envision-connect.com/cart/")
    for path in ("/my-account/", "/"):
        req = handler.redirect_request(req, None, 302, "Found", {}, "https://envision-connect.com" + path)
        starts.append(clock[0])
    assert starts == [10.0, 10.5, 11.0]


def test_flags_template_code_that_is_rendered_as_text():
    result = inspect_html('<title>Quote</title><main><h1>Quote</h1>${ parent.decodeEntities(`Name`) }</main>')
    assert "template_or_stylesheet_code_in_page_content" in result["failures"]


def test_does_not_flag_normal_script_or_style_contents():
    result = inspect_html('''<title>Contact</title><main><h1>Contact</h1>
        <script>parent.decodeEntities("Name")</script>
        <style>.ec-section-one { display:block }</style><p>Contact us</p></main>''')
    assert result["failures"] == []
    assert result["warnings"] == []


def test_marks_missing_landmark_as_warning():
    result = inspect_html('<title>Contact</title><h1>Contact</h1>')
    assert result["warnings"] == ["main_landmark_count:0"]


def test_application_error_fails_even_with_http_200():
    result = inspect_html('<title>Error</title><main><h1>Error</h1>There has been a critical error on this website.</main>')
    assert "application_error" in result["failures"]


def test_concurrent_workers_share_one_request_start_budget(monkeypatch):
    clock, starts = [10.0], []
    monkeypatch.setattr(audit_public.time, "monotonic", lambda: clock[0])
    def advance(delay):
        clock[0] += delay
        starts.append(clock[0])
    monkeypatch.setattr(audit_public.time, "sleep", advance)
    client = Client()
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda _: client.throttle(), range(12)))
    assert starts == [10.0 + 0.5 * i for i in range(12)]


def test_parallel_reads_have_separate_openers_and_complete(monkeypatch):
    barrier = threading.Barrier(4)
    openers = []
    class Response:
        status = 200
        headers = SimpleNamespace(get_content_charset=lambda: "utf-8")
        def __init__(self, url): self.url = url
        def geturl(self): return self.url
        def read(self, _): return b'<title>QA</title><main><h1>QA</h1></main>'
        def __enter__(self): return self
        def __exit__(self, *_): pass
    class Opener:
        def open(self, request, timeout):
            barrier.wait(timeout=3)
            return Response(request.full_url)
    def build(_):
        opener = Opener()
        openers.append(opener)
        return opener
    monkeypatch.setattr(audit_public.urllib.request, "build_opener", build)
    urls = [f'https://envision-connect.com/p{i}/' for i in range(4)]
    rows = list(audit_public.scan_pending(Client(interval=0), urls, 4))
    assert {row['url'] for row in rows} == set(urls)
    assert len(openers) == 4
    assert all(not row['failures'] for row in rows)


@pytest.mark.parametrize('invalid', ['foreign', 'duplicate', 'truncated', 'bad_url_type'])
def test_resume_rejects_ambiguous_or_out_of_scope_evidence(tmp_path, invalid):
    url = 'https://envision-connect.com/about-us/'
    row = dict(url=url, checked_at='2026-10-26T00:00:00Z', failures=[], warnings=[],
               http_status=200, final_url=url, title='About')
    if invalid == 'foreign': row['url'] = 'https://evil.test/'
    if invalid == 'bad_url_type': row['url'] = []
    text = json.dumps(row) + '\n'
    if invalid == 'duplicate': text += text
    if invalid == 'truncated': text += '{'
    path = tmp_path / 'results.jsonl'
    path.write_text(text, encoding='utf-8')
    with pytest.raises(ValueError): audit_public.load_resume(path, [url])


def test_resume_preserves_prior_timestamp_and_findings(tmp_path):
    row = dict(url='https://envision-connect.com/about-us/', checked_at='2026-10-26T00:00:00Z', failures=['old-finding'], warnings=[])
    path = tmp_path / 'results.jsonl'
    path.write_text(json.dumps(row) + '\n', encoding='utf-8')
    assert audit_public.load_resume(path, [row['url']]) == [row]


@pytest.mark.parametrize('missing', ['http_status', 'final_url', 'title', 'invalid_timestamp'])
def test_resume_cannot_turn_incomplete_evidence_into_a_pass(tmp_path, missing):
    url = 'https://envision-connect.com/about-us/'
    row = dict(url=url, checked_at='2026-10-26T00:00:00Z', failures=[], warnings=[],
               http_status=200, final_url=url, title='About')
    if missing == 'invalid_timestamp': row['checked_at'] = 'old'
    else: row.pop(missing)
    path = tmp_path / 'results.jsonl'
    path.write_text(json.dumps(row), encoding='utf-8')
    with pytest.raises(ValueError): audit_public.load_resume(path, [url])


def test_resuming_rechecks_findings_without_altering_prior_evidence(tmp_path, monkeypatch):
    url = 'https://envision-connect.com/about-us/'
    old = dict(url=url, checked_at='2026-01-01T00:00:00Z', failures=['old-finding'], warnings=[])
    path = tmp_path / 'prior.jsonl'
    original = json.dumps(old) + '\n'
    path.write_text(original, encoding='utf-8')
    monkeypatch.setattr(audit_public, 'discover', lambda *_: [url])
    class FakeClient:
        def get(self, requested):
            return requested, b'<title>About</title><main><h1>About</h1></main>', 'utf-8', 200
    monkeypatch.setattr(audit_public, 'Client', FakeClient)
    output = tmp_path / 'new'
    assert audit_public.main(['--scope', 'all', '--resume-from', str(path), '--output', str(output)]) == 0
    assert path.read_text(encoding='utf-8') == original
    new = json.loads((output / 'results.jsonl').read_text())
    assert new['checked_at'] != old['checked_at'] and new['failures'] == []
    summary = json.loads((output / 'summary.json').read_text())
    assert summary['resumed'] == 0 and summary['rechecked_prior_findings'] == 1
