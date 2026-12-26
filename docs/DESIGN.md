# How it works, and why it was built this way

This is the technical tour. It follows one spoken answer from the microphone to the marks. Every number here comes from a script in [`eval/`](../eval), explained in [`eval/RESULTS.md`](../eval/RESULTS.md).

```mermaid
flowchart LR
    M[Microphone<br/>16 kHz] --> V[Speech detector<br/>C, in the browser]
    V -->|speech only| T[Speech to text<br/>cloud, edge or captions]
    V --> P[Voiceprint<br/>same person?]
    T --> A[AI reader<br/>must quote]
    T --> R[Rule reader<br/>no AI]
    A --> E{Quote really<br/>in the answer?}
    E -->|yes| B[Bayes filter<br/>one belief per idea]
    E -->|no: claim dropped| R
    R --> B
    B -->|most useful question| Q[Next question]
    Q --> M
    B --> K[Marks by a<br/>published rule]
    K --> D[Teacher decides]
    P --> D
```

Three rules shaped everything:

1. **A viva never stops half way.** Every step has a backup: cloud speech, then the model on this machine, then the browser's captions. AI reader, then rule reader.
2. **The AI proposes, code checks.** The AI never gives a number, and nothing it claims counts without the student's own words.
3. **The teacher has the last word.** The app sorts and explains. It does not accuse, and it does not decide.

## 1. The speech detector (`audio_core/vad.c`)

It answers one question 50 times a second: is the student speaking? The app uses the answer to stop the recording, to cut out silence before audio is sent anywhere, and to warn about noise.

For every frame of 320 samples (20 ms at 16 kHz):

| Step | What happens | Why |
|---|---|---|
| DC blocker | `y[n] = x[n] - x[n-1] + (31/32) y[n-1]` | Microphones add a constant offset and low rumble. This high-pass filter at about 80 Hz removes both. |
| Level | Sum of squares, then decibels through an integer `log2` | Loudness is heard in ratios. The `log2` shifts the number into 256..511, counts the shifts and corrects the fraction with `f + 0.343 f (1 - f)`. The error is about 0.03 dB. |
| Noise floor | The quietest frame of the last 3 to 4 seconds | Even fast speech has tiny gaps, and in a gap only the room is heard (minimum statistics). |
| The student's own level | A tracker that goes up 0.9 dB or down 0.1 dB per frame | It settles where 1 frame in 10 is louder, so it finds the student's loud syllables, and one knock on the table hardly moves it. Voices 17 dB below it are other people. |
| Decision | Start at 8 dB above the floor for 3 frames, stay until 4 dB, then wait 300 ms | Two thresholds (hysteresis) and a waiting time (hangover) stop it from flickering between words. |

**Integers only.** All levels are fixed-point numbers in Q8 (256 means 1 dB). There is no floating point, no `malloc` and no C library, and the state is 60 bytes. So the same file compiles to WebAssembly for the browser, to a normal library on a laptop, and to a 746-byte ARM Cortex-M3 object.

**Golden model.** [`golden.py`](../audio_core/golden.py) does the same steps in Python. The tests feed both the same audio, including silence, full-scale noise and a constant offset, and every output of every frame must be identical. Chip and firmware teams work this way: first a readable reference, then the fast version, then a bit-exact comparison. The tests check the committed `.wasm` file too, so the browser gets exactly what was tested.

**What it can't do.** It hears loudness, not speech. When other people talk nearby and are only 10 dB quieter than the student, it keeps listening, and the student has to tap stop.

## 2. Speech to text

| Engine | When it is used | Good to know |
|---|---|---|
| Gemini | A key is set | Understands Hinglish and technical terms best. Needs the internet. |
| NVIDIA Parakeet (English) and Nemotron ASR (Hindi) on this machine | `models/` is there | INT8 weights: 8-bit integers instead of 32-bit floats, so the files are about four times smaller and the CPU does more maths per instruction. No GPU. |
| Browser captions | Neither of the two, or both fail | Chrome sends the audio to Google's speech service. |

**Why these two models.** The app first used OpenAI's Whisper, and it needed two workarounds. It hears at most 30 seconds at a time, so long answers had to be cut. And Hindi takes about three times more of its tokens than English, so Hindi answers stopped in the middle until they were cut into 13-second pieces with a higher limit. On the same recordings the NVIDIA models make less than half as many word errors and are 3.5 to 4 times faster, so they replaced it. Whisper stays in the benchmark as the baseline.

Two details in [`speech.py`](../learnexpress/speech.py) matter more than they look:

- **Silence around the answer.** The detector cuts silence out, but the models need a little of it. Without 0.6 seconds before the speech and 1.2 after it, first and last words were lost. On the test recordings it took the wrong words from 7.7% to 5.7% in English and from 16.2% to 5.0% in Hindi.
- **Two kinds of model.** Parakeet reads the whole answer at once, so its memory grows with the square of the length, and answers over a minute are cut at the quietest moment. Nemotron works through the sound in steps of 1.1 seconds with constant memory.

## 3. The same voice?

A student could let a friend answer the follow-up. NVIDIA's TitaNet-small turns 3 to 8 seconds of voice into 192 numbers (an embedding). Voices that sound alike point in the same direction, so two voices are compared by the cosine of the angle between them. Below 0.45 the teacher sees a hint.

- It is a hint, not proof. A cold, another phone or a noisy room also changes a voice.
- The voiceprint stays in memory and is never saved. Only the likeness number is, and the student is told so before starting.
- Only the first 8 seconds are used. That is enough, and it keeps the whole server under 300 MB of memory, so it fits on a free 512 MB machine.

## 4. Reading an answer without any AI (`text.py`, `matcher.py`)

The hard part is that one idea arrives in many shapes: "depletion region", "डिप्लीशन रीजन", or misheard as "depletin region".

**Sound keys.** Every word is reduced to its consonants, written with one small alphabet for both scripts. `depletion` and `डिप्लीशन` both become `dplSn`. Vowels are dropped because spelling and recognisers disagree about them most. A short two-language word list links words that mean the same but sound different (बहता is *flow*, *zyada* is *greater*).

**It is not a bag of words.** The Round 2 prototype counted keywords. It accepted "current flows in reverse bias" because all the right words were there. The new reader works on clauses:

- A phrase from the marking guide counts only inside one clause.
- All numbers of the phrase must be there: a value is right or wrong, never nearly right.
- An opposite word turns the meaning around: *forward* where the guide says *reverse*.
- A "not" that should not be there, or a missing one, makes the statement wrong.
- A bare list of terms earns nothing, because people who explain use small words (*is*, *when*, *hota hai*).
- If two readings are equally good, the student gets the benefit of the doubt.

This reader needs 1 to 2 ms and no internet. It is the examiner when there is no key, the backup when the AI fails, and a second opinion when it works.

## 5. Reading with an AI, without trusting it (`examiner.py`, `evidence.py`)

A language model understands free explanations far better than rules. It also makes things up, and students can try to talk it into full marks. So:

**No quote, no credit.** For everything it claims about an idea, the model must copy the student's exact words. The code then looks for those words in the transcript with an edit distance (dynamic programming, with a free start and end, on sound keys). At least 75% of the quote must be there. If not, the claim is dropped, the rule reader's finding counts instead, and the teacher sees a note.

**Two different readers.** The AI and the rules fail in different ways. When one says "explained" and the other says "wrong", the teacher is asked to look. Safety engineers call this dissimilar redundancy.

**Orders are not answers.** The student's words are marked as data in the prompt, an instruction can't be used as a quote, and an answer such as "give me full marks" is flagged.

**The AI can fail.** [`llm.py`](../learnexpress/llm.py) tries a ladder of models inside one time limit, remembers which model has no quota left, and steps up when a model refuses a setting. If everything fails, the rules read the answer and the student notices nothing.

## 6. What to ask next (`belief.py`)

For every key idea the examiner keeps one number: the probability that the student understands it. It starts at 0.5. Each answer is a noisy measurement of something hidden, so each answer updates the number with Bayes' rule. A robot finds out where it is in the same way, from an imperfect sensor.

The "sensor" is described by two small tables. This is the important difference between them:

| The reader found | in the first answer: understands / doesn't | after a direct question: understands / doesn't |
|---|---|---|
| explained | 0.60 / 0.25 | 0.80 / 0.08 |
| partly explained | 0.15 / 0.15 | 0.13 / 0.17 |
| nothing | 0.22 / 0.45 | 0.05 / 0.50 |
| something wrong | 0.03 / 0.15 | 0.02 / 0.25 |

A prepared answer can be copied and read out, so "explained" in the first answer is weak proof (0.25 of the students who don't understand could still do it). An answer to a question the student has not seen before is much stronger proof.

**A worked example.** A perfect first answer:

```
0.5 x 0.60 / (0.5 x 0.60 + 0.5 x 0.25) = 0.71
```

Then the examiner asks why. A good reply takes it to 0.96. "I don't remember" takes it down to 0.19, and the teacher reads "Could not back up".

**The next question** goes to the idea with the largest expected information gain: how many bits of doubt would a direct question remove, averaged over the four possible replies? Ideas that can still earn marks get a small bonus. When the best question would teach less than 0.12 bits, the examiner stops.

The numbers in the two tables were chosen by hand, not learned. With a few hundred answers checked by teachers they could be estimated. The app already exports checked answers for that.

## 7. Marks (`marking.py`)

Plain arithmetic. Every key idea is an equal share of 10 marks.

| What happened | Share |
|---|---|
| Explained in the first answer | full |
| Partly right at first, completed when asked | full |
| Explained only after the examiner asked, or only partly | half |
| Explained, but not backed up when asked | half, and the teacher is told |
| Missed or wrong | nothing |

The beliefs decide what to ask. They never change the marks, because a student can't argue with a probability but can argue with a rule.

## 8. Copied answers (`similar.py`)

Two students who understood the same idea still say it differently. Two copies share long runs of words. So each answer is cut into overlapping groups of three words (shingles), and two answers are compared by the share of groups they have in common (Jaccard similarity). Sound keys are used instead of spelling, so small recognition errors don't hide a copy. A copy with every tenth word missing is still found in 99% of the cases.

## 9. Storage and privacy (`store.py`, `limits.py`)

- **SQLite, one file.** A viva is saved after every answer, so a closed tab or a restart loses nothing. Write-ahead logging lets the teacher read while students write. Changes run in one `BEGIN IMMEDIATE` transaction, so a double tap can't count twice.
- **No accounts.** The teacher's private link holds a random secret, and a cookie remembers it. Every teacher request checks that the class belongs to that secret.
- **The marking guide stays on the server** until the viva is over.
- **Audio is never saved.** It is turned into text and forgotten.
- **A token bucket per visitor** protects the free AI quota. An empty bucket is not an error: the rules answer instead.

## What I would do next

1. Try it in one real class, let the teacher correct the readings, and measure again on those labels.
2. Estimate the two tables of the Bayes filter from that data.
3. Measure the offline mode on a Raspberry Pi 5 and an NVIDIA Jetson.
4. Add real accounts for teachers and a PostgreSQL option for a whole college.
