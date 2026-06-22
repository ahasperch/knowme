# knowme

**Record *yourself* from your AI chats — so any AI already knows you.**
100% local. No account, no cloud, no third-party dependencies.

> What takes you ten sentences to explain should take one — because the AI
> already knows how you think. It should catch your intent early, and know your
> context without you having to say *"remember this."*

Every day you pour your real thinking into AI chats — how you decide, what you
want, how you phrase things, when you change your mind. Then it's buried in
transcripts and the next assistant starts from zero. `knowme` mines **only your
own words** out of that history and turns them into a portable profile any AI can
pre-load.

It is **not** a transcript exporter (those keep both sides for reading) and
**not** a chatbot clone of you. It captures *you* so the tools you already use
understand you faster.

---

## What it does

1. **Capture** — sweep your chat history across apps and projects, keep **only
   the messages you typed** (assistant replies, tool output, and system noise are
   stripped), and write a clean, portable corpus.
2. **Distill** — turn that corpus into three lenses:
   - **`me.md`** — *who you are.* Loaded into the AI so it knows you up front.
   - **`decoder.md`** — *"when I say A, I usually mean B."* Loaded into the AI so it
     reads your intent right the first time — minimizing clarification round-trips.
   - **`coach.md`** — *a candid report for you:* how you talk to AI, and what to
     change to use it closer to 100%.
3. **Install** — inject `me.md` + `decoder.md` into your global `~/.claude/CLAUDE.md`
   so Claude Code pre-knows you in every session. (For other AIs, paste them into
   custom instructions.)

## Quick start

```bash
pip install -e .            # or: python3 -m knowme  (no install needed)

knowme list                 # see how many of your messages were found, by source
knowme extract              # write your-words corpus → ~/.knowme/corpus/
export ANTHROPIC_API_KEY=…  # optional: lets `distill` call an LLM for you
knowme distill              # → ~/.knowme/me.md, decoder.md, coach.md
knowme install-claude       # inject me.md + decoder.md into ~/.claude/CLAUDE.md
```

No API key? `distill` writes ready-to-paste prompts instead — run them in any AI
and save the results yourself.

## Commands

| command | what |
|---|---|
| `knowme list` | count your messages by source |
| `knowme extract [--dry-run] [--source …] [--chatgpt PATH]` | build the corpus |
| `knowme distill [--lens me\|decoder\|coach\|all] [--no-llm]` | make the profiles |
| `knowme install-claude` | inject into `~/.claude/CLAUDE.md` |

## Sources

- **Claude Code** — auto-detected at `~/.claude/projects/**.jsonl`.
- **ChatGPT** — point `--chatgpt` at the `conversations.json` from your data export.
- **More** — adding an app is one generator in `knowme/adapters.py` that yields
  `Session(...)`. knowme is tool-agnostic by design.

## Privacy

Everything runs on your machine and writes to `~/.knowme/`. The **only** time
anything leaves your computer is if you opt into `distill` with your own
`ANTHROPIC_API_KEY` (one call that sends your corpus to your own LLM account).
Without a key, knowme just writes prompts you can run anywhere. Your chat history
is sensitive — keep `~/.knowme/` out of any repo (the corpus can contain personal
detail).

## How the "only your words" filter works

Transcripts store user turns mixed with tool results, system reminders, slash-
command machinery, and resume summaries. knowme keeps a turn only if it's a real
human message, strips injected spans, drops noise, and caps very long pastes
(they're not *you thinking*). See `knowme/extract.py` — it's small and readable.

## Roadmap

- More adapters (Cursor, Gemini, generic JSONL).
- An MCP server so any MCP-capable AI can *recall* your corpus live.
- Incremental sync (only new sessions) + a scheduler.
- Optional fully-local distill (no API).

## License

MIT.
