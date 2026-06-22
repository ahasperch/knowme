import argparse
import glob
import json
import os
import re
import urllib.request
from pathlib import Path

from . import __version__, adapters, render

HOME = Path(os.path.expanduser(os.environ.get("KNOWME_HOME", "~/.knowme")))
CORPUS = HOME / "corpus"

# ---- the three lenses: same corpus, different question ----
LENSES = {
    "me": """Below are MANY of MY OWN messages (only mine — the assistant's replies and tool
output are removed) pulled from my AI chat history, in rough chronological order across projects.

Write a concise "About me" that an AI assistant should load BEFORE talking to me, so it already
knows who I am. Cover: who I am and what I do; how I think and make decisions; my communication
style; recurring goals and projects; strong preferences and do's/don'ts. Be specific and grounded
in what's actually in my messages — no generic filler. ~250-400 words, written in second person
("You are…", "You prefer…") so it reads as instructions to the AI. Output only the profile.""",

    "decoder": """Below are MANY of MY OWN messages pulled from my AI chat history.

Build a DECODER that lets an AI interpret me correctly the FIRST time, so we waste no turns on
clarification. Identify my recurring shorthand, idioms, and the patterns where my literal words
differ from what I actually want. Output as crisp rules:
  - When I say/do "X", I usually mean / want Y.
Then add a short "Standing defaults" list — what to assume about format, depth, tone, and what I
consider 'done' — unless I say otherwise. Base every item on real patterns in the messages.
~15-30 rules total. Output only the decoder.""",

    "coach": """Below are MANY of MY OWN messages to AI assistants.

Act as a candid communication coach. Analyze HOW I talk to AI and tell me how to get more out of
it. Cover: where my requests are ambiguous or trigger extra back-and-forth; habits that reduce the
AI's effectiveness; what I already do well (keep doing); and 5-8 concrete, specific changes I could
make to communicate better and use AI closer to 100%. Be honest and specific, with short examples
drawn from my actual messages. ~400-600 words, addressed to me directly ("You tend to…").
Output only the coaching report.""",
}
INJECT = ("me", "decoder")  # lenses that get loaded INTO the AI's context


def _collect(args):
    s = []
    if args.source in ("all", "claude-code"):
        s += list(adapters.claude_code(limit=args.cap))
    if args.source in ("all", "chatgpt") and args.chatgpt:
        s += list(adapters.chatgpt_export(args.chatgpt, limit=args.cap))
    return s


def cmd_list(args):
    s = _collect(args)
    by = {}
    for x in s:
        k = f"{x.source}/{x.project}"
        by[k] = by.get(k, 0) + len(x.messages)
    for k, v in sorted(by.items(), key=lambda kv: -kv[1]):
        print(f"{v:6d}  {k}")
    print(f"\n{len(s)} sessions · {sum(len(x.messages) for x in s)} of your messages")


def cmd_extract(args):
    s = _collect(args)
    if not args.dry_run:
        CORPUS.mkdir(parents=True, exist_ok=True)
    pages = wrote = 0
    for sess in s:
        for slug, md in render.render_pages(sess):
            pages += 1
            if not args.dry_run:
                (CORPUS / f"{slug}.md").write_text(md, encoding="utf-8")
                wrote += 1
    tail = " (dry-run)" if args.dry_run else f" → wrote {wrote} to {CORPUS}"
    print(f"{len(s)} sessions · {pages} pages{tail}")


def _anthropic(prompt, key, model):
    body = json.dumps({"model": model, "max_tokens": 2000,
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages", data=body,
        headers={"x-api-key": key, "anthropic-version": "2023-06-01",
                 "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        d = json.loads(r.read())
    return "".join(b.get("text", "") for b in d.get("content", []) if b.get("type") == "text").strip()


def cmd_distill(args):
    files = sorted(glob.glob(str(CORPUS / "*.md")))
    if not files:
        print("No corpus yet. Run:  knowme extract")
        return
    # pull just the message lines across ALL sessions, then evenly sample to fit
    # the budget — a representative spread beats the first N chars (one project).
    msgs = []
    for f in files:
        msgs += [ln for ln in Path(f).read_text(encoding="utf-8").splitlines() if ln.startswith("**[")]
    full = "\n".join(msgs)
    if len(full) > args.maxchars:
        stride = len(full) // args.maxchars + 1
        kept = msgs[::stride]
        print(f"  (sampling 1/{stride} → {len(kept)}/{len(msgs)} messages to fit {args.maxchars} chars)")
        blob = "\n".join(kept)[: args.maxchars]
    else:
        blob = full
    lenses = list(LENSES) if args.lens == "all" else [args.lens]
    key = os.environ.get("ANTHROPIC_API_KEY")
    HOME.mkdir(parents=True, exist_ok=True)
    for lens in lenses:
        prompt = LENSES[lens] + "\n\n=== MY MESSAGES ===\n" + blob
        if key and not args.no_llm:
            try:
                out = _anthropic(prompt, key, args.model)
            except Exception as e:
                print(f"  ✗ {lens}: LLM call failed ({e}); writing prompt instead")
                (HOME / f"{lens}.prompt.md").write_text(prompt, encoding="utf-8")
                continue
            (HOME / f"{lens}.md").write_text(out, encoding="utf-8")
            print(f"  ✓ {lens}.md ({len(out)} chars)")
        else:
            (HOME / f"{lens}.prompt.md").write_text(prompt, encoding="utf-8")
            print(f"  • {lens}.prompt.md written — paste it into any AI to get {lens}.md")
    if not key:
        print("\n(no ANTHROPIC_API_KEY set — wrote prompts instead of calling an LLM)")


def cmd_install_claude(args):
    target = Path(os.path.expanduser("~/.claude/CLAUDE.md"))
    chunks = []
    for lens in INJECT:
        f = HOME / f"{lens}.md"
        if f.exists():
            chunks.append(f"## {lens}\n\n{f.read_text(encoding='utf-8').strip()}")
    if not chunks:
        print("Nothing to inject. Run:  knowme distill  (creates me.md / decoder.md)")
        return
    block = ("<!-- knowme:start -->\n"
             "# About me — auto-maintained by knowme (https://github.com/ahasperch/knowme)\n\n"
             + "\n\n".join(chunks) + "\n<!-- knowme:end -->\n")
    cur = target.read_text(encoding="utf-8") if target.exists() else ""
    if "<!-- knowme:start -->" in cur:
        cur = re.sub(r"<!-- knowme:start -->.*?<!-- knowme:end -->\n?", block, cur, flags=re.S)
    else:
        cur = (cur.rstrip() + "\n\n" + block) if cur.strip() else block
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(cur, encoding="utf-8")
    print(f"Injected {', '.join(INJECT)} into {target}\nClaude Code now pre-knows you. (Other AIs: paste {HOME}/me.md + decoder.md.)")


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="knowme",
        description="Record YOURSELF from your AI chats so any AI pre-knows you. 100% local.")
    ap.add_argument("--version", action="version", version=f"knowme {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def src_args(p):
        p.add_argument("--source", default="all", choices=["all", "claude-code", "chatgpt"])
        p.add_argument("--chatgpt", help="path to ChatGPT export conversations.json")
        p.add_argument("--cap", type=int, default=3000, help="max chars kept per message")

    p = sub.add_parser("list", help="count your messages by source")
    src_args(p)
    p.set_defaults(fn=cmd_list)

    p = sub.add_parser("extract", help="write a your-words corpus to ~/.knowme/corpus")
    src_args(p)
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(fn=cmd_extract)

    p = sub.add_parser("distill", help="corpus → me.md / decoder.md / coach.md")
    p.add_argument("--lens", default="all", choices=["all", "me", "decoder", "coach"])
    p.add_argument("--model", default="claude-haiku-4-5")
    p.add_argument("--maxchars", type=int, default=120000)
    p.add_argument("--no-llm", action="store_true", help="just write the prompts")
    p.set_defaults(fn=cmd_distill)

    p = sub.add_parser("install-claude", help="inject me.md + decoder.md into ~/.claude/CLAUDE.md")
    p.set_defaults(fn=cmd_install_claude)

    args = ap.parse_args(argv)
    args.fn(args)
