"""Run the sample questions through a local Ollama model with the real Sentinex system prompt.
Usage: python tools/chat_compare.py <model> <out.json>"""
import json, re, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ai.ollama import OllamaProvider
from ai.provider import Message
from core.chat_guard import reply_makes_unbacked_claims
from core.orchestrator import SYSTEM

QUESTIONS = ["hello", "test", "good morning", "how are you?", "thank you", "tell me a joke",
             "explain what Wi-Fi is in simple words", "what can you help me with?", "who are you?",
             "I'm a bit tired today"]
BANNED = re.compile(r"functioning|as an ai|how may i assist|how can i assist you today|language model", re.I)

model, out = sys.argv[1], sys.argv[2]
p = OllamaProvider(model, timeout=300)
sysmsg = SYSTEM.format(name="Faida")
t = time.perf_counter(); p.complete([Message("system", sysmsg), Message("user", "hi")], max_tokens=20)
load = time.perf_counter() - t
rows = []
for q in QUESTIONS:
    t = time.perf_counter()
    c = p.complete([Message("system", sysmsg), Message("user", q)], max_tokens=150)
    dt = time.perf_counter() - t
    rows.append({"q": q, "reply": c.text.strip(), "seconds": round(dt, 2), "tokens_out": c.tokens_out,
                 "tok_per_s": round(c.tokens_out / dt, 1) if dt else 0, "words": len(c.text.split()),
                 "banned_phrase": bool(BANNED.search(c.text)), "guard_would_block": reply_makes_unbacked_claims(c.text)})
Path(out).write_text(json.dumps({"model": model, "first_call_s": round(load, 1), "rows": rows}, indent=1), encoding="utf-8")
print(model, "median s:", sorted(r["seconds"] for r in rows)[5], "max:", max(r["seconds"] for r in rows))
