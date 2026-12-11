# Optional: free GPU voice-cloning server (F5-TTS)

Your laptop has no NVIDIA GPU, so real voice cloning runs on a free GPU notebook such as Google Colab (T4) or Kaggle (P100/T4). Free sessions stop after a few hours. When that happens, start the server again and update the URL.

## Google Colab steps

1. Go to https://colab.research.google.com, start a new notebook, and choose **Runtime → Change runtime type → T4 GPU**.
2. Upload `server.py` (Files panel), then run:

```python
!pip -q install f5-tts fastapi uvicorn python-multipart
import os, secrets, subprocess
os.environ["VOICE_SERVER_TOKEN"] = TOKEN = secrets.token_urlsafe(24)
print("TOKEN:", TOKEN)
subprocess.Popen(["python", "server.py"])
!wget -q https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 -O cloudflared && chmod +x cloudflared
!./cloudflared tunnel --url http://localhost:7861
```

3. Copy the `https://….trycloudflare.com` address that appears.
4. In `backend\.env` on your laptop:

```ini
CLONE_PROVIDER=http_endpoint
CLONE_ENDPOINT_URL=https://xxxx.trycloudflare.com
CLONE_ENDPOINT_TOKEN=<the TOKEN printed above>
```

5. Restart the backend, then in the app open Voice Studio → your profile → **Process again**.

## Urdu quality

The official F5-TTS checkpoints are trained on English and Chinese, so they read Urdu poorly. For better Urdu, load a community multilingual or Urdu fine-tune by setting `F5_CKPT_FILE` and `F5_VOCAB_FILE` before starting the server, and check that checkpoint's licence. ElevenLabs (`CLONE_PROVIDER=elevenlabs`, paid) currently gives the best Urdu cloning quality.

## Licence

F5-TTS code is MIT, but the official pretrained weights are **CC-BY-NC 4.0**: personal and non-commercial use only.
