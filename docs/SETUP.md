# Setup guide — Windows 10 laptop + Android phone

You only do steps 1–3 once. Total download size is about 4–6 GB (mostly Android Studio and the Android build tools).

## 1. Install the tools

| Tool | Where | Notes |
|---|---|---|
| Python 3.12 (64-bit) | https://www.python.org/downloads/windows/ | Tick **"Add python.exe to PATH"** in the installer. 3.11 and 3.13 also work. |
| Node.js 22 LTS | https://nodejs.org | Use the default options. |
| Android Studio | https://developer.android.com/studio | Open it once and finish the **Standard** setup wizard. This installs the Android SDK and a Java JDK. |

You do **not** need an NVIDIA GPU, Docker or any paid service.

## 2. Unzip the project

Unzip `suno-saathi-ai.zip` to a short path with no spaces, for example `C:\suno-saathi-ai`. Long paths can break Android builds on Windows.

## 3. Run SETUP.bat

Double-click `SETUP.bat`. It checks your tools, installs the backend packages into `backend\.venv`, creates `backend\.env` with a random secret, sets up the database and installs the app's packages.

When it asks for a **Groq API key**:
- **Recommended:** open https://console.groq.com, sign up for free, go to **API Keys → Create API Key**, and paste the key. This turns on real AI conversations and Whisper speech recognition (Urdu supported). The free tier has per-minute and per-day limits; when you hit them, the app falls back to offline replies and says so.
- Or press **Enter** to start in **test mode** and add a key later (see section 6).

You can check everything at any time with `CHECK_ENVIRONMENT.bat`.

## 4. Start the backend

Double-click `START_BACKEND.bat`. A second window opens with the server; keep it open. The script waits until the server is healthy, then prints:
- whether the AI is in test mode,
- the addresses your phone can use (USB: `http://localhost:8000`; Wi-Fi: `http://<laptop-IP>:8000`).

API docs: http://127.0.0.1:8000/docs

## 5a. Run on your phone over USB (development)

1. On the phone, open **Settings → About phone** and tap **Build number** 7 times.
2. Go to **Settings → Developer options** and turn on **USB debugging**.
3. Connect the USB cable, unlock the phone and tap **Allow**.
4. Double-click `START_ANDROID.bat`.

The first build takes about 10–20 minutes on an i5 with 8 GB RAM; close Chrome to free memory. The script forwards the phone's `localhost:8000` to the laptop (`adb reverse`), so the app's default server address works.

## 5b. Build an installable APK

Double-click `BUILD_APK.bat`. It suggests your laptop's Wi-Fi address as the server address; press Enter to accept. The APK is written to `dist\SunoSaathiAI-1.0.0.apk`. Copy it to the phone and open it, allowing "Install unknown apps" if Android asks.

- The phone and laptop must be on the **same Wi-Fi**, and Windows Firewall must allow port 8000. Run `START_BACKEND.bat` once as Administrator to add the rule automatically.
- You can change the server address any time in the app under **Settings → Server**.
- **Cloud build alternative:** push the project to a GitHub repository, open **Actions → Build Android APK → Run workflow**, and download the APK from the run's artifacts. No local Android build is needed.
- The release APK is signed with the standard debug key, which is fine for personal use. For the Play Store, create your own keystore: https://reactnative.dev/docs/signed-apk-android

## 6. Configure AI providers (backend\.env)

Edit `backend\.env` in Notepad, then restart the backend. All keys stay on the laptop; none are put in the app.

```ini
# Real AI conversations (free Groq key)
LLM_PROVIDER=openai_compatible
LLM_API_KEY=gsk_...
LLM_MODEL=llama-3.3-70b-versatile

# Server speech recognition (Whisper; reuses LLM_API_KEY if STT_API_KEY is empty)
STT_PROVIDER=openai_compatible

# Assistant voices: edge_tts (free, needs internet) | disabled (phone voice)
TTS_PROVIDER=edge_tts
```

Other OpenAI-compatible options work with the same settings, such as OpenRouter's free models or a local Ollama server (`LLM_BASE_URL=http://localhost:11434/v1`, no key). A local model needs a lot of RAM, so a 3B model is the most an 8 GB laptop can handle.

### Voice cloning

| `CLONE_PROVIDER` | Cost | Urdu quality | Notes |
|---|---|---|---|
| `test` (default) | free | — | The full workflow runs, but speech uses a standard voice labelled "not a clone". |
| `http_endpoint` | free (Colab/Kaggle GPU) | limited unless you use an Urdu fine-tune | Run `scripts/voice_server/server.py` on a GPU. See [scripts/voice_server/README.md](../scripts/voice_server/README.md). |
| `gradio_space` | free | weak | Experimental public Hugging Face Space: shared, queued, may sleep, API can change. Needs `pip install gradio_client`. |
| `elevenlabs` | paid plan | good | Set `ELEVENLABS_API_KEY`. |

No engine copies a voice perfectly. Clean recordings, 10–60 seconds per clip, with transcripts give the best results.

## 7. Daily use

1. `START_BACKEND.bat`
2. Open the app on the phone. For USB development, also run `START_ANDROID.bat` so Metro starts.
