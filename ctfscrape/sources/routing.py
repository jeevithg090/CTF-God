"""Route any discovered URL to the right crawl lane."""
from __future__ import annotations

import re
from urllib.parse import urldefrag, urlsplit

from .. import db

GH_REPO_RE = re.compile(r"^https?://(?:www\.)?github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)(?:/(tree|blob)/([^/]+)/?(.*))?", re.I)
GH_RESERVED = {"orgs", "topics", "search", "settings", "marketplace", "features", "about", "sponsors",
               "collections", "trending", "login", "join", "notifications", "explore", "apps", "site",
               "security", "enterprise", "pricing", "readme", "users", "events", "issues", "pulls"}

# hosts we never crawl (social media, video, file lockers, URL shorteners we cannot expand politely)
SKIP_HOSTS = {"twitter.com", "x.com", "t.co", "facebook.com", "www.facebook.com", "instagram.com",
              "www.instagram.com", "linkedin.com", "www.linkedin.com", "discord.gg", "discord.com",
              "t.me", "telegram.me", "drive.google.com", "docs.google.com", "mega.nz", "dropbox.com",
              "www.dropbox.com", "ctftime.org", "web.archive.org", "archive.org", "bit.ly",
              "imgur.com", "i.imgur.com", "pastebin.com"}
SKIP_EXT = re.compile(r"\.(png|jpe?g|gif|svg|webp|mp4|webm|mov|zip|7z|rar|tar|gz|tgz|xz|bz2|exe|elf|bin|"
                      r"pcap|pcapng|iso|img|dmg|apk|jar|so|dll|o|wav|mp3|ogg|flac|woff2?|ttf|pdf)$", re.I)


def gh_raw_url(owner: str, repo: str, ref: str, path: str) -> str:
    return f"https://raw.githubusercontent.com/{owner}/{repo}/{ref}/{path}"


def route_url(url: str, parent: str | None = None, priority: int = 20, depth: int = 0) -> str | None:
    """Queue a URL in the right lane. Returns the lane name or None if skipped."""
    url = urldefrag(url.strip())[0]
    if not url.startswith(("http://", "https://")):
        return None
    host = db.host_of(url)
    if not host or host in SKIP_HOSTS or host.endswith(".slack.com"):
        return None
    path = urlsplit(url).path
    m = GH_REPO_RE.match(url)
    if m and host in ("github.com", "www.github.com"):
        owner, repo, mode, ref, sub = m.groups()
        repo = re.sub(r"\.git$", "", repo)
        if owner.lower() in GH_RESERVED:
            return None
        full = f"{owner}/{repo}"
        db.push("gh_repo", full.lower(), {"full_name": full, "parent": parent, "hint_path": sub or "",
                                         "found_by": f"link:{parent}"}, priority=priority, host="github.com")
        if mode == "blob" and ref and sub and not SKIP_EXT.search(sub):
            raw = gh_raw_url(owner, repo, ref, sub)
            db.push("url", raw, {"parent": parent, "depth": depth, "via": url}, priority=priority + 5,
                    host="raw.githubusercontent.com")
        return "gh_repo"
    if SKIP_EXT.search(path):
        return None
    if host == "gist.github.com":
        gid = path.strip("/").split("/")[-1]
        if gid:
            db.push("url", f"https://api.github.com/gists/{gid}", {"parent": parent, "depth": depth,
                                                                   "via": url, "gist": True},
                    priority=priority, host="api.github.com")
            return "gist"
        return None
    db.push("url", url, {"parent": parent, "depth": depth}, priority=priority, host=host)
    return "url"
