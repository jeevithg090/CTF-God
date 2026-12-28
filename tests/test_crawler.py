import pytest
from conftest import add_document

from ctfscrape import cli, db, http
from ctfscrape.classify import category_from_content, category_from_tags, category_of, slugify, year_of
from ctfscrape.extract import content_hash, guess_lang, html_fragment_to_md, ipynb_to_md
from ctfscrape.sources.routing import route_url


@pytest.mark.parametrize("token, expected", [
    ("pwn", "pwn"), ("Reverse Engineering", "rev"), ("web_100", "web"), ("01-crypto", "crypto"),
    ("writeups", None), ("docker", None), ("", None),
])
def test_category_of(token, expected):
    assert category_of(token) == expected


def test_category_votes():
    assert category_from_tags(["misc", "rsa"]) == "crypto"       # a specific label beats misc on a tie
    assert category_from_content("tcache and fastbin, then __free_hook") == "pwn"
    assert category_from_content("just a cookie") is None         # one signal is not enough


def test_small_text_helpers():
    assert year_of(None, "no year", "2016 and 2017 finals") == 2017
    assert slugify("Héllo, World!") == "hello-world"
    assert slugify("???") == "_unknown"
    assert content_hash("A  b\n") == content_hash("a b")
    assert guess_lang("这是一个关于密码学的题目") == "zh"


def test_html_and_notebook_to_markdown():
    md = html_fragment_to_md('<h2>Solve</h2><pre><code class="language-python">x = 1</code></pre>')
    assert "## Solve" in md and "x = 1" in md
    nb = '{"cells":[{"cell_type":"markdown","source":["# T"]},{"cell_type":"code","source":"1+1","outputs":[]}]}'
    assert ipynb_to_md(nb) == "# T\n\n```python\n1+1\n```\n"
    assert ipynb_to_md("not json") == ""


def test_queue_claims_by_priority_and_retries(store):
    assert db.push("url", "https://a.example/", priority=1, host="a.example")
    assert db.push("url", "https://b.example/", priority=9, host="b.example")
    assert not db.push("url", "https://a.example/")               # already queued
    job = db.claim("url")
    assert job["key"] == "https://b.example/" and job["attempts"] == 1
    assert db.claim("url", exclude_hosts={"a.example"}) is None
    db.retry_later(job["id"], delay=0, error="boom", max_attempts=1)
    row = db.connect().execute("SELECT status, error FROM jobs WHERE id=?", (job["id"],)).fetchone()
    assert tuple(row) == ("failed", "boom")


def test_reset_running_requeues_orphans(store):
    db.push("url", "https://a.example/")
    db.claim("url")
    assert db.reset_running(["url"]) == 1
    assert db.claim("url") is not None


@pytest.mark.parametrize("url, lane", [
    ("https://github.com/owner/repo", "gh_repo"),
    ("https://github.com/topics/ctf", None),
    ("https://gist.github.com/user/abc123", "gist"),
    ("https://blog.example.org/post", "url"),
    ("https://twitter.com/someone", None),
    ("https://blog.example.org/dump.zip", None),
    ("mailto:a@example.org", None),
])
def test_route_url(store, url, lane):
    assert route_url(url) == lane


class FakeReply:
    def __init__(self, status=200, body=b"", headers=None, url="https://blog.example.org/x"):
        self.status_code, self.content, self.headers, self.url = status, body, headers or {}, url
        self.text = body.decode()

    def iter_content(self, _size):
        yield self.content


@pytest.fixture
def web(monkeypatch):
    """Route HTTP to a dict of canned replies, with fresh pacing and robots state."""
    pages = {}

    class Session:
        def get(self, url, **_kw):
            return pages.get(url, FakeReply(404))

    monkeypatch.setattr(http, "session", lambda: Session())
    monkeypatch.setattr(http, "GATE", http.HostGate())
    return pages


def test_fetch_obeys_robots(web):
    web["https://blog.example.org/robots.txt"] = FakeReply(body=b"User-agent: *\nDisallow: /private\nCrawl-delay: 7")
    web["https://blog.example.org/x"] = FakeReply(body=b"hello")
    with pytest.raises(http.RobotsDenied):
        http.fetch("https://blog.example.org/private/x", use_cache=False)
    assert http.fetch("https://blog.example.org/x", use_cache=False).text == "hello"
    assert http.GATE.delay("blog.example.org") == 7
    assert http.GATE.ready_in("blog.example.org") > 5


def test_fetch_backs_off_on_429(web):
    web["https://blog.example.org/x"] = FakeReply(429, headers={"Retry-After": "120"})
    with pytest.raises(http.FetchError) as e:
        http.fetch("https://blog.example.org/x", use_cache=False)
    assert e.value.status == 429 and e.value.retry_after == 120
    assert http.GATE.ready_in("blog.example.org") > 100


def test_cli_stats_and_errors(store, capsys):
    add_document("github:1", "some text")
    cli.main(["stats"])
    assert "waiting to sync to Hugging Face" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        cli.main(["work", "no-such-lane"])


def test_seed_files_are_valid(store):
    cli.main(["seed", "seeds"])
    kinds = {r["kind"]: r["n"] for r in db.stats()}
    assert kinds["gh_repo"] > 300
