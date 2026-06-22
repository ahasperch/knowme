"""Sources of chat history. Each adapter yields Session objects of YOUR messages.

Add a new app by writing one generator that yields Session(...). That's it —
knowme stays tool-agnostic on purpose.
"""
import json
import os
import glob
import re
import datetime as _dt

from .extract import clean, is_noise, cap, DEFAULT_CAP


class Session:
    def __init__(self, source, project, session_id, date, messages):
        self.source = source            # e.g. "claude-code", "chatgpt"
        self.project = project          # workspace / conversation label
        self.session_id = session_id
        self.date = date                # YYYY-MM-DD
        self.messages = messages        # list of (timestamp, text)


# ---------- Claude Code (~/.claude/projects/<proj>/<session>.jsonl) ----------

def _project_label(dirname):
    b = os.path.basename(dirname).lstrip("-")
    b = re.sub(r"^Users-[^-]+-", "", b)   # drop /Users/<user>/
    b = re.sub(r"^Desktop-", "", b)       # common workspace root
    return b or "root"


def _claude_user_text(obj, limit):
    if obj.get("type") != "user":
        return None
    content = (obj.get("message") or {}).get("content")
    if isinstance(content, str):
        txt = content
    elif isinstance(content, list):
        parts = []
        for b in content:
            if not isinstance(b, dict):
                continue
            if b.get("type") == "tool_result":   # a tool result, not you
                return None
            if b.get("type") == "text":
                parts.append(b.get("text", ""))
        txt = "\n".join(parts)
    else:
        return None
    txt = clean(txt)
    if is_noise(txt):
        return None
    return cap(txt, limit)


def claude_code(root=None, limit=DEFAULT_CAP):
    root = root or os.path.expanduser("~/.claude/projects")
    for d in sorted(glob.glob(os.path.join(root, "*"))):
        if not os.path.isdir(d):
            continue
        project = _project_label(d)
        for f in sorted(glob.glob(os.path.join(d, "*.jsonl"))):
            msgs = []
            try:
                with open(f, encoding="utf-8", errors="replace") as fh:
                    for line in fh:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            o = json.loads(line)
                        except Exception:
                            continue
                        t = _claude_user_text(o, limit)
                        if t:
                            msgs.append((o.get("timestamp", ""), t))
            except Exception:
                continue
            if not msgs:
                continue
            sid = os.path.basename(f)[:-6]
            date = (msgs[0][0] or "")[:10] or "unknown"
            yield Session("claude-code", project, sid, date, msgs)


# ---------- ChatGPT data export (conversations.json) ----------

def _slug(s):
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-") or "chat"


def chatgpt_export(path, limit=DEFAULT_CAP):
    with open(os.path.expanduser(path), encoding="utf-8", errors="replace") as fh:
        data = json.load(fh)
    convs = data if isinstance(data, list) else data.get("conversations", [])
    for conv in convs:
        title = conv.get("title", "chat")
        nodes = []
        for node in (conv.get("mapping") or {}).values():
            m = node.get("message") or {}
            if (m.get("author") or {}).get("role") != "user":
                continue
            parts = (m.get("content") or {}).get("parts") or []
            txt = clean("\n".join(p for p in parts if isinstance(p, str)))
            if is_noise(txt):
                continue
            nodes.append((m.get("create_time") or 0, cap(txt, limit)))
        if not nodes:
            continue
        nodes.sort(key=lambda x: x[0])
        ct = conv.get("create_time") or nodes[0][0]
        try:
            date = _dt.datetime.utcfromtimestamp(ct).strftime("%Y-%m-%d")
        except Exception:
            date = "unknown"
        sid = _slug(title)[:24]
        yield Session("chatgpt", _slug(title)[:16], sid, date, [("", t) for _, t in nodes])
