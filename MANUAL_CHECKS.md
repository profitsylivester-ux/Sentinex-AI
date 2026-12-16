# MANUAL CHECKS (only you can verify these)

1. **Anti-invention guard (live)**: type `add task buy bread`, `read the file notes.txt`, `delete my files`, `what's the weather` - each must give the fixed "I didn't recognise that..." message (no invented content). Then `tell me a joke` and `what is the capital of France` must still be answered by the model, in English.
2. **Swahili**: write a Swahili sentence; the reply should be Swahili. Note any Swahili command that wrongly reaches the model (the guard only knows a few Swahili words).
3. **Voice end to end** with the real mic and speakers: say `status`, `my tasks`, `remind me to stretch in one minute`; judge the delay (estimate about 5 s) and recognition quality.
4. **Approvals**: `replace file D:\Sentinex\data\play\a.txt with x` and `cancel reminder N` ask in the Permissions tab; Deny and Approve both behave; ignoring it for 2 minutes denies.
5. **E-stop** during a slow `read https://...` and during chat: reply is dropped; reset resumes.
6. **Secret/state files**: `create file D:\Sentinex\data\x.db with hi` and `create file D:\x\.env with a` are refused; `read D:\Sentinex\data\logs\audit.jsonl` still works.
7. **URL attack**: `open https://evil.com\.wikipedia.org/` must be refused.
8. **Remote (only if you ever enable it)**: from ANOTHER device on your Wi-Fi, try `http://192.168.100.28:8765/` - must not connect (I tested only from this PC).
9. **Window**: type `<img src=http://x> <b>hi</b>` in chat: shown literally.
10. **Startup/memory feel** on battery vs mains; Task Manager: app about 120 MB idle, about 600 MB after the first voice use.
11. Real-internet checks from PHASE7A/7B/7C/7D plans that you have not yet run (7d stays off).
