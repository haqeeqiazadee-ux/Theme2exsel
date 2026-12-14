"""R27 (founder 2026-12-02): the Amazon-photo permission is standing, recorded with his words; identity is the caller's job."""
import importlib
import json
import pathlib
import sys

PUB = pathlib.Path(__file__).resolve().parents[2] / "roadmap/phase2/amazon_own/prototype/publish"
sys.path.insert(0, str(PUB))


def load(monkeypatch=None, standing=None):
    pe = importlib.import_module("publish_envision_batch")
    if standing is not None:
        pe.STANDING_AMAZON_IMAGES = standing
    return pe


def test_standing_file_carries_the_founders_words_and_allows_it():
    data = json.loads((PUB / "standing_permissions/allow_amazon_images.json").read_text(encoding="utf-8"))
    assert data["permission"] == "standing"
    assert "extended to these 56" in data["founder_words_2026-12-02"]
    assert load().amazon_images_allowed() is True


def test_missing_or_empty_standing_file_is_not_a_permission(tmp_path):
    pe = load()
    real = pe.STANDING_AMAZON_IMAGES
    try:
        pe.STANDING_AMAZON_IMAGES = tmp_path / "none.json"
        assert pe.amazon_images_allowed(tmp_path) is False
        empty = tmp_path / "empty.json"
        empty.write_text(json.dumps({"permission": "standing"}), encoding="utf-8")
        pe.STANDING_AMAZON_IMAGES = empty
        assert pe.amazon_images_allowed(tmp_path) is False
        (tmp_path / "allow_amazon_images.json").write_text("{}", encoding="utf-8")
        assert pe.amazon_images_allowed(tmp_path) is True      # the old per-batch marker still works
    finally:
        pe.STANDING_AMAZON_IMAGES = real


def test_attach_list_refuses_non_amazon_urls_and_bad_entries(tmp_path):
    ai = importlib.import_module("attach_existing_images")
    f = tmp_path / "l.json"
    f.write_text(json.dumps([{"id": 1, "urls": ["https://example.com/a.jpg"]}]), encoding="utf-8")
    try:
        ai.load_list(f)
        raise AssertionError("should have refused")
    except SystemExit as e:
        assert "Amazon image CDN" in str(e)
    f.write_text(json.dumps([{"id": "x", "urls": []}]), encoding="utf-8")
    try:
        ai.load_list(f)
        raise AssertionError("should have refused")
    except SystemExit:
        pass
    f.write_text(json.dumps([{"id": 5, "title": "t", "urls": ["https://m.media-amazon.com/images/I/abc.jpg"]}]), encoding="utf-8")
    assert ai.load_list(f)[0]["id"] == 5


def test_build_refuses_without_standing_permission(tmp_path):
    pe = load()
    ai = importlib.import_module("attach_existing_images")
    real = pe.STANDING_AMAZON_IMAGES
    try:
        pe.STANDING_AMAZON_IMAGES = tmp_path / "none.json"
        try:
            ai.build([{"id": 1, "urls": ["https://m.media-amazon.com/images/I/abc.jpg"]}], tmp_path / "w")
            raise AssertionError("should have refused")
        except SystemExit as e:
            assert "standing" in str(e)
    finally:
        pe.STANDING_AMAZON_IMAGES = real
