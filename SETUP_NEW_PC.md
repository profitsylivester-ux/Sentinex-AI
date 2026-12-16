# Setting up Sentinex on a new PC

Needs: Windows 10/11, ~15 GB free on D: (or any non-system drive), a microphone and speakers (optional), internet for the downloads below.

1. **Install** Python **3.11.x** (python.org), Git, and Ollama (ollama.com). Ollama needs no admin rights.
2. **Get the code**: `git clone https://github.com/profitsylivester-ux/Sentinex-AI D:\Sentinex` (the `data\` and `models\` folders are not in git).
3. **Point Ollama's models at D:** (decision D-004), *before* pulling anything:
   - PowerShell: `[Environment]::SetEnvironmentVariable('OLLAMA_MODELS','D:\Sentinex\models\ollama','User')`
   - Quit Ollama completely (tray icon > Quit), start it again from a NEW window.
   - Check: pull the model (step 6) and confirm `D:\Sentinex\models\ollama\blobs` grows, not `C:\Users\<you>\.ollama\models`.
4. **Create the environment**: `py -3.11 -m venv D:\Sentinex\.venv` then `D:\Sentinex\.venv\Scripts\python.exe -m pip install -r D:\Sentinex\requirements.txt` (exact versions; `requirements.lock.txt` is the full freeze).
5. **Prove the install**: `powershell -ExecutionPolicy Bypass -File D:\Sentinex\clean_install_check.ps1` builds a separate throw-away venv and runs the full tests; it must end with `CLEAN INSTALL CHECK: PASS`.
6. **Download models** (about 3 GB in total):
   - Chat: `ollama pull llama3.2:3b` (2.0 GB). Ollama checks each blob's SHA-256 itself.
   - Speech-to-text `faster-whisper-small` (about 484 MB) into `models\stt\faster-whisper-small\`, English voice `en_US-lessac-medium` (+ `.json`), Swahili voice `sw_CD-lanfrica-medium` (+ `.json`) into `models\tts\`, and `silero_vad.onnx` into `models\vad\` (sources: huggingface.co `Systran/faster-whisper-small`, `rhasspy/piper-voices`; `tools\fetch_models.py` lists exact URLs).
   - Optional extra English voices: ryan, alan, amy (63 MB each).
7. **Verify every model file by SHA-256**: copy `models\voice_hashes.json` from the old PC (or keep it from the first install) and run `D:\Sentinex\.venv\Scripts\python.exe D:\Sentinex\tools\verify_models.py --ollama`. Every line must say `OK`; the last line must say `ALL OK`. A `MISMATCH` means a corrupt or tampered download: delete that one file yourself and download it again.
8. **Restore your data** (optional): copy the backup zip into `D:\Sentinex\data\snapshots\`, close Sentinex, `.\restore_data.ps1 -File <zip>` (dry run), then add `-Apply`.
9. **Start**: `.\make_shortcut.ps1` once (Desktop shortcut), then double-click **Sentinex**. First run asks for your name and language.
10. **Optional**: `.\enable_autostart.ps1` (start at login; `.\disable_autostart.ps1` undoes it). Microphone and spoken output always start OFF.

## Move Ollama models to D: (if they ended up on C:)
Check `.\start_sentinex.ps1 -Check`; it warns when models are on C: but not D:.
1. Quit Ollama (tray icon > Quit).
2. `robocopy "$env:USERPROFILE\.ollama\models" D:\Sentinex\models\ollama /E` (copies, deletes nothing).
3. Make sure `OLLAMA_MODELS` (user) is `D:\Sentinex\models\ollama` (step 3), start Ollama from a new window, run `ollama list`.
4. Run `verify_models.py --ollama` with `OLLAMA_MODELS` set. Only when everything is `OK`, delete the old C: copy yourself.
