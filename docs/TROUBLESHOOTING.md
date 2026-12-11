# Troubleshooting

## Setup

| Problem | Fix |
|---|---|
| "running scripts is disabled on this system" | Use the `.bat` files. They run PowerShell with `-ExecutionPolicy Bypass` for that one script only. |
| Python not found | Reinstall Python 3.12 and tick **Add python.exe to PATH**, then open a new window. |
| `pip install` fails with SSL or timeout errors | Check the internet connection and run `SETUP.bat` again. It is safe to run more than once. |
| `npm ci` fails | Delete `android-app\node_modules` and run `SETUP.bat` again. |

## Backend

| Problem | Fix |
|---|---|
| START_BACKEND says "did not start" | Read the backend window, or `backend\data\logs\backend.log`. Port 8000 is often already in use: close the other program or restart the laptop. |
| "TEST MODE" banner | No AI key is set. Add `LLM_PROVIDER=openai_compatible` and `LLM_API_KEY=...` in `backend\.env` and restart the backend. |
| "free AI quota is temporarily used up" | Groq's free-tier limit was reached. Wait a minute (per-minute limit) or until tomorrow (daily limit). The app answers offline meanwhile. |
| "Voice service unavailable" | edge-tts needs internet on the laptop. The app uses the phone's voice instead. Set `TTS_PROVIDER=disabled` to always use the phone. |
| Voice upload says "unreadable" or "corrupted" | The file is damaged or isn't really audio. Re-export it as MP3, M4A or WAV. |
| "Very little speech was detected" | Record in a quiet room, closer to the microphone, for 10–60 seconds. |
| Processing failed: "Could not reach the voice cloning server" | Your Colab/Kaggle server stopped. Restart it and update `CLONE_ENDPOINT_URL`. |

## Phone and app

| Problem | Fix |
|---|---|
| App shows **Offline** over USB | Run `START_ANDROID.bat` again, which re-applies `adb reverse`. Or run `adb reverse tcp:8000 tcp:8000` yourself. |
| App shows **Offline** over Wi-Fi | Phone and laptop must be on the same network. Use the IP that START_BACKEND prints, check that the Windows Firewall allows port 8000 (run START_BACKEND once as Administrator), and turn off "AP/client isolation" on the router if it has it. |
| "No authorized phone found" | Unlock the phone and accept the USB debugging prompt. Try another cable or USB port, and choose "File transfer" mode. |
| Red error screen "Unable to load script" | Metro isn't running. Keep the Metro window from START_ANDROID open, or use the APK. |
| Microphone does nothing | Allow microphone permission: Settings → Apps → Suno Saathi AI → Permissions. |
| Voice input says it needs internet | Install offline speech: Settings → Google → Voice → Offline speech recognition. Or type, or set `STT_PROVIDER=openai_compatible` on the server. |
| Reminders late or missing | Allow notifications and "Alarms & reminders" for the app, and turn off battery optimization for Suno Saathi (Settings → Battery). |
| Hands-free stops after a while | Android limits background listening. Keep the app open, or use tap-to-talk. |

## Android build (Gradle)

| Problem | Fix |
|---|---|
| "SDK location not found" | Run `SETUP.bat` after installing Android Studio. It writes `android\local.properties`. |
| "You have not accepted the license agreements" | Android Studio → Settings → Languages & Frameworks → Android SDK → SDK Tools: install **Android SDK Command-line Tools**, then run `%LOCALAPPDATA%\Android\Sdk\cmdline-tools\latest\bin\sdkmanager --licenses` and answer `y`. |
| Out of memory, or the build is very slow | Close Chrome and Android Studio. The project already limits Gradle to 2 workers. Use `BUILD_APK.bat` (arm64 only). |
| "Filename longer than 260 characters" | Move the project to a short path such as `C:\suno-saathi-ai`. |
| Kotlin or AGP error mentioning a Java version | Use the JDK that ships with Android Studio: `set JAVA_HOME=C:\Program Files\Android\Android Studio\jbr`. |
| Still failing | Build in the cloud: push to GitHub and run the **Build Android APK** workflow (see SETUP.md 5b). |

## Resetting

- Delete `backend\data` to start with an empty database. This permanently deletes all server data.
- In the app, Settings → **Clear offline cache** clears the cached lists on the phone.
