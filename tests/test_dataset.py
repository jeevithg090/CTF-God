import io
import json

import pyarrow.parquet as pq
import pytest
from conftest import add_document, add_event

from ctfscrape import cli, db, hfstore, sync
from ctfscrape.build import build
from ctfscrape.events import EventResolver, norm_event_key
from ctfscrape.query import search


@pytest.mark.parametrize("name, expected", [
    ("2016-03-12-0ctf", ("0ctf", 2016)),
    ("2018_picoCTF", ("picoctf", 2018)),
    ("9447-ctf-2015", ("9447 ctf", 2015)),
    ("picoctf-2022-writeups", ("picoctf", 2022)),
    (None, ("", None)),
])
def test_norm_event_key(name, expected):
    assert norm_event_key(name) == expected


@pytest.fixture
def corpus(store):
    add_event(1, "0CTF 2016", "2016-03-12")
    add_event(2, "0CTF 2017", "2017-03-18")
    add_event(3, "OneOff CTF", "2020-01-01")
    add_document("github:a", "tcache then __free_hook", task="notes", event="0ctf-2017-writeups",
                 extra={"solution_code": [{"path": "solve.py", "code": "print(1)"}]})
    add_document("github:b", "tcache  then __free_hook", task="copy")          # same text, other spacing
    add_document("github:c", "A lattice attack on RSA", task="lll", event="oneoff ctf", category="crypto")
    return store


def test_event_resolution_is_year_scoped(corpus):
    r = EventResolver(db.connect().execute("SELECT * FROM ctftime_events").fetchall())
    assert r.resolve(["0ctf-2017-writeups"], None)["event_id"] == 2
    assert r.resolve(["0ctf"], None) is None                  # ran in two years: ambiguous
    assert r.resolve(["0ctf"], 2016)["event_id"] == 1
    assert r.resolve(["0ctf-2019"], None) is None             # never attach a different year
    assert r.resolve(["ctf writeups"], None) is None


def test_build_and_search(corpus):
    st = build(corpus)
    assert (st["documents"], st["unique"], st["exact_duplicates"], st["event_resolved"]) == (3, 2, 1, 2)
    rows = {r["doc_id"]: r for r in pq.read_table(corpus / "index" / "documents.parquet").to_pylist()}
    assert rows["github:a"]["event"] == "0CTF 2017" and rows["github:a"]["category"] == "pwn"
    assert rows["github:b"]["canonical_id"] == "github:a" and rows["github:b"]["content_md"] is None
    assert len(list((corpus / "writeups").rglob("*.md"))) == 2

    assert [r["doc_id"] for r in search("lattice")] == ["github:c"]
    assert [r["doc_id"] for r in search(year=2017)] == ["github:a"]
    assert [r["doc_id"] for r in search(category="crypto", event="OneOff")] == ["github:c"]
    assert search("lattice", category="pwn") == []


@pytest.fixture
def hub(monkeypatch):
    commits = []
    monkeypatch.setattr(hfstore, "read_remote_json", lambda path: None)
    monkeypatch.setattr(hfstore, "commit", lambda files, message: commits.append(files) or "oid")
    return commits


def table(files, prefix):
    name = next(n for n in files if n.startswith(prefix))
    return pq.read_table(io.BytesIO(files[name])).to_pylist()


def test_sync_uploads_then_frees_rows(corpus, hub):
    assert sync.sync_once() == 3
    data, dups = table(hub[0], "data/"), table(hub[0], "duplicates/")
    assert [r["doc_id"] for r in data] == ["github:a", "github:c"]
    assert (data[0]["event_id"], data[0]["year"], data[0]["resolved"]) == (2, 2017, True)
    assert "## Solve scripts" in data[0]["content"]
    assert dups[0]["canonical_id"] == "github:a"
    assert json.loads(hub[0]["stats.json"])["writeups"] == 2
    assert b"example/ctf-writeups" in hub[0]["README.md"] and b"jeevithg/" not in hub[0]["README.md"]
    assert db.connect().execute("SELECT COUNT(*) FROM documents").fetchone()[0] == 0
    assert sync.sync_once() == 0

    # a re-crawl of text that was already uploaded is dropped without a new commit
    add_document("github:c", "A lattice attack on RSA")
    assert sync.sync_once() == 1 and len(hub) == 1
    with pytest.raises(SystemExit, match="already synced"):
        cli.main(["build"])


def test_failed_upload_keeps_local_rows(corpus, hub, monkeypatch):
    def fail(*_):
        raise ConnectionError("hub down")
    monkeypatch.setattr(hfstore, "commit", fail)
    with pytest.raises(ConnectionError):
        sync.sync_once()
    assert db.connect().execute("SELECT COUNT(*) FROM documents").fetchone()[0] == 3
