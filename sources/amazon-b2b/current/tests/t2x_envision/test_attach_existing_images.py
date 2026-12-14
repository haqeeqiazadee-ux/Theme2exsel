"""attach_existing_images: build never deletes, apply journals first and stops on 429, undo is list-scoped and run-owned."""
import importlib
import json
import pathlib
import sys

import pytest

PUB = pathlib.Path(__file__).resolve().parents[2] / "roadmap/phase2/amazon_own/prototype/publish"
sys.path.insert(0, str(PUB))
aei = importlib.import_module("attach_existing_images")


class Resp:
    def __init__(self, code=200, data=None):
        self.status_code, self._d = code, data or {}

    def json(self):
        return self._d


class Store:
    """Fake WooCommerce REST: products {id: {status, images:[{id}]}}; records every call."""

    def __init__(self, products, fail_on=None):
        self.p, self.calls, self.fail_on = products, [], fail_on

    def request(self, method, url, timeout=0, params=None, json=None):
        pid = int(url.rsplit("/", 1)[1])
        self.calls.append((method, pid))
        if self.fail_on and (method, pid) == self.fail_on:
            return Resp(429)
        if method == "GET":
            return Resp(200, {"id": pid, **self.p[pid]})
        self.p[pid]["images"] = [{"id": i["id"]} for i in json["images"]] if json["images"] else []
        return Resp(200, {"id": pid})


class Chan:
    def recv_exit_status(self):
        return 0


class Out:
    def __init__(self, text):
        self.text, self.channel = text, Chan()

    def read(self):
        return self.text.encode()


class Client:
    def __init__(self):
        self.cmds, self.n = [], 900

    def open_sftp(self):
        c = self

        class S:
            def put(self, a, b):
                c.cmds.append(("put", b))
        return S()

    def exec_command(self, cmd, timeout=0):
        self.cmds.append(("cmd", cmd))
        if "media import" in cmd:
            self.n += 1
            return None, Out(str(self.n)), None
        return None, Out(""), None

    def close(self):
        pass


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(aei.time, "sleep", lambda s: sleeps.append(s))
    sleeps.clear()


sleeps: list = []


def make_work(tmp_path, pid=11, files=("img-01-1600.jpg", "img-02-1600.jpg")):
    d = tmp_path / str(pid)
    d.mkdir(parents=True)
    for f in files:
        (d / f).write_bytes(b"x")
    (tmp_path / "build.json").write_text(json.dumps({str(pid): {"files": list(files)}}), encoding="utf-8")
    return tmp_path


def test_build_refuses_a_work_dir_that_already_holds_files_and_deletes_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(aei.pe, "amazon_images_allowed", lambda *a, **k: True)
    work = make_work(tmp_path)
    before = sorted(p.name for p in work.rglob("*"))
    with pytest.raises(SystemExit):
        aei.build([{"id": 11, "urls": ["https://m.media-amazon.com/images/I/x.jpg"]}], work)
    assert sorted(p.name for p in work.rglob("*")) == before


def test_apply_journals_before_write_paces_and_attaches(tmp_path):
    work = make_work(tmp_path)
    store, client = Store({11: {"status": "publish", "images": []}}), Client()
    out = aei.apply([{"id": 11, "title": "T", "urls": ["u"]}], work, env=(store, "http://x/api", client))
    assert out["attached"] == 1 and out["failed"] == []
    rows = [json.loads(x) for x in (work / "journal.jsonl").read_text().splitlines()]
    assert rows[0]["before_images"] == [] and "attached" not in rows[0]      # intent first
    assert rows[-1]["attached"] == [901, 902] and rows[-1]["verified"] is True
    assert store.p[11]["images"] == [{"id": 901}, {"id": 902}]
    assert sleeps and all(s == aei.PACE_S for s in sleeps) and len(sleeps) == 3   # GET, PUT, readback GET


def test_apply_skips_a_product_that_already_has_an_image(tmp_path):
    work = make_work(tmp_path)
    store = Store({11: {"status": "publish", "images": [{"id": 5}]}})
    out = aei.apply([{"id": 11, "title": "T", "urls": ["u"]}], work, env=(store, "http://x/api", Client()))
    assert out["attached"] == 0 and out["skipped"] == [[11, "already has an image"]]
    assert [c for c in store.calls if c[0] == "PUT"] == []


def test_apply_stops_on_429(tmp_path):
    work = make_work(tmp_path)
    store = Store({11: {"status": "publish", "images": []}}, fail_on=("GET", 11))
    with pytest.raises(SystemExit, match="STOP 429"):
        aei.apply([{"id": 11, "title": "T", "urls": ["u"]}], work, env=(store, "http://x/api", Client()))


def test_apply_refuses_a_tampered_manifest_name_before_any_shell_command(tmp_path):
    work = make_work(tmp_path, files=("img-01-1600.jpg",))
    (work / "build.json").write_text(json.dumps({"11": {"files": ["x; rm -rf ~ #.jpg"]}}), encoding="utf-8")
    client = Client()
    with pytest.raises(SystemExit, match="refusing manifest"):
        aei.apply([{"id": 11, "title": "T", "urls": ["u"]}], work, env=(Store({11: {"status": "publish", "images": []}}), "http://x/api", client))
    assert [c for c in client.cmds if c[0] == "cmd"] == []


def test_apply_quotes_the_title_in_the_remote_command(tmp_path):
    work = make_work(tmp_path, files=("img-01-1600.jpg",))
    client = Client()
    aei.apply([{"id": 11, "title": "a'; touch /tmp/pwn; '", "urls": ["u"]}], work,
              env=(Store({11: {"status": "publish", "images": []}}), "http://x/api", client))
    cmd = next(c[1] for c in client.cmds if c[0] == "cmd" and "media import" in c[1])
    assert "--title='a'\"'\"'; touch /tmp/pwn; '\"'\"''" in cmd


def attached_state(tmp_path):
    work = make_work(tmp_path)
    store = Store({11: {"status": "publish", "images": []}, 12: {"status": "publish", "images": [{"id": 7}]}})
    aei.apply([{"id": 11, "title": "T", "urls": ["u"]}], work, env=(store, "http://x/api", Client()))
    return work, store


def test_undo_detaches_only_this_runs_attachments_and_journals_first(tmp_path):
    work, store = attached_state(tmp_path)
    store.calls.clear()
    out = aei.undo([{"id": 11, "urls": ["u"]}], work, env=(store, "http://x/api"))
    assert out["detached"] == 1 and store.p[11]["images"] == []
    rows = [json.loads(x) for x in (work / "journal.jsonl").read_text().splitlines()]
    assert rows[-2]["undo_before_images"] == [901, 902] and rows[-1]["undone"] is True


def test_undo_leaves_a_product_alone_when_its_images_changed_since(tmp_path):
    work, store = attached_state(tmp_path)
    store.p[11]["images"].append({"id": 4242})            # someone added a photo afterwards
    out = aei.undo([{"id": 11, "urls": ["u"]}], work, env=(store, "http://x/api"))
    assert out["detached"] == 0 and out["left_alone"][0][0] == 11
    assert [i["id"] for i in store.p[11]["images"]] == [901, 902, 4242]


def test_undo_never_touches_a_product_outside_the_callers_list(tmp_path):
    work, store = attached_state(tmp_path)
    out = aei.undo([{"id": 99, "urls": ["u"]}], work, env=(store, "http://x/api"))
    assert out["of"] == 0 and store.p[11]["images"] == [{"id": 901}, {"id": 902}]
    assert [c for c in store.calls if c[0] == "PUT" and c[1] != 11] == []


def test_attachment_is_journaled_before_a_failing_readback_so_undo_still_finds_it(tmp_path):
    work = make_work(tmp_path)
    store = Store({11: {"status": "publish", "images": []}})
    orig = store.request
    state = {"gets": 0}

    def flaky(method, url, timeout=0, params=None, json=None):
        if method == "GET":
            state["gets"] += 1
            if state["gets"] == 2:                      # the readback after the PUT
                return Resp(503)
        return orig(method, url, timeout=timeout, params=params, json=json)
    store.request = flaky
    with pytest.raises(SystemExit, match="STOP 503"):
        aei.apply([{"id": 11, "title": "T", "urls": ["u"]}], work, env=(store, "http://x/api", Client()))
    assert store.p[11]["images"] == [{"id": 901}, {"id": 902}]
    store.request = orig
    out = aei.undo([{"id": 11, "urls": ["u"]}], work, env=(store, "http://x/api"))
    assert out["detached"] == 1 and store.p[11]["images"] == []


def test_readback_compares_ids_not_just_counts(tmp_path):
    work = make_work(tmp_path, files=("img-01-1600.jpg",))
    store = Store({11: {"status": "publish", "images": []}})
    orig = store.request

    def swap(method, url, timeout=0, params=None, json=None):
        r = orig(method, url, timeout=timeout, params=params, json=json)
        if method == "PUT":
            store.p[11]["images"] = [{"id": 4242}]           # something else ends up on the product
        return r
    store.request = swap
    out = aei.apply([{"id": 11, "title": "T", "urls": ["u"]}], work, env=(store, "http://x/api", Client()))
    assert out["attached"] == 0 and out["failed"] == [[11, "readback mismatch"]]
