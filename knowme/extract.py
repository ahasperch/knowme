"""Pull ONLY the human's own utterances out of AI chat logs.

The whole point: a transcript is mostly the *assistant* talking + tool noise.
Your own words — how you think, decide, phrase, change your mind — are the signal.
knowme keeps those and throws the rest away.
"""
import re

# One message longer than this is almost never "you thinking" — it's a paste.
# Capping also keeps each chunk inside typical embedding context windows.
DEFAULT_CAP = 3000

# Spans injected by the harness/tools that show up *inside* a user turn — strip them.
_STRIP_SPANS = [
    re.compile(r"<system-reminder>.*?</system-reminder>", re.S),
    re.compile(r"<task-notification>.*?</task-notification>", re.S),
    re.compile(r"<(bash-input|bash-stdout|bash-stderr|local-command-stdout)>.*?</\1>", re.S),
    re.compile(r"<command-(name|message|args|contents)>.*?</command-\1>", re.S),
]
# Whole messages that aren't you at all.
_DROP_PREFIX = ("This session is being continued", "Caveat:", "<task-notification>")
_DROP_CONTAINS = ("DO NOT respond to these messages", "<command-name>")


def clean(text):
    if not text:
        return ""
    for rx in _STRIP_SPANS:
        text = rx.sub("", text)
    text = text.replace("[Request interrupted by user]", "")
    return text.strip()


def is_noise(text):
    if not text:
        return True
    if text.startswith(_DROP_PREFIX):
        return True
    if any(k in text for k in _DROP_CONTAINS):
        return True
    # bare leftover tag like "<foo>"
    if text.startswith("<") and text.endswith(">") and "\n" not in text and len(text) < 60:
        return True
    return False


def cap(text, limit=DEFAULT_CAP):
    return text if len(text) <= limit else text[:limit].rstrip() + " …[truncated]"
