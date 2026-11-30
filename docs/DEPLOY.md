# Live link on Render (free, about 10 minutes)

A live HTTPS link lets judges try the AI examiner without installing anything. The microphone only works on HTTPS (or localhost), and Render gives you HTTPS automatically.

## Steps

1. **Push this repo to GitHub** (public). Make sure `.env` is not in it: `git status` should never show `.env`.
2. **Get a free Gemini API key:** https://aistudio.google.com/apikey → Create API key. Copy it.
3. **Create the service:** https://dashboard.render.com → **New** → **Web Service** → connect your GitHub → pick the `learnexpress` repo.
   - Language / Runtime: **Docker** (Render finds the `Dockerfile` by itself)
   - Instance type: **Free**
   - Environment variables → **Add**:
     - `LLM_API_KEY` = your Gemini key
     - (optional) `LLM_MODEL` = `gemini-3.8-flash`
   - Advanced → Health check path: `/api/health`
   - Do **not** set `PORT`. Render sets it, and the container already listens on it.
4. Click **Deploy**. The first build takes a few minutes.
5. Open `https://<your-service>.onrender.com` in Chrome. The badge at the top right must say **AI examiner on**. Do one full student answer to check.
6. Add the link at the top of `README.md`, under the title:

   ```markdown
   **Live demo:** https://<your-service>.onrender.com (use Google Chrome)
   ```

## Know these before the judges open it

- **It sleeps.** A free Render service spins down after 15 minutes without visitors. The next visit wakes it up, which can take up to a minute. Open the link yourself a few minutes before any demo.
- **Data resets.** The free plan has no permanent disk, so answers disappear when the service sleeps or redeploys. The sample assignments and sample students come back automatically, so the dashboard is never empty.
- **Keep the key secret.** The key lives only in Render's environment settings. Never commit it, never paste it in the README, the video or the deck.
- **Free Gemini tier:** Google may use free-tier requests to improve its products. Use the sample assignments for the demo, not real students' data.
