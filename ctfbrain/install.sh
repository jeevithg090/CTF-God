#!/usr/bin/env bash
# Install the CTF Brain runtime and wire it into Claude Code (MCP server + prompt hook + skill pack).
#
#   ./install.sh                 # venv at ~/.ctf-brain, MCP server, prompt hook, skill pack
#   ./install.sh --no-hook       # skip the UserPromptSubmit hook (keep the MCP tools)
#   ./install.sh --mcp-only      # only the MCP server
#   ./install.sh --no-skills     # don't install the skill pack (ctf*, plus event playbooks such as glacierctf)
#   ./install.sh --brain-dir DIR --skills-dir DIR   # offline bundle: use these local copies, no Hub access
#
# Needs Python 3.10+ (found automatically, or fetched with uv if installed). Hub mode needs read access to the model repo in CTF_BRAIN_REPO (`hf auth login` once; no token is
# written into any config file) and downloads ~550 MB. Bundle mode needs no Hugging Face account.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
VENV="${CTF_BRAIN_VENV:-$HOME/.ctf-brain}"
CACHE="${CTF_BRAIN_CACHE:-$HOME/.cache/ctf-brain}"
REPO="${CTF_BRAIN_REPO:-$(cat "$CACHE/model_repo" 2>/dev/null || echo jeevithg/ctf-brain)}"
WANT_HOOK=1; WANT_MCP=1; WANT_SKILLS=1; BRAIN_DIR=""; SKILLS_DIR=""
while [ $# -gt 0 ]; do case "$1" in
  --no-hook) WANT_HOOK=0;; --mcp-only) WANT_HOOK=0; WANT_SKILLS=0;; --hook-only) WANT_MCP=0;;
  --no-skills) WANT_SKILLS=0;;
  --brain-dir) BRAIN_DIR="$(cd "$2" && pwd)"; shift;;
  --skills-dir) SKILLS_DIR="$(cd "$2" && pwd)"; shift;;
  *) echo "unknown option: $1"; exit 1;;
esac; shift; done

# Python 3.10+ (the MCP package needs it). macOS's built-in python3 is often 3.9, so look for newer ones.
PY_SYS=""
for p in python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v "$p" >/dev/null 2>&1 && "$p" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
    PY_SYS="$(command -v "$p")"; break
  fi
done

echo "==> creating venv at $VENV"
rm -rf "$VENV"
if [ -n "$PY_SYS" ]; then
  echo "   using $PY_SYS ($("$PY_SYS" --version 2>&1))"; "$PY_SYS" -m venv "$VENV"
elif command -v uv >/dev/null 2>&1; then
  echo "   no Python 3.10+ found; letting uv fetch Python 3.12"; uv venv -q --seed --python 3.12 "$VENV"
else
  echo "Python 3.10+ is required (found: $(python3 --version 2>&1 || echo none))."
  echo "Install it from https://www.python.org/downloads/ (or: brew install python@3.12), then run this again."
  exit 1
fi
"$VENV/bin/pip" install -q --upgrade pip
echo "==> installing ctf-brain (+ MCP extra)"
"$VENV/bin/pip" install -q "${HERE}[mcp]"
PYBIN="$VENV/bin/python"; BRAIN="$VENV/bin/ctf-brain"
mkdir -p "$CACHE"; echo "$REPO" > "$CACHE/model_repo"      # the hook and MCP server read this

if [ -n "$BRAIN_DIR" ]; then
  [ -f "$BRAIN_DIR/brain_config.json" ] || { echo "no brain_config.json in $BRAIN_DIR"; exit 1; }
  mkdir -p "$CACHE"
  case "$(cd "$BRAIN_DIR" && pwd -P)/" in "$(cd "$CACHE" && pwd -P)"/*) echo "the brain folder is inside $CACHE — run setup from the unzipped bundle instead"; exit 1;; esac
  echo "==> installing the bundled brain into $CACHE/repo (offline: the Hub is never contacted)"
  mkdir -p "$CACHE"; rm -rf "$CACHE/repo"; cp -R "$BRAIN_DIR" "$CACHE/repo"; touch "$CACHE/repo/.offline"
  "$BRAIN" warm && "$BRAIN" status || echo "   (warm failed — see the error above)"
elif "$PYBIN" -c "from huggingface_hub import HfApi; HfApi().whoami()" >/dev/null 2>&1 || [ -n "${HF_TOKEN:-}" ]; then
  echo "==> warming the brain (downloads ~550 MB once into ~/.cache/ctf-brain)"
  "$BRAIN" warm && "$BRAIN" status || echo "   (warm failed — check repo access; tools still install)"
else
  echo "!! Not logged in to Hugging Face. Run: hf auth login   (then: $BRAIN warm)"
fi

CLAUDE_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
mkdir -p "$CLAUDE_DIR"

if [ "$WANT_MCP" = "1" ]; then
  if command -v claude >/dev/null 2>&1; then
    echo "==> registering the MCP server with Claude Code (user scope)"
    claude mcp remove --scope user ctf-brain >/dev/null 2>&1 || true
    claude mcp add --scope user ctf-brain -- "$VENV/bin/ctf-brain-mcp"
  else
    echo "!! 'claude' CLI not found. Register the MCP server yourself:"
    echo "   claude mcp add --scope user ctf-brain -- $VENV/bin/ctf-brain-mcp"
  fi
fi

if [ "$WANT_HOOK" = "1" ]; then
  SETTINGS="$CLAUDE_DIR/settings.json"
  [ -f "$SETTINGS" ] || echo '{}' > "$SETTINGS"
  cp "$SETTINGS" "$SETTINGS.bak.ctf-brain"
  echo "==> adding the UserPromptSubmit hook to $SETTINGS (backup: settings.json.bak.ctf-brain)"
  "$PYBIN" - "$SETTINGS" <<'PY'
import json, sys
p = sys.argv[1]
s = json.load(open(p))
pybin = sys.executable
cmd = f"{pybin} -m ctf_brain.hook"
hooks = s.setdefault("hooks", {}).setdefault("UserPromptSubmit", [])
if not any(h.get("command") == cmd for grp in hooks for h in grp.get("hooks", [])):
    hooks.append({"hooks": [{"type": "command", "command": cmd, "timeout": 15}]})
# SessionStart: start/revive the warm daemon so the first CTF prompt of a session is fast
warm = f"{pybin} -m ctf_brain.hook --warm"
sstart = s["hooks"].setdefault("SessionStart", [])
if not any(h.get("command") == warm for grp in sstart for h in grp.get("hooks", [])):
    sstart.append({"hooks": [{"type": "command", "command": warm, "timeout": 10}]})
json.dump(s, open(p, "w"), indent=2)
print("   updated", p)
PY
  echo "==> starting the warm daemon (fast hook responses; idle-exits after 30 min)"
  ( nohup "$VENV/bin/ctf-brain-daemon" start >/tmp/ctf-brain-daemon.log 2>&1 & ) || true
fi

if [ "$WANT_SKILLS" = "1" ]; then
  echo "==> installing the skill pack from ${SKILLS_DIR:-$REPO} into $CLAUDE_DIR/skills"
  CLAUDE_DIR="$CLAUDE_DIR" REPO="$REPO" SKILLS_DIR="$SKILLS_DIR" "$PYBIN" - <<'PY' || echo "   (no skill pack found — run kaggle/push.sh skills, then re-run)"
import os, shutil, time
src = os.environ.get("SKILLS_DIR")
if not src:
    from huggingface_hub import snapshot_download
    src = os.path.join(snapshot_download(os.environ["REPO"], repo_type="model", allow_patterns=["skills/**"]), "skills")
if not os.path.isdir(src): raise SystemExit("no skills/ found")
dst = os.path.join(os.environ["CLAUDE_DIR"], "skills"); os.makedirs(dst, exist_ok=True)
EVENT_SKILLS = ("glacierctf",)                       # per-event playbooks (named so they are not ctf*)
new = [n for n in sorted(os.listdir(src)) if os.path.isdir(os.path.join(src, n))
       and (n.startswith("ctf") or n in EVENT_SKILLS)]
old = [n for n in os.listdir(dst) if os.path.isdir(os.path.join(dst, n))
       and (n.startswith("ctf") or n in new)]
if old:                                              # keep the previous skills, just in case
    bak = os.path.join(os.environ["CLAUDE_DIR"], f"skills-backup-ctf-{time.strftime('%Y%m%d-%H%M%S')}")
    os.makedirs(bak); [shutil.move(os.path.join(dst, n), os.path.join(bak, n)) for n in old]
    print(f"   moved {len(old)} existing skills to {bak}")
for name in new:
    shutil.copytree(os.path.join(src, name), os.path.join(dst, name))
for root, _, files in os.walk(dst):                  # bundled helper scripts stay executable
    if os.path.basename(root) == "scripts" and any(os.path.relpath(root, dst).startswith(n) for n in new):
        for f in files:
            if f.endswith((".py", ".sh")): os.chmod(os.path.join(root, f), 0o755)
print(f"   installed {len(new)} skills into {dst}: " + ", ".join(n for n in new if not n.startswith("ctf-")))
# The router skill names the event playbooks that are installed. Re-add the pointer after every install,
# since a fresh router from the Hub doesn't carry it.
router = os.path.join(dst, "ctf", "SKILL.md")
POINTERS = {"glacierctf": "If the challenge is from **GlacierCTF** (LosFuzzys, flag `gctf{...}`), also open the "
            "`glacierctf` skill: it catalogs all 108 challenges of 2022-2025 with the organisers' recurring "
            "themes, authors and likely sequels."}
have = [n for n in POINTERS if os.path.isdir(os.path.join(dst, n))]
if have and os.path.exists(router):
    text = open(router).read()
    missing = [n for n in have if f"`{n}` skill" not in text]
    if missing:
        block = "\n".join(POINTERS[n] for n in missing)
        if "## Event playbooks\n" in text:
            text = text.replace("## Event playbooks\n", f"## Event playbooks\n{block}\n", 1)
        elif "## 3. The universal loop" in text:
            text = text.replace("## 3. The universal loop", f"## Event playbooks\n{block}\n\n## 3. The universal loop", 1)
        else:
            text = text.rstrip("\n") + f"\n\n## Event playbooks\n{block}\n"
        open(router, "w").write(text)
        print("   router skill now points to: " + ", ".join(missing))
PY
fi

cat <<EOF

Done.
  CLI:    $BRAIN brief "paste a challenge here"     |  $BRAIN fetch <doc_id> --grep <word>
  MCP:    ctf-brain (tools: ctf_brief, ctf_search, ctf_classify, ctf_fetch, ctf_playbook, ctf_status, ctf_docs_*)
  Hook:   injects a grounded brief when a prompt looks like a CTF challenge
  Skills: $( [ "$WANT_SKILLS" = "1" ] && echo "ctf + ctf-<category> (+ event playbooks like glacierctf, if bundled) in $CLAUDE_DIR/skills" || echo "not changed (--no-skills); re-run without it to install the pack" )
  Update: $( [ -n "$BRAIN_DIR" ] && echo "offline bundle — install a newer bundle the same way" || echo "$BRAIN update   (the brain also re-syncs itself weekly)" )
Restart Claude Code to pick up the MCP server, hook and skills.
EOF
