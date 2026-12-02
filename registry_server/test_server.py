"""Registry server: sync from git, versions, on-demand builds, cache, access control."""
from __future__ import annotations

import gzip
import io
import json
import os
import subprocess
import threading
import time
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from registry_server import sources
from registry_server.app import create_app
from registry_server.sources import BuildError
from tools import sync as sync_cli

TOKEN = "s3cret"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


class Upstream:
    """A git repository standing in for the one on GitHub."""

    def __init__(self, path: Path):
        self.path = path
        path.mkdir()
        self.git("init", "-q", "-b", "main")
        self.write({"pyproject.toml": "[project]\n", "uv.lock": "", "tools/build.py": "",
                    "models/demo/model.py": "demo v1", "models/other/model.py": "other v1",
                    "models/notes/README.md": "not a model"})
        self.first = self.commit("first")

    def git(self, *args: str) -> str:
        return subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
            cwd=self.path, check=True, capture_output=True, text=True).stdout.strip()

    def write(self, files: dict[str, str]) -> None:
        for rel, text in files.items():
            (self.path / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.path / rel).write_text(text)

    def commit(self, message: str, files: dict[str, str] | None = None, date: str = "") -> str:
        self.write(files or {})
        self.git("add", "-A")
        date = date or "2026-01-01T10:00:00Z"
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
                        "commit", "-q", "--allow-empty", "-m", message],
                       cwd=self.path, check=True, capture_output=True,
                       env={"GIT_COMMITTER_DATE": date, "GIT_AUTHOR_DATE": date,
                            "PATH": os.environ["PATH"]})
        return self.git("rev-parse", "HEAD")


class FakeBuilder:
    """Stands in for `python -m tools.build` in the toolchain: exports the model's source."""

    def __init__(self):
        self.calls: list[str] = []
        self.gate = threading.Event()
        self.gate.set()

    def __call__(self, src: Path, model: str, out: Path) -> str:
        self.gate.wait(10)
        text = (src / "models" / model / "model.py").read_text()
        self.calls.append(f"{model}:{text}")
        if "broken" in text:
            raise BuildError("Traceback: boom")
        d, r = out / "exports" / model, out / "renders" / model
        for sub in (d / "sketches", d / "viewer", r):
            sub.mkdir(parents=True)
        part = "a b;c" if "badname" in text else "bracket"
        manifest = {
            part: {"stl": "bracket.stl", "step": "bracket.step", "bbox_mm": [1, 2, 3],
                   "volume_cm3": 1.0},
            "sketch:drill": {"svg": "sketches/drill.svg", "dxf": "sketches/drill.dxf",
                             "bbox_mm": [1, 2], "area_cm2": 0.02},
        }
        (d / "manifest.json").write_text(json.dumps(manifest))
        (d / "bracket.stl").write_text(text)
        (d / "bracket.step").write_text("ISO-10303-21;")
        (d / "sketches/drill.svg").write_text("<svg/>")
        (d / "sketches/drill.dxf").write_text("0")
        (d / "viewer/bracket.json").write_text("{}")
        (d / "viewer/assembly.json").write_text("{}")
        (d / "buildtree.json").write_text('{"format": 1}')
        if "nosteps" in text:
            return "exported"
        with zipfile.ZipFile(d / "steps.zip", "w") as z:
            z.writestr("4.json.gz", gzip.compress(b'{"step": 4}'))
            z.writestr("6.json.gz", b"not gzip at all")
            z.writestr("index.json", '{"format": 1, "steps": [4], "boxes": {}}')
        (r / f"{model}_iso.png").write_bytes(b"\x89PNG")
        return "exported"


@pytest.fixture(autouse=True)
def no_import_at_startup(monkeypatch):
    monkeypatch.setenv("REGISTRY_IMPORT", "0")


@pytest.fixture
def up(tmp_path):
    return Upstream(tmp_path / "upstream")


@pytest.fixture
def builder():
    return FakeBuilder()


@pytest.fixture
def data(tmp_path):
    return tmp_path / "data"


@pytest.fixture
def client(data, up, builder):
    return TestClient(create_app(data, token=TOKEN, repo_url=str(up.path), builder=builder))


def sync(client, up, commit=None, headers=AUTH, **body):
    body = {"repo": str(up.path), "commit": commit or up.first, "branch": "main"} | body
    return client.post("/api/sync", json=body, headers=headers)


def stl(client, ver, model="demo"):
    return client.get(f"/files/{model}/{ver}/bracket.stl")


def test_sync_requires_token(client, up):
    assert sync(client, up, headers={}).status_code == 401
    assert sync(client, up, headers={"Authorization": "Bearer nope"}).status_code == 401
    assert client.delete(f"/api/models/demo/versions/{up.first}").status_code == 401
    assert client.get("/api/models").json()["models"] == []


def test_writes_disabled_without_configured_token(data, up, builder):
    c = TestClient(create_app(data, token="", repo_url=str(up.path), builder=builder))
    assert sync(c, up, headers={"Authorization": "Bearer "}).status_code == 503


def test_sync_registers_models_without_building(client, up, builder):
    r = sync(client, up, pr=None, run_url="https://github.com/me/repo/actions/runs/1")
    assert r.status_code == 200, r.text
    # first sync of a branch: every model of the commit (a directory with model.py) is new
    assert r.json() == {"commit": up.first, "models": ["demo", "other"], "unchanged": [],
                        "url": f"/?commit={up.first}"}
    assert builder.calls == []

    models = client.get("/api/models").json()["models"]
    assert [m["name"] for m in models] == ["demo", "other"]
    v = models[0]["latest"]
    assert v["commit"] == up.first and v["ref"] == "main" and v["message"] == "first"
    assert v["status"] == "pending" and v["parts"] == [] and v["thumbnail"] is None
    assert v["committed_at"].startswith("2026-01-01T10:00:00")
    assert builder.calls == []      # listing never builds


def test_viewing_a_version_builds_it_once(client, up, builder):
    sync(client, up, models=["demo"])
    builder.gate.clear()
    v = client.get("/api/models/demo/versions/latest").json()
    assert v["status"] == "building" and v["files"] == []
    assert client.get("/api/models/demo").json()["versions"][0]["status"] == "building"
    builder.gate.set()
    for _ in range(100):
        v = client.get(f"/api/models/demo/versions/{up.first}").json()
        if v["status"] != "building":
            break
        time.sleep(0.05)
    assert v["status"] == "ready" and v["log"] == "exported" and v["built_at"]
    assert v["scenes"] == ["assembly", "bracket"]  # assembly first
    assert {"path": "bracket.stl", "size": 7} in v["files"]
    assert v["parts"] == {"bracket": {"stl": "bracket.stl", "step": "bracket.step",
                                      "bbox_mm": [1.0, 2.0, 3.0], "volume_cm3": 1.0}}
    assert v["sketches"]["drill"]["dxf"] == "sketches/drill.dxf"
    assert v["thumbnail"] == "renders/demo_iso.png"
    assert client.get("/api/models").json()["models"][0]["latest"]["parts"] == ["bracket"]
    assert builder.calls == ["demo:demo v1"]


def test_download_builds_and_serves_from_cache(client, up, builder, data):
    sync(client, up, models=["demo"])
    f = stl(client, up.first)       # no page view before: the download itself builds
    assert f.status_code == 200 and f.content == b"demo v1"
    assert f.headers["cache-control"] == "no-cache"
    assert f.headers["x-content-type-options"] == "nosniff"
    assert f.headers["content-security-policy"] == "sandbox"
    assert f.headers["etag"] and f.headers["access-control-allow-origin"] == "*"
    assert client.head(f"/files/demo/{up.first}/bracket.stl").status_code == 200
    d = client.get(f"/files/demo/{up.first}/bracket.stl?download=1")
    assert 'filename="demo-bracket.stl"' in d.headers["content-disposition"]
    assert client.get(f"/files/demo/{up.first}/sketches/drill.dxf").status_code == 200
    assert client.get(f"/files/demo/{up.first}/renders/demo_iso.png").status_code == 200
    assert client.get(f"/files/demo/{up.first}/nope.stl").status_code == 404

    z = zipfile.ZipFile(io.BytesIO(client.get(f"/files/demo/{up.first}.zip").content))
    names = set(z.namelist())
    assert {"demo/bracket.stl", "demo/bracket.step", "demo/sketches/drill.dxf"} <= names
    assert not any(n.startswith("demo/viewer/") for n in names)  # viewer data is not a deliverable
    assert "demo/buildtree.json" not in names                    # nor is the build tree
    assert client.get(f"/files/demo/{up.first}/buildtree.json").json() == {"format": 1}
    assert "demo/steps.zip" not in names                         # nor are the step scenes
    step = client.get(f"/files/demo/{up.first}/steps/4.json")    # one member of steps.zip
    assert step.json() == {"step": 4}
    assert step.headers["content-type"] == "application/json"
    assert step.headers["content-security-policy"] == "sandbox"
    assert step.headers["content-encoding"] == "gzip"            # as stored in the archive
    plain = client.get(f"/files/demo/{up.first}/steps/4.json", headers={"Accept-Encoding": "identity"})
    assert plain.content == b'{"step": 4}' and "content-encoding" not in plain.headers
    assert client.head(f"/files/demo/{up.first}/steps/4.json").status_code == 200
    index = client.get(f"/files/demo/{up.first}/steps/index.json")
    assert index.json() == {"format": 1, "steps": [4], "boxes": {}}
    assert client.head(f"/files/demo/{up.first}/steps/index.json").status_code == 200
    # a build's scenes never change: a client that has one is told so instead of sent it again
    for path in ("steps/4.json", "steps/index.json"):
        first = client.get(f"/files/demo/{up.first}/{path}")
        again = client.get(f"/files/demo/{up.first}/{path}", headers={"If-None-Match": first.headers["etag"]})
        assert again.status_code == 304 and not again.content and again.headers["etag"] == first.headers["etag"]
        other = client.get(f"/files/demo/{up.first}/{path}", headers={"If-None-Match": '"something-else"'})
        assert other.status_code == 200
    refused = client.get(f"/files/demo/{up.first}/steps/4.json", headers={"Accept-Encoding": "gzip;q=0, br"})
    assert refused.content == b'{"step": 4}' and "content-encoding" not in refused.headers
    # a damaged member is "no scene", not a server error
    broken = client.get(f"/files/demo/{up.first}/steps/6.json", headers={"Accept-Encoding": "identity"})
    assert broken.status_code == 404
    for missing in ("5", "nope", "-1", "../4"):
        assert client.get(f"/files/demo/{up.first}/steps/{missing}.json").status_code in (404, 422)
    assert builder.calls == ["demo:demo v1"]        # one build served all of the above
    assert not list((data / "cache" / "tmp").iterdir())


def test_cache_survives_restart_and_can_be_dropped(client, up, builder, data):
    import shutil

    sync(client, up, models=["demo"])
    assert stl(client, "latest").content == b"demo v1"
    again = TestClient(create_app(data, token=TOKEN, repo_url=str(up.path), builder=builder))
    assert stl(again, "latest").content == b"demo v1"
    assert len(builder.calls) == 1
    shutil.rmtree(data / "cache")   # the cache is disposable: rebuilt from the snapshot
    third = TestClient(create_app(data, token=TOKEN, repo_url=str(up.path), builder=builder))
    assert stl(third, "latest").content == b"demo v1"
    assert len(builder.calls) == 2


def test_only_affected_models_get_a_version(client, up, builder):
    sync(client, up)
    second = up.commit("demo: change", {"models/demo/model.py": "demo v2"},
                       date="2026-02-01T10:00:00Z")
    # CI names the affected models ...
    r = sync(client, up, second, models=["demo"]).json()
    assert r["models"] == ["demo"] and r["unchanged"] == ["other"]
    assert r["url"] == f"/m/demo/{second}"
    assert client.get("/api/models/demo").json()["latest"] == second
    assert client.get("/api/models/other").json()["latest"] == up.first
    assert len(client.get("/api/models/other").json()["versions"]) == 1
    assert stl(client, "latest").content == b"demo v2"
    assert stl(client, up.first).content == b"demo v1"     # the old snapshot still builds

    # ... and when it does not, the registry finds them by comparing sources
    third = up.commit("other: change", {"models/other/model.py": "other v2", "README.md": "x"},
                      date="2026-03-01T10:00:00Z")
    r = sync(client, up, third).json()
    assert r["models"] == ["other"] and r["unchanged"] == ["demo"]
    assert sync(client, up, third).json()["models"] == []  # nothing new: nothing changes
    by_commit = client.get("/api/models", params={"commit": third}).json()["models"]
    assert [m["name"] for m in by_commit] == ["other"]

    assert sync(client, up, third, models=["gone"]).status_code == 422
    assert sync(client, up, third, models=["notes"]).status_code == 422    # no model.py


def test_commits_with_the_same_sources_share_a_build(client, up, builder):
    sync(client, up, models=["demo"])
    assert stl(client, up.first).content == b"demo v1"
    docs = up.commit("docs", {"README.md": "hello"}, date="2026-02-01T10:00:00Z")
    sync(client, up, docs, models=["demo"], branch=None, tag="v1.0.0")
    assert stl(client, "v1.0.0").content == b"demo v1"
    assert client.get(f"/api/models/demo/versions/{docs}").json()["status"] == "ready"
    assert len(builder.calls) == 1


def test_versions_latest_prefix_and_tag(client, up):
    a = up.first
    sync(client, up, a)
    up.git("checkout", "-q", "-b", "model/demo-change")
    b = up.commit("demo: B", {"models/demo/model.py": "B"}, date="2026-03-01T10:00:00Z")
    sync(client, up, b, branch="model/demo-change", pr=7, models=["demo"])
    up.git("checkout", "-q", "main")
    c = up.commit("demo: C", {"models/demo/model.py": "C"}, date="2026-02-01T10:00:00Z")
    sync(client, up, c, models=["demo"])

    lst = client.get("/api/models/demo").json()
    assert [v["commit"] for v in lst["versions"]] == [b, c, a]     # by commit date
    # a PR build never becomes "latest" while a default-branch build exists
    assert lst["latest"] == c and stl(client, "latest").content == b"C"
    assert client.get(f"/api/models/demo/versions/{b}").json()["pr"] == 7

    sync(client, up, b, branch="model/demo-change", pr=7, models=["demo"])
    assert len(client.get("/api/models/demo").json()["versions"]) == 3     # re-sync: no new one
    assert stl(client, b[:7]).content == b"B"                              # sha prefix
    assert stl(client, "abcdef0").status_code == 404
    assert client.get("/api/models/demo/versions/zzz").status_code == 404
    # CI re-run of the older commit: synced last, still not the latest
    sync(client, up, a, models=["demo"])
    assert client.get("/api/models/demo").json()["latest"] == c


def test_tag_survives_resync_and_can_move(client, up):
    a = up.first
    sync(client, up, a, branch=None, tag="v1.0.0", models=["demo"])
    sync(client, up, a, models=["demo"])                           # branch build re-run
    assert stl(client, "v1.0.0").content == b"demo v1"
    b = up.commit("B", {"models/demo/model.py": "B"})
    sync(client, up, b, branch=None, tag="v1.0.0", models=["demo"])    # tag re-pushed elsewhere
    assert stl(client, "v1.0.0").content == b"B"
    assert client.get(f"/api/models/demo/versions/{a}").json()["tag"] is None
    assert client.get("/files/demo/v1.0.0.zip").status_code == 200


def test_version_without_step_scenes(client, up):
    plain = up.commit("demo: nosteps", {"models/demo/model.py": "nosteps"})
    sync(client, up, plain, models=["demo"])
    assert stl(client, plain).status_code == 200
    assert client.get(f"/files/demo/{plain}/steps/index.json").status_code == 404
    assert client.get(f"/files/demo/{plain}/steps/4.json").status_code == 404
    assert "steps.zip" not in {f["path"] for f in client.get(f"/api/models/demo/versions/{plain}").json()["files"]}


def test_failed_build_is_reported_cached_and_retried(client, up, builder, monkeypatch):
    bad = up.commit("demo: broken", {"models/demo/model.py": "broken"})
    sync(client, up, bad, models=["demo"])
    r = stl(client, bad)
    assert r.status_code == 500 and "build" in r.json()["detail"]
    assert client.get(f"/files/demo/{bad}.zip").status_code == 500
    v = client.get(f"/api/models/demo/versions/{bad}").json()
    assert v["status"] == "failed" and "boom" in v["log"] and v["files"] == []
    assert len(builder.calls) == 1          # the failure is cached, not retried per request
    monkeypatch.setattr(sources, "RETRY_FAILED_AFTER", -1)      # ... but again after a while
    stl(client, bad)
    assert len(builder.calls) == 2
    monkeypatch.setattr(sources, "RETRY_FAILED_AFTER", 600)
    sync(client, up, bad, models=["demo"])  # CI re-run
    stl(client, bad)
    assert len(builder.calls) == 3


def test_build_output_names_cannot_carry_shell(client, up):
    bad = up.commit("demo: badname", {"models/demo/model.py": "badname"})
    sync(client, up, bad, models=["demo"])
    assert stl(client, bad).status_code == 500
    assert "bad part / sketch name" in client.get(f"/api/models/demo/versions/{bad}").json()["log"]


def test_tracks_one_repository(client, up, tmp_path, data, builder):
    other = Upstream(tmp_path / "elsewhere")
    assert sync(client, other).status_code == 409
    # without REGISTRY_REPO the first synced repository is the one, and it must be https
    free = TestClient(create_app(tmp_path / "d2", token=TOKEN, builder=builder))
    r = sync(free, up)
    assert r.status_code == 422 and "https" in r.json()["detail"]
    assert not (tmp_path / "d2" / "repo.git").exists()
    r = sync(client, up, commit="0" * 40)
    assert r.status_code == 422 and "cannot get" in r.json()["detail"]
    assert client.get("/api/models").json()["models"] == []


def test_sync_request_is_validated(client, up):
    assert sync(client, up, commit="abc1234").status_code == 422
    assert sync(client, up, pr="not-a-number").status_code == 422
    assert sync(client, up, bogus="x").status_code == 422
    assert sync(client, up, run_url="javascript:alert(1)").status_code == 422
    assert sync(client, up, run_url="http://insecure.example/run").status_code == 422
    assert sync(client, up, tag="v1; rm -rf").status_code == 422
    assert sync(client, up, models=["../etc"]).status_code == 422
    assert sync(client, up, models=["Bad-Name"]).status_code == 422
    assert client.get("/api/models").json()["models"] == []


def test_api_is_typed(client):
    """Every JSON endpoint declares its response model."""
    spec = client.get("/api/openapi.json").json()
    for path, ops in spec["paths"].items():
        for method, op in ops.items():
            if path.startswith("/api/") or path == "/healthz":
                schema = op["responses"]["200"]["content"]["application/json"]["schema"]
                assert "$ref" in schema, f"{method} {path} has no response model"
    post = spec["paths"]["/api/sync"]["post"]
    assert post["security"]
    body = spec["components"]["schemas"]["SyncRequest"]
    assert set(body["required"]) == {"repo", "commit"}
    assert set(body["properties"]) >= {"branch", "pr", "tag", "models", "run_url"}


def test_delete_version(client, up):
    sync(client, up, models=["demo"])
    assert client.delete(f"/api/models/demo/versions/{up.first}", headers=AUTH).status_code == 200
    assert client.get("/api/models/demo").status_code == 404
    assert client.get("/api/models").json()["models"] == []


def test_file_path_cannot_escape_version(client, up, data):
    sync(client, up, models=["demo"])
    (data / "secret.txt").write_text("x")
    assert client.get(f"/files/demo/{up.first}/%2e%2e/build.json").status_code == 404
    assert client.get(f"/files/demo/{up.first}/..%2f..%2f..%2f..%2f..%2fsecret.txt").status_code == 404
    assert client.get(f"/files/demo/{up.first}/%00").status_code == 404
    assert client.get(f"/files/demo/{up.first}/" + "a" * 5000).status_code == 404


def test_corrupt_data_does_not_500(client, up, data):
    sync(client, up, models=["demo"])
    b = up.commit("B", {"models/demo/model.py": "B"})
    sync(client, up, b, models=["demo"])
    (data / "models" / "demo" / b / "meta.json").write_text("{ truncated")
    listed = client.get("/api/models/demo")
    assert listed.status_code == 200
    assert [v["commit"] for v in listed.json()["versions"]] == [up.first]
    assert client.get("/api/models").status_code == 200


def test_versions_uploaded_to_the_old_registry_are_built_from_source(data, up, builder):
    """meta.json written by the upload-based registry: kept, its uploaded files dropped."""
    v = data / "models" / "demo" / up.first
    (v / "files").mkdir(parents=True)
    (v / "files" / "bracket.stl").write_text("uploaded")
    (v / "bundle.zip").write_text("zip")
    (v / "meta.json").write_text(json.dumps({
        "model": "demo", "commit": up.first, "ref": "main", "repo": "me/repo",
        "uploaded_at": "2026-11-30T17:00:00Z", "parts": {}, "sketches": {}, "scenes": [],
        "files": [{"path": "bracket.stl", "size": 8}]}))
    client = TestClient(create_app(data, token=TOKEN, repo_url=str(up.path), builder=builder))
    assert not (v / "files").exists() and not (v / "bundle.zip").exists()
    rec = client.get("/api/models/demo/versions/latest").json()
    assert rec["repo"] == "https://github.com/me/repo" and rec["synced_at"].startswith("2026-11-30")
    assert stl(client, "latest").content == b"demo v1"     # fetched from the tracked repo


def test_import_registers_every_version_in_the_history(client, up, builder, data):
    a = up.first
    b = up.commit("demo: v2", {"models/demo/model.py": "demo v2"}, date="2026-02-01T10:00:00Z")
    up.commit("docs only", {"README.md": "x"}, date="2026-02-02T10:00:00Z")
    up.git("tag", "v1.0.0")
    tagged = up.git("rev-parse", "HEAD")
    up.git("checkout", "-q", "-b", "model/other-change")
    c = up.commit("other: v2", {"models/other/model.py": "other v2"}, date="2026-03-01T10:00:00Z")
    up.git("checkout", "-q", "main")
    sync(client, up, b, models=["demo"], pr=3)      # known already: left as it is

    r = client.post("/api/import", json={}, headers=AUTH)
    assert r.status_code == 200, r.text
    assert r.json() == {"commits": 3, "added": 5, "models": ["demo", "other"]}
    assert builder.calls == []
    demo = client.get("/api/models/demo").json()
    assert [(v["commit"], v["ref"], v["tag"]) for v in demo["versions"]] == [
        (tagged, None, "v1.0.0"), (b, "main", None), (a, "main", None)]
    assert demo["latest"] == b and demo["versions"][1]["pr"] == 3
    assert demo["versions"][2]["message"] == "first"
    other = client.get("/api/models/other").json()
    assert [(v["commit"], v["ref"]) for v in other["versions"]] == [
        (c, "model/other-change"), (tagged, None), (a, "main")]
    assert other["latest"] == a
    assert stl(client, a).content == b"demo v1" and stl(client, "v1.0.0").content == b"demo v2"
    assert len(builder.calls) == 2

    assert client.post("/api/import", json={}, headers=AUTH).json()["added"] == 0
    assert client.post("/api/import", json={}).status_code == 401
    assert client.post("/api/import", json={"repo": "https://x.example/o/r"},
                       headers=AUTH).status_code == 409


def test_new_registry_imports_its_repository_at_startup(data, up, builder):
    c = TestClient(create_app(data, token=TOKEN, repo_url=str(up.path), builder=builder,
                              auto_import=True))
    for _ in range(100):
        if len(c.get("/api/models").json()["models"]) == 2:
            break
        time.sleep(0.05)
    assert [m["name"] for m in c.get("/api/models").json()["models"]] == ["demo", "other"]
    assert stl(c, "latest").content == b"demo v1"


LOCK = '[[package]]\nname = "build123d"\nversion = "{}"\n\n[[package]]\nname = "numpy"\nversion = "2.0"\n'


def test_toolchain_builder_runs_the_installed_toolchain_only(tmp_path):
    """The real builder: the image's Python runs the checkout's tools.build, nothing else."""
    src, out, lock = tmp_path / "src", tmp_path / "out", tmp_path / "image.lock"
    image = tmp_path / "image"      # the image's tools, not the commit's, do the build
    for root, body in ((image, (
            "import os, sys, pathlib\n"
            "assert 'REGISTRY_TOKEN' not in os.environ\n"
            "text = (pathlib.Path(os.environ['MODELS_DIR']) / sys.argv[1] / 'model.py').read_text()\n"
            "d = pathlib.Path(sys.argv[sys.argv.index('--out') + 1]) / sys.argv[1]\n"
            "d.mkdir(parents=True); (d / 'p.stl').write_text(text); print('built', sys.argv[1])\n")),
            (src, "raise SystemExit('the tools of the commit must not run')")):
        (root / "tools").mkdir(parents=True)
        (root / "tools" / "__init__.py").write_text("")
        (root / "tools" / "build.py").write_text(body)
    (src / "models" / "demo").mkdir(parents=True)
    (src / "models" / "demo" / "model.py").write_text("x")
    lock.write_text(LOCK.format("0.9.1"))
    os.environ["REGISTRY_TOKEN"] = "must-not-leak"
    try:
        b = sources.ToolchainBuilder(tmp_path / "cache", lock=str(lock), tools=str(image))
        assert b(src, "demo", out).strip() == "built demo"
    finally:
        del os.environ["REGISTRY_TOKEN"]
    assert (out / "exports" / "demo" / "p.stl").read_text() == "x"
    assert not list(tmp_path.rglob("*.venv")) and not (tmp_path / "cache" / "venvs").exists()

    # toolchain versions are compared, never changed
    assert b.differences(src) == []                         # commit without a lock
    (src / "uv.lock").write_text(LOCK.format("0.9.1"))
    assert b.differences(src) == []
    (src / "uv.lock").write_text(LOCK.format("0.10.0"))
    assert b.differences(src) == ["build123d 0.9.1 (commit pins 0.10.0)"]
    lock.write_text(LOCK.format("0.10.0"))
    newer = sources.ToolchainBuilder(tmp_path / "cache", lock=str(lock), tools=str(image))
    assert newer.id != b.id

    (image / "tools" / "build.py").write_text("raise SystemExit('no such model')")
    assert sources.ToolchainBuilder(tmp_path / "cache", lock=str(lock),
                                    tools=str(image)).id != newer.id    # tools changed
    with pytest.raises(BuildError, match="no such model"):
        b(src, "demo", out)


def test_another_toolchain_means_another_build(data, up, builder):
    def app(toolchain):
        builder.id = toolchain
        return TestClient(create_app(data, token=TOKEN, repo_url=str(up.path), builder=builder))
    first = app("lock-a")
    sync(first, up, models=["demo"])
    assert stl(first, "latest").content == b"demo v1"
    assert stl(app("lock-a"), "latest").content == b"demo v1" and len(builder.calls) == 1
    upgraded = app("lock-b")        # the image was rebuilt with a new uv.lock
    assert upgraded.get("/api/models").json()["models"][0]["latest"]["status"] == "pending"
    assert stl(upgraded, "latest").content == b"demo v1" and len(builder.calls) == 2


def test_toolchain_differences_are_reported(data, up, builder):
    builder.differences = lambda src: ["build123d 0.9.1 (commit pins 0.10.0)"]
    c = TestClient(create_app(data, token=TOKEN, repo_url=str(up.path), builder=builder))
    sync(c, up, models=["demo"])
    assert stl(c, "latest").status_code == 200
    v = c.get("/api/models/demo/versions/latest").json()
    assert v["toolchain_differences"] == ["build123d 0.9.1 (commit pins 0.10.0)"]


def test_prebuild_builds_at_sync(data, up, builder):
    c = TestClient(create_app(data, token=TOKEN, repo_url=str(up.path), builder=builder,
                              prebuild=True))
    sync(c, up, models=["demo"])
    for _ in range(100):
        if c.get("/api/models").json()["models"][0]["latest"]["status"] == "ready":
            break
        time.sleep(0.05)
    assert builder.calls == ["demo:demo v1"]


def test_frontend_routes(client, up):
    for path in ("/", "/m/demo", f"/m/demo/{up.first}"):
        r = client.get(path)
        assert r.status_code == 200 and "app.js" in r.text
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/healthz").json() == {"ok": True}


def test_sync_cli_sends_the_deploy_event(client, up, tmp_path, monkeypatch):
    """tools/sync.py (what CI runs) against the real endpoint."""
    def fake_urlopen(req, timeout=None):
        r = client.post(req.full_url.removeprefix("https://registry.example"),
                        content=req.data, headers=dict(req.header_items()))
        if r.status_code >= 400:
            raise sync_cli.urllib.error.HTTPError(req.full_url, r.status_code, "", {},
                                                  io.BytesIO(r.content))
        return io.BytesIO(r.content)

    monkeypatch.setattr(sync_cli.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setenv("REGISTRY_TOKEN", TOKEN)
    out, summary = tmp_path / "out", tmp_path / "summary"
    args = ["--url", "https://registry.example/", "--repo", str(up.path), "--commit", up.first,
            "--branch", "main", "--pr", "", "--tag", "", "--github-output", str(out),
            "--summary", str(summary)]
    sync_cli.main(["demo", "other", *args])
    assert out.read_text() == f"url=https://registry.example/?commit={up.first}\n"
    assert f"https://registry.example/m/demo/{up.first}" in summary.read_text()
    assert len(client.get("/api/models").json()["models"]) == 2

    monkeypatch.setenv("REGISTRY_TOKEN", "wrong")
    with pytest.raises(SystemExit, match="HTTP 401"):
        sync_cli.main(["demo", *args])
