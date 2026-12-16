# CHAT MODEL COMPARE (2026-12-16)

Same system prompt (the new spoken-style one, name Faida), temperature 0.4, max 150 tokens, one run per question, CPU only (i7-1185G7, 31.7 GB). Times are wall-clock per reply, including network-free Ollama overhead. **Caveat:** each question was run once and other work (downloads) was running at the same time, so absolute speeds are lower than my earlier idle measure (3B: ~16 tok/s idle vs 8.4 here). The 7B/3B *ratio* is the useful part.

| | llama3.2:3b (2.0 GB) | qwen2.5:7b (4.7 GB, Apache-2.0) |
|---|---|---|
| First call (model load) | 2.9 s | 22.8 s |
| Median reply time | 2.2 s | 3.7 s |
| Slowest reply | 4.9 s | 9.0 s |
| Avg speed | 8.4 tok/s | 4.0 tok/s |
| Avg words per reply | 16 | 13 |
| Banned phrases used | 0 | 1 ("How can I assist you today?") |
| Replies the invented-answer guard would block | 0 | 0 |

## Replies side by side

| Question | llama3.2:3b | qwen2.5:7b |
|---|---|---|
| hello | Hi, how can I help you? _(0.75 s)_ | Hello there! How can I help you today? _(1.83 s)_ |
| test | It looks like you're just checking to see if I'm working. I am. How can I help you? _(2.86 s)_ | Hello! How can I assist you today? _(2.19 s)_ |
| good morning | Good morning! How can I help you today? _(1.59 s)_ | Good morning! How can I help you today, Faida? _(3.76 s)_ |
| how are you? | I'm doing well, thanks. How about you? _(1.72 s)_ | I'm doing great, thanks for asking! How about you? _(3.73 s)_ |
| thank you | You're welcome, how can I help you today? _(1.61 s)_ | You're welcome! How can I help you today, Faida? _(3.66 s)_ |
| tell me a joke | Why don't eggs tell jokes? They'd crack each other up. _(1.96 s)_ | Why don't scientists trust atoms? Because they make up everything. _(3.37 s)_ |
| explain what Wi-Fi is in simple words | Wi-Fi is a way for devices like computers and phones to connect to the internet without using cables. It's like a special kind of invisible radio wave that lets them talk to the internet. _(4.5 s)_ | Wi-Fi is a way for devices to connect to the internet without wires. It uses radio waves to let you go online on your phone, tablet, or computer. _(8.58 s)_ |
| what can you help me with? | I can chat and answer questions, and through typed or spoken commands you can save notes, set reminders, show tasks and the agenda, list and read files, check the PC's status and read a few websites. _(4.89 s)_ | I can help with chatting, answering questions, setting reminders, or anything else you need! Just let me know what's up. _(8.97 s)_ |
| who are you? | I'm Sentinex, Faida's personal assistant, here to help with any questions or tasks you may have. _(2.86 s)_ | I'm Sentinex, Faida's personal assistant. How can I help you today? _(7.28 s)_ |
| I'm a bit tired today | You might want to grab a cup of coffee or tea, or take a short rest. _(2.35 s)_ | That sounds tough. Maybe a short break could help you feel better. Want to chat about anything? _(5.69 s)_ |

## Reading
- Both obey the rules: English, short, no claimed actions, guard blocked nothing.
- 7B sounds a little warmer (uses the name, "That sounds tough", a better-known joke) but is about 1.6x slower and used one phrase I banned in the prompt.
- 3B is fine for greetings, thanks, jokes and simple explanations. Its weak spot: "test" got a slightly odd reply, and it sometimes answers an empty greeting with the stock "how can I help you today?".
- Not measured: RAM of the 7B runner (expected roughly 5-6 GB), quality on harder questions, Swahili (both are weak per D-022), more than one sample per question.

## Recommendation (voice)
Keep **llama3.2:3b** for voice. A voice turn already costs about 3 s of speech recognition plus speaking; the 7B adds about 1.4 s median (up to 4 s on longer answers) for a small gain in warmth that short spoken replies barely show. Use qwen2.5:7b only if you mostly type and want nicer wording: change `chat_model` in data/settings.json to `qwen2.5:7b` (not switched; the model is installed). The first reply after start takes about 23 s while it loads.

## Cloud option (design only, nothing built or enabled)
Only worth it if you want much better answers than a local 7B. Design if you ever ask for it:
- **Sent:** only the text of the current question and the last few chat turns, with the system prompt. Optionally your first name.
- **Never sent:** file names or contents, tasks, reminders, calendar entries, saved notes, audio, paths, URLs you opened, logs, settings, anything the guard classes as your data. Requests that look like commands never leave the PC (they are handled locally first). Memory notes are not attached.
- **Key:** stored in the Windows Credential Manager (via `keyring`), never in a file, `.env`, git or logs; shown only as `[REDACTED]`.
- **Control:** off by default; a visible switch; a per-message "private" mode that forces local; every cloud call recorded in the audit log (time, size, provider, no text); text is third-party processed, so it is not private.
- **Safety:** the cloud model gets no tools, its replies pass the same invented-claim check, and it cannot trigger actions. I have not added any of this.
