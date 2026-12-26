# Putting it online, or running it offline

## A live link on Render (free, about 10 minutes)

The microphone only works on HTTPS or localhost, and Render gives you HTTPS by itself.

1. **Push this repository to GitHub.** Check that no `.env` file is in it.
2. **Get a free Gemini key** at https://aistudio.google.com/apikey.
3. **Create the service:** https://dashboard.render.com, **New**, **Web Service**, pick the repository.
   - Runtime: **Docker**. Instance type: **Free**.
   - Environment variable: `LLM_API_KEY` = your key. Do not set `PORT`; Render does.
   - Advanced, Health check path: `/api/health`
4. **Deploy.** The first build takes a few minutes, because it also downloads the voice model (40 MB).
5. **Check it:** `python tools/check_site.py https://<your-service>.onrender.com` walks through one viva and says what works. The last lines tell you whether the AI or the rules read the answers.

If the service exists already, a push to `main` is enough. Render builds the new version and switches over only when it is healthy.

### What to know about the free plan

- **It sleeps.** After 15 minutes without visitors the service stops, and the next visit waits about a minute. Open the link yourself a few minutes before you show it to someone.
- **Data is not kept.** The free plan has no permanent disk, so answers disappear when the service sleeps or is deployed again. Every visitor gets a fresh practice class, so the pages are never empty. For a real class use a paid plan with a disk and set `DATA_DIR` to its folder.
- **It is small:** 512 MB of memory and a tenth of a CPU. The app with the voice check needs about 290 MB. Offline speech to text does not fit; it needs a real computer.

### What to know about the free Gemini quota

- Each model has its own daily limit. In December 2026 that was 20 calls a day for the Flash models and 500 for the Flash-Lite models. One viva needs about three calls for reading and three for speech to text.
- The app starts with the best model and moves on by itself when one is used up: `gemini-3.8-flash`, `gemini-3.6-flash`, `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`, then the rule reader.
- Google may use what it receives on the free plan to improve its products. For real students use a paid key, or run it offline.
- The key belongs in Render's settings only. Never put it in a file, a screenshot or a video.

## Offline, on a laptop or a Raspberry Pi

Nothing leaves the machine in this mode.

```bash
OFFLINE=1 docker compose up --build
```

This downloads two speech models (1 GB) once. They need about 1.2 GB of memory for each language in use.

Without Docker:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-edge.txt
python tools/get_models.py --speech
python app.py
```

Open http://localhost:3000. The badge at the top says **Offline examiner**. Good to know:

- **Hinglish:** choose *हिंदी / Hinglish* on the start page. The English model writes nonsense when it hears Hindi.
- With a key and the models together, the cloud does the work and the models step in when it fails. `SPEECH=edge` keeps all audio on the machine even with a key.
- Phones in the same Wi-Fi can open `http://<address of the computer>:3000`, but browsers allow the microphone only on HTTPS or localhost. For a classroom, put a small HTTPS proxy such as Caddy in front of it.

The offline mode was measured on two cores of a PC processor (see [`eval/RESULTS.md`](../eval/RESULTS.md)), not on a Raspberry Pi. To measure your own machine, save a recording on the *How it works* page and run `python -m learnexpress.speech me.wav`.
