"""Decides whether a spoken request that matched no command is too unclear to send to the chat model.
Only matched commands act; an unclear transcript gets a fixed reply instead of a made-up chat answer."""

from __future__ import annotations

import re

DIDNT_CATCH = "I didn't catch that. Please say it again."
LOW_LOGPROB = -1.0     # Whisper average log-probability below this = low confidence
NO_SPEECH_MAX = 0.6    # probability that the audio was not speech
# Single words that are fine as ordinary conversation (anything else, alone, is treated as a mishearing).
CHAT_WORDS = frozenset("""hello hi hey hallo thanks thank cheers goodbye bye yes no yeah yep nope ok okay sure please sorry help stop
test testing morning evening night good great nice cool wow really why how what who when where jambo habari asante karibu sawa
ndiyo hapana pole tafadhali kwaheri""".split())


def voice_unclear(text: str, logprob: float | None, no_speech: float | None) -> bool:
    words = re.findall(r"[A-Za-z\u00C0-\u024F']+", text)
    if not words:
        return True
    if logprob is not None and logprob < LOW_LOGPROB:
        return True
    if no_speech is not None and no_speech > NO_SPEECH_MAX:
        return True
    return len(words) == 1 and words[0].lower() not in CHAT_WORDS
