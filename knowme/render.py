"""Turn a Session of your messages into portable markdown (split if large)."""
import re

LIMIT = 40000  # bytes per output page; long sessions split into -p1, -p2, ...


def _slug(s):
    return re.sub(r"[^a-z0-9가-힣]+", "-", (s or "").lower()).strip("-") or "x"


def render_pages(sess):
    """Yield (slug, markdown) for a session — one page unless it's big."""
    blocks = [f"**[{i}]** {t}\n" for i, (_ts, t) in enumerate(sess.messages, 1)]
    parts, cur, size = [], [], 0
    for b in blocks:
        bs = len(b.encode("utf-8"))
        if cur and size + bs > LIMIT:
            parts.append(cur)
            cur, size = [], 0
        cur.append(b)
        size += bs
    if cur:
        parts.append(cur)
    multi = len(parts) > 1
    base = f"{_slug(sess.source)}-{_slug(sess.project)}-{sess.date}-{sess.session_id[:8]}"
    for pi, part in enumerate(parts, 1):
        suf = f"-p{pi}" if multi else ""
        title = f"{sess.source} · {sess.project} · {sess.date}" + (f" ({pi}/{len(parts)})" if multi else "")
        head = ["---", f"source: {sess.source}", f"project: {sess.project}",
                f"session: {sess.session_id}", f"date: {sess.date}",
                f"messages: {len(part)}", "---", "", f"# {title}", "",
                "> Your own words, in order. Captured by knowme.", ""]
        yield base + suf, "\n".join(head + part)
