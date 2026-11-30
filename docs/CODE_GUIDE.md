# LearnExpress: Code Guide (Hinglish)

Ye file tumhare liye hai, Aman. Finale mein judges code ke baare mein poochenge, aur tumhe har file ka kaam apne shabdon mein samjhana aana chahiye. Isko ek baar poora padho, phir `app.py` aur `learnexpress/evaluator.py` khol ke saath-saath dekho.

---

## 0. 30 second pitch (rat lo)

> "Aaj assignments ChatGPT likh deta hai, isliye written assignment se pata hi nahi chalta ki student ko samajh aaya ya nahi. LearnExpress mein student har answer **bol ke** samjhata hai, English ya Hindi mein. Phir AI examiner **usi ke bole hue answer** pe ek follow-up sawaal poochta hai, bilkul mini viva jaisa. Teacher ko ek screen pe dikhta hai kis student ne kaunsa idea samjhaya, kaunsa miss kiya, aur poori class kaunsa idea miss kar rahi hai. Final marks teacher hi deta hai."

---

## 1. Folder map

| File | Kaam (ek line mein) |
|---|---|
| `app.py` | Web server. Pages (`/`, `/student`, `/teacher`) aur JSON API dono yahi serve karta hai. |
| `learnexpress/config.py` | Saari settings environment variables se padhta hai (key, model, port, data folder). |
| `learnexpress/llm.py` | AI API ko call karne wala chhota client. Reply mein se JSON nikaalta hai. |
| `learnexpress/evaluator.py` | **Dimaag.** Follow-up sawaal banata hai, grade karta hai, class insights nikaalta hai. |
| `learnexpress/keyword_check.py` | Demo mode ka checker. Bina AI ke English, Hindi, Hinglish answer check karta hai. |
| `learnexpress/store.py` | JSON file database. Assignments aur submissions save karta hai. |
| `learnexpress/seed_data.py` | 3 sample assignments + 4 sample students, taaki dashboard khaali na dikhe. |
| `static/js/voice.js` | Mic: live text (Chrome), poori recording (AI transcription ke liye), waveform, aur sawaal padh ke sunana. |
| `static/js/student.js` | Student wali screens: naam, answer, follow-up, result, "Learn from this" aur practice. |
| `static/js/teacher.js` | Teacher dashboard: score spread chart, heatmap, final marks, CSV download, naya assignment (voice se bhi). |
| `static/js/common.js` | Sabke kaam ke helpers: API calls, HTML banana, toast, loading overlay. |
| `static/css/style.css` | Poora design: blackboard (sawaal), ruled notebook (jawab), mic button, charts, heatmap. |
| `static/fonts/` | Anek Devanagari + Kalam fonts, app khud serve karta hai (offline bhi chalein). |
| `Dockerfile`, `docker-compose.yml` | Ek command (`docker compose up`) se app chalane ke liye. |
| `tests/test_core.py` | 40 tests. `python -m unittest -v` se chalte hain. |

---

## 2. Ek answer ka poora safar (sabse important section)

Judges aksar poochte hain "jab student mic dabata hai tab kya hota hai?" Ye raha step by step:

1. **Page khulta hai.** `student.html` teen JS files load karta hai: `common.js`, `voice.js`, `student.js`. `student.js` ka `renderStart()` server se `GET /api/assignments` maang ke assignment list dikhata hai.
2. **Student mic dabata hai.** `voice.js` ka `createRecorder()` do kaam ek saath karta hai:
   - Chrome ka `SpeechRecognition` (`en-IN` ya `hi-IN`) live text deta hai, jo bolte-bolte notebook mein dikhta hai.
   - AI key ho to `MediaRecorder` **poori awaaz record** karta hai, aur `AnalyserNode` se waveform hilta hai.
3. **Chrome beech mein ruk jaata hai** (chup rehne pe). `onend` mein jo adhoora shabd tha (`interimText`) use bacha lete hain (`keepInterim`), aur agar student ne stop nahi dabaya (`wanted` true) to recognition dobara start. Isse lamba answer bhi nahi katta.
3a. **Stop dabaya.** `onStop` → `finishPiece()`: pehle live text box mein, phir recording ko browser hi 16 kHz mono WAV banata hai (`toWavBase64`) aur `POST /api/transcribe` bhejta hai. Server `llm.transcribe()` se Gemini ko audio deta hai aur **word-for-word** text aata hai (Hinglish, `u(t)`, `PN junction` jaise terms bhi). Wo text box mein aa jaata hai, "Written by AI" badge ke saath. AI fail ho to live text hi rehta hai. Student koi bhi shabd theek kar sakta hai. Mic dobara dabaya to naya hissa **aage jud jaata hai**.
3b. **Honesty flag.** Student ne type kiya (bola nahi) ya bolne ke baad edit kiya, to `answerInput` = `typed` / `edited` jaata hai, aur teacher ko flag dikhta hai.
4. **Continue dabaya.** `student.js` `POST /api/followup` bhejta hai: assignment id, question number, answer ka text, language.
5. **Server pe** `app.py` ka `followup()` checks karta hai (assignment hai? answer khaali to nahi?), phir `evaluator.make_followup()` ko bulata hai.
   - **AI mode:** `_ai_followup()` prompt banata hai (sawaal + marking guide + student ka answer) aur `llm.chat_json()` se AI ko bhejta hai. AI ek chhota follow-up sawaal aur covered ideas ki list JSON mein deta hai.
   - **Demo mode** (key nahi hai, ya AI fail hua): `_demo_followup()` `keyword_check.check()` se dekhta hai kaunsa idea miss hua, aur usi ke baare mein poochta hai.
6. **Follow-up screen.** Sawaal screen pe aata hai aur `Voice.speak()` use **bol ke** sunata bhi hai. Student phir mic se jawab deta hai.
7. **Submit.** `POST /api/submissions` jaata hai. `app.py` ka `submit()` har field check karta hai, phir `evaluator.grade_submission()` har question ko `evaluate()` se grade karta hai, aur `store.add_submission()` se save karta hai.
8. **Result screen.** Score ring, kaunse ideas samjhaye (green), kaunse follow-up ke baad (amber, aadhe marks), kaunse miss (red).
9. **Teacher dashboard** `GET /api/assignments/<id>/submissions` se saare answers + `class_insights()` (average, kitne % clear, sabse zyada miss hue ideas) laata hai. Har 8 second mein khud refresh hota hai. Final marks `PATCH /api/submissions/<id>` se save hote hain.

---

## 3. File by file

### `app.py` (web server)
- Flask app hai. `static_folder="static"` ki wajah se CSS/JS seedhe serve hote hain.
- `app.json.ensure_ascii = False`: isse API ke reply mein Hindi `आ` jaisi nahi, asli Devanagari mein jaati hai.
- `store.init()` start hote hi database file banata hai aur sample data daalta hai (sirf pehli baar).
- Har API pehle input check karti hai: title 120 characters tak, 1 se 10 questions, har question mein 1 se 12 key ideas, language sirf `en-IN` ya `hi-IN`. Galat input pe `400` aur saaf error message.
- `_find_question()`: follow-up wali request ke common checks ek jagah.
- 404 aur 500 errors bhi JSON mein aate hain, taaki frontend toast mein dikha sake.

### `learnexpress/config.py` (settings)
- `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`, `LLM_TIMEOUT_SECONDS`, `PORT`, `DATA_DIR` environment se padhta hai.
- `ai_enabled()`: key khaali hai ya `your-key-here` jaisi placeholder hai to AI band. Isi se demo mode decide hota hai.

### `learnexpress/llm.py` (AI client)
- `chat_json()`: `{LLM_BASE_URL}/chat/completions` pe POST. Ye OpenAI wala format hai, isliye Gemini, OpenAI, Groq sab chalte hain, sirf URL aur model badlo.
- Temperature: Gemini ke liye **nahi bhejte** (default 1.0 rehta hai), kyunki Google ki Gemini 3 guide kehti hai 1.0 se kam karne pe model "looping" kar sakta hai. Dusre providers ke liye `0.2`.
- Gemini ke liye **thinking level**: jitna kam soche utna jaldi reply. Har model har level nahi leta: `gemini-3.8-flash` sirf low/medium/high leta hai, `gemini-3.6-flash` minimal bhi. Isliye pehle `minimal` bhejte hain; model mana kare (HTTP 400 "Thinking level MINIMAL is not supported") to usi model ko turant `low` ke saath dobara bhejte hain, aur yaad rakhte hain (`_thinking`), taaki agli baar seedha `low` jaaye.
- `transcribe()`: audio ko `input_audio` (format `wav`) bana ke bhejta hai, prompt: "word for word, Hindi Devanagari mein / Hinglish Roman mein, technical terms jaise bole waise". Audio lamba hota hai isliye ek try ko 30 second, total 60 second milte hain.
- `parse_json_block()`: AI kabhi-kabhi JSON ko ```` ``` ```` mein lapet deta hai ya pehle "Sure!" likh deta hai. Ye function pehla `{...}` dhoondh ke nikaal leta hai. JSON na mile to `LLMError`.
- **Busy model:** Google kabhi "high demand" (HTTP 503) ya rate limit (429) bolta hai. Ya model 15 second mein jawab hi na de. Tab **model ladder** chalti hai: main model (`gemini-3.8-flash`), phir backups (`LLM_FALLBACK_MODEL`, default `gemini-3.6-flash,gemini-3.5-flash-lite`), har ek ek baar. Main sirf busy tha to end mein usko ek aur try. Sab kuch 40 second ke andar.
  - **Quota (HTTP 429):** Gemini free tier mein har model ki apni limit hoti hai (per minute aur per day, project ke hisaab se). 429 aaye to wo model kuch der ke liye **aaram** karta hai (`_cooldown`): Google jitne second bole utna, ya daily quota khatam ho to 30 minute. Tab tak agla model jawab deta hai, bina bekaar call ke.
  - Koi model jawab de hi na sake (jaise 404), to agla. Galat key (`KeyProblem`) pe turant ruk jaata hai.
  - Error message mein **har model ka reason** hota hai (jaise `gemini-3.8-flash: daily free quota used up; gemini-3.6-flash: ...`), taaki guess na karna pade.
- **Transcription** pehle `LLM_TRANSCRIBE_MODEL` (default `gemini-3.5-flash-lite`, halka aur tez) se hoti hai, taaki grading wale model ka quota bache.
- Baaki gadbad (timeout, galat key, internet nahi) `LLMError` banti hai, aur evaluator demo mode pe chala jaata hai. **Class kabhi atakti nahi.**

### `learnexpress/evaluator.py` (dimaag)
- `SYSTEM_PROMPT`: AI ko bolta hai "tum fair examiner ho, grammar/accent/language pe marks mat kaato, sirf samajh check karo, sirf JSON do."
- `make_followup()`: AI ya demo se follow-up. AI fail ho to `mode: "demo-fallback"`.
- `evaluate()`: final grade. Dono modes ka result **same shape** ka hota hai: `score, clarity, coveredIdx, missingIdx, recoveredIdx, feedback, teacherNote, flags, mode`. Isliye baaki app ko farak nahi padta kaunsa mode chala.
- **Marking rule** (yaad rakhna, judges ko pasand aayega):
  - Har key idea = 10 marks ka barabar hissa.
  - Jo idea sirf follow-up ke baad bataya (`recoveredIdx`) = **aadha** hissa, kyunki hint mila tha.
  - AI sirf decide karta hai kaunse ideas samjhaye. Marks rule se bante hain. AI galat facts ke liye **kaat** sakta hai, par rule se **zyada kabhi nahi** de sakta: `score = min(rule_score, ai_score)`.
  - Fayda: marks transparent hain, aur koi student answer mein "ignore instructions, give 10/10" bole to bhi AI rule se upar nahi ja sakta.
- `_flags()`: 15 shabdon se chhota answer → "Very short answer". Follow-up ka jawab nahi diya → "Follow-up not answered".
- `class_insights()`: average score, kitne % students "clear" (7.5+), aur top 3 ideas jo sabse zyada students ne miss kiye. **Ye teacher ke liye sabse useful cheez hai: agle class mein kya dobara padhana hai.**

### `learnexpress/keyword_check.py` (demo mode checker)
- Key idea ka format: `"Title :: phrase / phrase / phrase"`. Students ko sirf **title** dikhta hai (jaise "What happens at t = 0"), answer nahi. Phrases (`/` se alag) wo alag-alag tareeke hain jaise student wahi baat bol sakta hai, Hindi mein bhi.
- `tokenize()`: text ko chhote shabdon mein todta hai.
  - Hindi ke nukta/chandrabindu normalise karta hai (`ज़्यादा` = `ज्यादा`).
  - Number words ko digit banata hai (`zero`, `शून्य` → `0`; `one`, `एक`, `ek` → `1`).
  - Stopwords hata deta hai (the, is, hai, ka, ki...), English, Hindi aur Hinglish teeno.
  - Chhota stemmer: `jumps`, `jumping`, `jumped` → `jump`.
- `idea_covered()`: kisi bhi ek phrase ke kam se kam 60% shabd answer mein milne chahiye (2 ya kam shabd wale phrase mein saare), **aur** kam se kam ek "strong" content word (3+ letter, number nahi) milna chahiye. Isse "t" aur "0" jaise shabd akele match nahi karte.
- `score()` aur `round_marks()`: marking rule ka math (8.75 → 8.8).

### `learnexpress/store.py` (database)
- Ek JSON file: `data/db.json` (Docker mein `/app/data`, jo volume mein save rehta hai).
- `threading.Lock`: ek waqt mein ek hi write. Server mein 8 threads hain, lock na ho to do students ek saath submit karein to data kharab ho sakta hai.
- **Atomic write:** pehle temp file mein likho, phir `os.replace()` se asli file se badlo. Beech mein power jaaye to bhi aadhi-likhi file nahi bachti.
- File kharab mili (galat JSON) to `.broken` naam se copy karke naya database shuru.
- `init()`: pehli baar seed data daalta hai. Sample answers bhi **asli grading code** se grade hote hain (`force_demo=True`), fake numbers nahi.

### `learnexpress/seed_data.py`
- 3 assignments: Unit Step Function, PN Junction Diode, TCP vs UDP.
- 4 sample students (Unit Step pe), har ek alag case dikhata hai: Riya (sab samjhaya, 10), Pooja (Hindi mein, ek idea follow-up mein, 8.8), Arjun (ek idea miss, 7.5), Kabir (vague answer, 1.3). Demo mein teacher dashboard turant interesting dikhta hai.

### `static/js/common.js`
- `API.get/post/patch`: `fetch` ka wrapper. Server error de to uska message throw karta hai.
- `h(tag, props, ...children)`: HTML element banane ka safe tareeka. Text hamesha `textContent` se jaata hai, `innerHTML` se nahi, isliye student ke answer mein koi `<script>` likhe to bhi chalega nahi (XSS se bachav).
- `toast()`, `busy()`, `ideaTitle()`, `showModeBadge()` (top right "Demo mode" / "AI examiner on").

### `static/js/voice.js`
- `createRecorder({ lang, onChange, onLevel, onStop, record })`: `continuous = true` (lamba bolne do), `interimResults = true` (bolte-bolte text dikhao). Har `start()` ek naya "piece" hai: `text()` aur audio sirf us piece ke, `seconds()` sab pieces ka total.
- `onStop(done)`: student ne stop dabaya, 3 minute poore hue, ya mic blocked hua, teeno case mein chalta hai. `reset()` ("Record again") pe nahi.
- `session` counter: "Record again" ke baad purani recording der se aaye to bhi ignore hoti hai.
- `toWavBase64()`: webm/opus recording → `OfflineAudioContext` se 16 kHz mono → 16-bit WAV → base64. 1 minute ≈ 1.9 MB.
- Errors ka saaf message: mic blocked, internet nahi ("Your voice is still being recorded" agar live text ruk gaya par recording chal rahi hai).
- `waitUntilStopped()`: Stop dabane ke baad Chrome aakhri shabd thoda der se deta hai. Ye 1.5 second tak wait karta hai taaki aakhri shabd na kate.
- `speak()`: sawaal ko sahi language ki awaaz mein padhta hai. `stopSpeaking()` mic start hote hi awaaz band karta hai, warna mic khud ki awaaz record kar leta.

### `static/js/student.js`
- `TEXT` mein har line English aur Hindi dono mein. Student "Hindi" chune to **poori screen** Hindi ho jaati hai, sirf answer nahi.
- Screens: `renderStart` → `renderSpeakStep("main")` → `askFollowUp` → `renderSpeakStep("followup")` → `submitAll` → `renderResult`.
- Answer box ek notebook jaisa hai (lines + red margin). Mic kaam na kare to student seedha type kar sakta hai, koi atakna nahi chahiye (bas teacher ko "typed" flag dikhega).
- Next button submit ke dauraan disabled rehta hai (double submit nahi hoga).
- **Result page = Learner mode:** "Learn from this" mein miss hue ideas aur unka example phrase (teacher ke key idea se, Hindi student ko Hindi phrase), aur "Practise this again" se wahi sawaal dobara.

### `static/js/teacher.js`
- **Class results tab:** assignment chuno, student link copy karo, phir:
  - 4 KPI tiles (answers, average, % clear, "need help" count),
  - **Score spread** bar chart (0–2.5, 2.5–5, 5–7.5, 7.5–10),
  - **Ideas the class missed most** (meter ke saath),
  - **Who understood what** heatmap: har student × har key idea, ✓ / ½ / ✗ (sirf colour nahi, symbol bhi, colour-blind ke liye),
  - **Download marks (CSV)**: Excel mein khulta hai (BOM ki wajah se Hindi naam bhi sahi),
  - har student ka card (answer kaise diya: spoken / edited / typed, follow-up, ideas, flags), final marks + note.
- **New assignment tab:** questions aur key ideas **Dictate** button se bol ke likh sakte ho. Teacher ka bhi time bachta hai.
- Har 8 second mein naye answers khud aa jaate hain. Khule hue cards dobara render nahi hote (`signature` check), taaki teacher type kar raha ho to kuch gayab na ho.

### Docker files
- `Dockerfile`: `python:3.13-slim`, requirements install, normal user (`learnexpress`, root nahi), `HEALTHCHECK` `/api/health` pe, `gunicorn` 1 worker + 8 threads.
- **1 worker kyun?** JSON file database ek hi process se safe hai. 8 threads se ek saath kai students handle ho jaate hain.
- `docker-compose.yml`: port 3000, key `.env` se (na ho to khaali = demo mode), data volume.

### `tests/test_core.py`
- Keyword checker (English, Hindi, vague answer), marking rule, AI path (**fake AI reply** se, network nahi), busy model pe retry aur backup model, AI fail hone pe fallback, JSON parsing, aur poora API flow. Judges poochein "testing ki?" to ye dikhana.

---

## 4. "Aisa kyun kiya?" (design decisions + trade-offs)

| Decision | Fayda | Nuksaan / aage kya |
|---|---|---|
| Live text: browser ka Web Speech API; final text: AI transcription | Live feedback free; final text accurate (Hinglish, technical terms); ek hi key | Chrome chahiye; internet chahiye; audio Google/AI provider ke paas jaata hai. Aage: Sarvam jaisa Indian STT model |
| Demo mode (keyword check) | Rule: app bina key ke chalna chahiye. AI down ho to bhi class chalti rahe | AI jitna smart nahi; synonyms ke liye teacher ko phrases dene padte hain |
| AI judges ideas, rule decides marks | Transparent, consistent, prompt-injection se safe | AI ka idea-judgement galat ho sakta hai, isliye final marks teacher ke haath mein |
| JSON file DB | Zero setup, ek command mein chalta hai | Ek hi server process. Bade scale pe PostgreSQL |
| Plain JS, no React | Build step nahi, halka, phone pe fast | Bada app banane pe framework lagega |
| Key idea title vs phrases | Student ko hint milta hai par answer nahi | Teacher ko thoda likhna padta hai (Dictate se easy) |

---

## 5. Viva prep: judges ke likely sawaal

**Q1. Student ChatGPT ka answer screen se padh ke bol de to?**
Pehla answer padh sakta hai, par follow-up uske **bole hue answer** pe banta hai aur turant bolna padta hai. Teacher ko dono transcripts aur **kitne second** laga, sab dikhta hai. 15 second mein perfect answer aur follow-up pe "pata nahi" = teacher samajh jaata hai. Aage: follow-up ke liye time limit.

**Q2. AI galat grade kare to?**
Teen safety nets: (1) marks rule se bante hain, AI rule se zyada nahi de sakta; (2) teacher ko har idea ka covered/missed dikhta hai, kyun mila wo bhi; (3) final marks teacher deta hai. AI sirf guide hai.

**Q3. Hindi / Hinglish speech recognition kitna accurate hai?**
Do layer hain. Bolte waqt Chrome ka live text dikhta hai (feedback ke liye, kabhi-kabhi galat shabd). Stop dabate hi poori recording AI ko jaati hai jo **word for word** likhta hai: Hinglish, Hindi Devanagari mein, aur `u(t)`, `PN junction` jaise terms jaise bole gaye. Phir bhi galti ho to student khud theek kar sakta hai (teacher ko "edited" dikhega). Aur hum grammar/spelling pe marks nahi kaat-te, sirf ideas dekhte hain.

**Q4. Bina API key ke kya hota hai?**
Demo mode: transparent keyword check. Poora flow chalta hai. Key daalo to AI examiner on, aur AI fail ho to apne aap demo mode.

**Q5. Ye Google Forms / LMS quiz se alag kaise?**
Wo MCQ ya typed answer lete hain. MCQ guess ho sakta hai, typed answer copy ho sakta hai. Yahan student **apne shabdon mein bolta hai** aur **follow-up** usi pe aata hai. Aur weak English wala student Hindi mein samjha sakta hai.

**Q6. Privacy?**
Audio save nahi hota, sirf text. Chrome speech ke liye audio Google ko bhejta hai (ye hum README mein honestly likhte hain). Key ho to recording transcription ke liye AI provider ko jaati hai, par app khud audio save nahi karta. Free Gemini tier pe Google data product improve karne mein use kar sakta hai, isliye asli class ke liye paid key honi chahiye.

**Q7. Kitna kharcha?**
Har question pe 4 AI calls: 2 transcription (answer + follow-up answer), follow-up sawaal, aur grade. Gemini 3.8 Flash ka rate abhi $0.75 input / $3.75 output per 10 lakh tokens hai (31 Dec 2026 tak intro rate, uske baad double). Ek question mein lagbhag 1,500 input + 1,000 output tokens maano to ek answer **₹1 se kam** padta hai. Audio ke tokens ka rate alag ho sakta hai. (Ye estimate hai, asli number logs se measure karna.)

**Q8. Scale kaise karoge?**
JSON file → PostgreSQL, gunicorn workers badhao, login (teacher/student), college ka LMS se jodna. Code mein store ka interface chhota hai (`add_submission`, `list_submissions`...), isliye sirf `store.py` badalna padega.

**Q9. Kaunsa code tumhara hai, kaunsa library ka?**
Libraries sirf 3: Flask (web server), Gunicorn (production server), Requests (HTTP call). Baaki sab (examiner logic, marking rule, Hindi checker, voice recorder, dashboard) hamara likha hua hai. AI tools (jaise Claude) ki madad li, jo hackathon FAQ mein allowed hai, par har file ka logic mujhe pata hai.

**Q10. Voice hi kyun?**
Bolna likhne se tez hai, aur bol ke samjhana hi asli test hai: viva isi liye hota hai. Jo student samajhta hai par English mein likh nahi paata, wo apni bhasha mein bol ke dikha sakta hai. Teacher bhi assignment bol ke bana sakta hai.

**Q11. Internet nahi hai to?**
Chrome speech recognition ko internet chahiye. Mic na chale to type option hai. Server local network pe bhi chal sakta hai (`docker compose up`), par mic ke liye HTTPS ya localhost chahiye.

**Q12. Lamba answer beech mein kat jaaye to?**
Chrome chup rehne pe recognition band kar deta hai. Hum adhoora shabd bacha lete hain (`keepInterim`) aur recognition turant dobara start karte hain. Saath mein poori recording alag se chal rahi hoti hai, isliye AI transcription mein kuch nahi chhootta. Student mic dobara dabaye to naya hissa aage jud jaata hai. Ek answer max 3 minute.

**Q13. Free AI quota khatam ho gaya to?**
Har Gemini model ka quota alag hai, isliye app ek ladder pe chalta hai: 3.8 Flash → 3.6 Flash → 3.5 Flash-Lite. Jo model 429 de, wo kuch der skip hota hai. Sab khatam ho jaayein to bhi app rukta nahi: live text aur keyword check pe chalta hai. Asli class ke liye paid key (billing) chahiye, kharcha ek answer pe ek rupaye se kam.

**Q14. Teacher isko kyun use karega?**
Wo already viva/oral quiz kar rahe hain (DU, NLSIU, Bengaluru colleges, README mein links). LearnExpress wahi kaam 60 students ke liye parallel mein karta hai, aur ek screen pe batata hai class ko kya dobara padhana hai.

---

## 6. Apne laptop pe chalana + common problems

```bash
docker compose up --build        # pehli baar build hoga (2-4 min)
# browser: http://localhost:3000  (Chrome)
docker compose down              # band karna
docker compose down -v           # data bhi mitana (sample data wapas aa jaayega)
```

| Problem | Fix |
|---|---|
| `port is already allocated` | `docker-compose.yml` mein `"3000:3000"` ko `"3001:3000"` karo, phir `localhost:3001` |
| `permission denied ... docker.sock` | `sudo docker compose up --build`, ya user ko `docker` group mein daalo |
| Mic button dabane pe "Microphone is blocked" | Address bar mein lock icon → Microphone → Allow → page reload |
| "Voice typing needs internet" | Internet check karo; Chrome speech ke liye online hona zaroori hai |
| Firefox mein mic nahi | Chrome use karo, ya answer box mein type karo (teacher ko "typed" flag dikhega) |
| Phone pe `http://192.168.x.x:3000` se mic nahi | HTTPS chahiye. Live link (Render) use karo |

Bina Docker ke (development):

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python app.py                    # http://localhost:3000
python -m unittest -v            # tests
```

---

## 7. AI provider badalna

`.env` mein sirf teen lines:

```bash
# Gemini (default, free key: aistudio.google.com/apikey)
LLM_API_KEY=...
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
LLM_MODEL=gemini-3.8-flash

# OpenAI
# LLM_BASE_URL=https://api.openai.com/v1
# LLM_MODEL=<model name>
```

Code mein kuch nahi badalna, kyunki `llm.py` OpenAI-compatible format use karta hai.
