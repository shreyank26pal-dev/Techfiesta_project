# Feature 2 plan: Question Paper Studio

**CO coverage check + question factory, on one screen**

> **Project:** OBE platform, TechFiesta'27, EE-04
> **Team:** Shreyank, Sharmad, Tunturu
> **Goal:** feature 2 working from start to finish by **31 Dec 2026**, on sample COs
> **UI:** the shared design and components from the `frontend-design` branch (section 9)
> **Covers:** 2.1, 2.2, 6.1, 6.2, 6.4 and 6.6 first, then 5.2, 6.3 and 6.5
> **Rule:** AI suggests, the teacher decides, Python does every number.

**Contents:** 1 What we are building · 2 What to build first · 3 Workflow · 4 Steps in detail · 5 Coverage rules · 6 Models and prompts · 7 Our own question model · 8 Cost at scale · 9 Tech stack and code · 10 Data and API · 11 Work split and sprint · 12 Tests and proof for judges · 13 Done when · 14 Privacy and licences · 15 Still open

---

## 1. What we are building

A teacher builds a question paper on one screen. The system:
1. Shows which COs the paper covers, with how many marks and at which Bloom's levels.
2. **Checks every choice a student can make.** If "attempt any 2 of 4" lets someone skip a CO, it shows the exact questions that cause it.
3. Offers questions to fix weak COs: matching ones from the question bank, modified ones and new ones. Each has a reason, a marking scheme and a short model answer.
4. Exports an editable Word paper with the CO and Bloom's level beside each question.

**This answers what the faculty asked for:** every student attempts every CO, questions are written for a chosen CO, each one has a justification, book questions that don't match a CO can be fixed, and the teacher picks.

### Who does what

| Who | Does | Steps |
|---|---|---|
| **Teacher** | Picks the paper's COs, sets the pattern, confirms tags, picks a CO, chooses questions, approves | 1, 2, 4, 6, 8 |
| **Small local models** (free, run on a laptop) | Suggest a CO and Bloom's level for uploaded questions | 2 |
| **LLM** (our fine-tuned Qwen, with Gemini as fallback) | Modifies and writes questions, with reasons | 5 |
| **Python** | Reads files, counts coverage, checks every choice, updates the draft, makes the Word file | 2, 3, 5, 7, 8 |

---

## 2. What to build first

| Tier | What is in it | When |
|---|---|---|
| **T0: must work** | The full loop in section 3: set up, tag, coverage with the every-choice check, pick a CO, options with reasons, choose, recheck, Word export. Runs on normal Qwen until our fine-tuned model is ready | **30 Dec** |
| **T0, side by side: our model** | Fine-tune Qwen on past questions (section 7) and switch to it if it passes the test | **30 Dec** |
| **T1: if T0 works** | Teacher's own prompt, repeat check against past papers, textbook question fixer (6.3), Bloom's progression (5.2), saved AI answers with a cost meter, approval log | **31 Dec** |
| **T2: after 31 Dec** | A second training round with more questions, our own Bloom's model, trained drift check, AI-answerability score (6.5), PDF upload, faster bank search | **January** |

**If we run late, cut in this order:**
1. All of T1
2. Marking scheme and model answer (keep the reason)
3. Modified bank questions
4. Question bank upload

**If fine-tuning runs late or fails the test,** use normal Qwen. The rest of the app does not change, only the model name in settings.

**Never cut:** coverage, the every-choice check, new questions with reasons, add, recheck, export.

---

## 3. Workflow

```mermaid
flowchart TD
    A1["1. Final CO list (sample course file)"] --> A2
    A2["1. Teacher ticks the COs this paper tests, sets the pattern and minimum marks"] --> S
    A3["1. Optional: question bank, or a paper / draft"] --> S
    S{"Any questions uploaded?"}
    S -- "yes" --> P["2. Read the file (Python)"]
    P --> T["2. Suggest CO and Bloom's tags (small local models)"]
    T --> TC["2. Confirm the tags (teacher)"]
    TC -- "tagged paper or draft" --> C
    TC -. "tagged bank, kept for step 5" .-> O
    S -- "no, start with an empty draft" --> C
    C["3. Check coverage and every choice (Python)"] --> R["3. Coverage report with flags"]
    R --> D{"Any flags the teacher wants to fix?"}
    D -- "yes" --> K["4. Pick a CO, flagged ones first (teacher)"]
    K --> O["5. Get question options (LLM)"]
    O --> V["5. Check the options (Python)"]
    V --> H["6. Choose one or more questions (teacher)"]
    H --> Q{"Add them to the paper?"}
    Q -- "no, reject or regenerate" --> O
    Q -- "yes" --> U["7. Paper draft updates (Python)"]
    U --> C
    D -- "no flags left, or teacher accepts them" --> E["8. Approve and export to Word"]
```

---

## 4. Steps in detail

### Step 1. Set up (once per paper)

| Input | From | Notes |
|---|---|---|
| Final CO list | Sample course file, automatic | CO code, text, Bloom's level and topics. The teacher does not retype it |
| **COs this paper tests** | Teacher ticks them | All ticked at the start. A unit test may cover only CO1 and CO2, so the others must not be flagged |
| Paper pattern | Teacher | Total marks, sections, marks per question, and choices such as "Q1 OR Q2" or "any 2 of 4" |
| **Minimum marks per CO** | Filled in, teacher can change | Set for **this paper**, not fixed for the course |
| Question bank | Teacher, optional | Used only to get options in step 5 |
| Existing paper or draft | Teacher, optional | Becomes the starting draft |

**Starting value for minimum marks:** the marks of the smallest question in the pattern, for every ticked CO. In plain words, every student must answer at least one question on each CO.

**Check before continuing:**
- The section marks add up to the total marks.
- The minimum marks of all ticked COs fit inside the total. Five COs at 10 marks each cannot fit in a 30-mark paper.

### Step 2. Read and tag (only if something was uploaded)
1. Python reads the Word file or pasted text and splits it into sections, choices, questions and sub-parts.
2. It picks up marks written like `[5]` or `(5 marks)`, and tags like `[CO2]` or `L3`. Tags already in the file are filled in first.
3. Small local models suggest a CO and Bloom's level for the rest. If the top two COs are close, show both.
4. The teacher confirms or corrects the tags. They can fix the text, marks and structure on the same screen.

- **No question is counted until its tags are confirmed.**
- A sub-part such as Q1(a) has its own CO and marks.
- A question on a CO that is not ticked is kept, and marked "outside this paper's COs".

### Step 3. Check coverage (Python only, never an LLM)
- **INPUT:** the current draft, ticked COs, pattern and minimum marks. The teacher enters nothing.
- **OUTPUT for each CO:** marks, share of marks, question count, Bloom's levels, the lowest marks any student can get tested on, and flags
- Runs by itself after every change. Bank questions are not counted, because they are not in the paper.
- The rules and an example are in section 5.

### Step 4. Pick a CO
- Flagged COs are shown first. The teacher selects one.
- Show how many marks are still free in each section, so the next question fits.
- **T1:** the teacher can add a prompt: question type (theory, numerical, case study, design, code), difficulty, and instructions such as "use a real scheduling example".

### Step 5. Get question options
1. Python finds bank questions with the same confirmed CO, closest Bloom's level first.
2. **Our fine-tuned Qwen writes 3 new questions**, one call each, from the CO, Bloom's level, marks and syllabus topics.
3. **Normal Qwen** modifies up to 2 of the bank questions, then writes a **justification card** for every option, including bank matches:
   - why it tests this CO
   - its Bloom's level
   - a marking scheme
   - a short model answer

   Show each question as soon as it passes the checks, and fill in its card when ready, so the teacher is not left waiting.
4. Python checks each question before showing it, and each card when it arrives. An option can be added to the paper only after its card is ready:

| Check | If it fails |
|---|---|
| Text, marks and reason are present | Drop the option |
| The marking scheme adds up to the question's marks | Show a warning |
| The local Bloom's model agrees with the level | Show "Check the level" |
| A new question is not a near copy of a training question | Drop it and write another |
| Not too close to any other past paper question (T1) | Show the matching question and year |

- With no bank, the teacher gets new questions only.
- New and modified questions skip step 2, because we already know the CO and level we asked for.
- **Regenerate** asks for new questions, and Python drops any that are too close to the rejected ones.
- **If Qwen fails:** retry once, then use Gemini, then show bank matches only with a "Try again" button. Section 6 lists what counts as a failure.

### Step 6. Choose one or more questions
The teacher reads the options and cards, and can edit the wording, marks or tags. They add one or several together, or reject them and go back to step 5.

### Step 7. Update the draft
- Chosen questions go into the paper with their CO, Bloom's level, marks and source.
- If a section is full, the teacher swaps out a question first.
- Coverage runs again. **Steps 3 to 7 repeat** until no flags are left or the teacher accepts the rest, with an optional reason.

### Step 8. Approve and export
- The teacher sees one final summary: coverage, every-choice result, Bloom's mix and accepted flags (6.2).
- **OUTPUT:** one Word file, still editable, with marks, CO and Bloom's level beside each question.
- **OUTPUT:** a question-to-CO list with maximum marks (JSON). The attainment and early warning features can read it, so nobody tags the paper twice.
- Generated questions are saved in this paper only. They are not added to the question bank.

### T1 extras in short

| Extra | How it works |
|---|---|
| **Textbook question fixer** (6.3) | Paste a book question and pick a CO. Shows how well it matches, what is wrong (topic, Bloom's level or marks) and a rewrite. Uses the step 5 prompt |
| **Bloom's progression** (5.2) | Reads the course's CO list and warns if the levels do not climb from lower to higher. Python only |
| **Repeat check** | Compares meaning with past paper questions using the CO matching model. Start the warning at 0.85 similarity and adjust |
| **Saved AI answers** | The same request reuses the earlier answer. "Regenerate" always skips it |
| **Cost meter** | Adds up tokens and rupees per paper. This gives real numbers for section 8 |

---

## 5. Coverage rules

### Flags

| Flag | When it shows |
|---|---|
| **Missing** | No question tests the CO |
| **Skippable** | A student can pick questions that give the CO 0 marks |
| **Below minimum** | A student can pick questions that give the CO some marks, but fewer than its minimum |
| **Too light** | The CO has less than 10% of the printed marks |
| **Too heavy** | The CO has more than 40% of the printed marks. Used only when 3 or more COs are ticked, because with 2 COs each has about half |
| **Bloom's too low** | The CO is at Analyze (L4) or higher, but 80% or more of its marks are Remember (L1) questions |
| **Single question** | Only one question tests the CO |

- Flags are checked only for the ticked COs.
- If a CO is Missing, show only that flag.
- **Printed marks** means every question on the paper, including choices. The pattern gives this number.
- All limits are in one settings file. The teacher can accept any flag.

### The every-choice check (6.1)

We don't try every combination. For each CO:
1. A question is worth its marks if it tests the CO, and 0 if not. An empty slot is 0.
2. For "attempt k of n", take the **k smallest** values and add them up.
3. Work upwards from sub-parts to sections to the whole paper. The result is the lowest marks a student can get tested on.
4. The questions picked on the way are the example shown to the teacher.

```python
def lowest(node, co):
    """Return (lowest marks a student can get on this CO, questions they pick)."""
    if "children" not in node:                      # a question or an empty slot
        return (node["marks"] if node.get("co_id") == co else 0), [node["id"]]
    best = sorted((lowest(c, co) for c in node["children"]), key=lambda r: r[0])
    picked = best[: node["attempt"]]                # the k smallest
    return sum(m for m, _ in picked), [q for _, ids in picked for q in ids]
```

This code was compared with trying every combination on 1,000 random small papers, and the answers always matched. Put the same comparison in our test suite.

### Example (use it as a test)

Section A: 5 questions of 2 marks, all compulsory. Section B: 4 questions of 10 marks, answer any 2. The paper is out of 30, with 50 printed marks. Q9 is still empty. All 5 COs are ticked, with a minimum of 2 marks each.

| CO | Questions | Marks | Share of 50 | Lowest a student gets | Flags |
|---|---|---|---|---|---|
| CO1 | Q1, Q2, Q6 | 14 | 28% | 4 | |
| CO2 | Q3, Q4, Q7 | 14 | 28% | 4 | |
| CO3 | Q8 | 10 | 20% | 0 | Skippable ("Picking Q6 and Q7 skips CO3"), Single question |
| CO4 | Q5 | 2 | 4% | 2 | Too light, Single question |
| CO5 | none | 0 | 0% | 0 | Missing |

1. The teacher picks CO5 and adds a 10-mark question as Q9. CO5 is now 20%, but it is Skippable and has a Single question.
2. The teacher swaps Q2 (CO1) for a 2-mark CO5 question. CO5 now has 12 marks and a lowest of 2, so its flags clear. CO1 is still fine.
3. CO3 and CO4 are fixed the same way, or accepted with a reason.

---

## 6. Models and prompts

### Small local models (step 2)

| Job | Model | Notes |
|---|---|---|
| Match a CO | [`BAAI/bge-small-en-v1.5`](https://huggingface.co/BAAI/bge-small-en-v1.5/tree/main) | About 133 MB, MIT licence. Compares meaning and picks the closest CO |
| Bloom's level | [`phoenix28/bloom-taxonomy-classifier`](https://huggingface.co/phoenix28/bloom-taxonomy-classifier) | Apache 2.0 licence. Suggests one of six levels |
| Bloom's backup | Verb list (define = L1 ... design = L6) | Used if the model does badly on our questions |

- **Test first:** the Bloom's model was trained on learning outcomes, not exam questions, and its page gives no accuracy numbers. Tag 30 questions by hand and compare.
- "Close" COs means within 0.05 of each other. Adjust this after the test.

### LLM (step 5)

| Role | Model | Runs on |
|---|---|---|
| **Main: writes new questions** | Our fine-tuned Qwen3.5 4B (section 7) | Our laptop, with Ollama |
| **Main: modifies questions, writes cards** | [Normal Qwen3.5 4B](https://huggingface.co/Qwen/Qwen3.5-4B), Apache 2.0 licence | Our laptop, with Ollama: `ollama pull qwen3.5:4b` ([about 3.3 GB](https://ollama.com/library/qwen3.5/tags)) |
| **Fallback for both** | `gemini-3.8-flash` | Google's API |

**Use Gemini only when:**
- Ollama is not running, or Qwen takes longer than the time limit in settings (start with 60 seconds per call)
- Qwen's answer is broken, or fails the "must have" checks in step 5, twice in a row

**Rules for the fallback:**
- Show "Written by Gemini" on those options, so everyone knows which model wrote them.
- Add a setting to turn Gemini off, for colleges that don't want papers to leave their machine.
- Do not use Gemini 2.5 Flash. It is [limited to people who already used it](https://ai.google.dev/gemini-api/docs/models).

**Settings for Qwen 3.5:**
- **Turn thinking off** (`enable_thinking: false`, or the matching Ollama setting). It is on by default and makes answers slower. The old `/nothink` text command is not officially supported.
- **Check the memory.** The two models take about 6.6 GB together, plus working memory. Make sure the demo laptop can hold both.
- **Don't use the unofficial "Qwen3.8 4B" models.** They are made by third parties, and their licence position is less clear. The official Qwen 3.8 and Qwen 4 models we found are too big for our laptop.

**Check the speed tonight.** A 4B model can be slow on a laptop without a graphics card, and we run two of them. Time one question and one card on the demo laptop. If it is too slow, write 2 new questions instead of 3, and write a card only when the teacher opens an option.

A small model also makes more mistakes, mainly at higher Bloom's levels. The teacher must read the marking scheme and model answer before using them.

### What we send

**Prompt 1: new question, to our fine-tuned Qwen.** Use exactly the same layout as the training examples in section 7:

```text
Course: {course_title}
CO: {co_id} - {co_statement}
Bloom's level: {level_name}
Marks: {marks}
Syllabus topics: {topics}
Write one exam question.
```

**Prompt 2: card, to normal Qwen:**

```text
You review exam questions for engineering courses.

CO: {co_id} - {co_statement}
Bloom's level: {level_name}
Marks: {marks}
Question: {question}

Give the reason it tests this CO, a marking scheme that adds up to {marks},
and a short model answer.
Reply only with JSON in the given format.
```

To modify a bank question, send normal Qwen the same details and ask it to rewrite the question to fit the CO, level and marks. The teacher's own prompt (T1) also goes to normal Qwen, as a rewrite request, because our model is not trained on such requests.

**Fallback prompt, to Gemini.** One call does everything:

```text
You write exam questions for engineering courses.

Course: {course_title}
CO: {co_id} - {co_statement}
Bloom's level: {level_name}
Marks: {marks}
Syllabus topics: {topics}
Teacher's request (may be empty): {teacher_prompt}
Bank questions for this CO (may be empty): {bank_questions}
Good examples: {examples}
Do not repeat or reword: {rejected_questions}

Modify up to 2 bank questions if any are given, and write 3 new questions.
Test only this CO, at this Bloom's level, using only the syllabus topics.
The marking scheme must add up to {marks}.
Also return each listed bank question unchanged, with source "bank" and its own card.
Reply only with JSON in the given format.
```

### What the screen gets

Python puts Qwen's questions and cards together into this format. Gemini returns it directly, and Python adds `written_by`.

```json
{
  "options": [
    {
      "source": "new",
      "written_by": "qwen-finetuned",
      "bank_question_id": null,
      "text": "Compare FCFS and Round Robin scheduling for the process table given below, and justify which suits an interactive system.",
      "marks": 10,
      "co_id": "CO3",
      "blooms_level": 4,
      "reason": "The student must analyse two methods on given data, which is what CO3 asks for.",
      "marking_scheme": [
        { "point": "Correct schedule and waiting time for both", "marks": 6 },
        { "point": "Comparison and justified choice", "marks": 4 }
      ],
      "model_answer": "Draw both Gantt charts, compare average waiting and response time, then choose Round Robin for response time."
    }
  ]
}
```

Check this with Pydantic. If the JSON is broken, retry once, then use Gemini.

---

## 7. Our own question model (28 to 30 Dec)

**Goal:** fine-tune Qwen3.5 4B on our college's question style and use it as the main question writer in the demo. AI cost per college then falls as more colleges join.

**What fine-tuning does:** it teaches style, format and matching a question to a CO and level. It does **not** reliably teach the subject, so we still send the syllabus topics every time.

### Steps

| # | Step | Details |
|---|---|---|
| 1 | **Collect** | 150 to 200 past questions **in total, across all COs and courses** (not per CO), with the college's permission. Aim for 3 or more courses, mixed Bloom's levels, and 2, 5 and 10 mark questions. Remove duplicates |
| 2 | **Tag** | CO, Bloom's level, marks and syllabus topics, in a shared spreadsheet. All three of us tag, about 50 to 70 each, which adds up to that same total. A second person checks any we are unsure of |
| 3 | **Split** | Keep about 15% aside for testing. Split by course or paper, so similar questions don't land on both sides |
| 4 | **Train** | 16-bit LoRA on Qwen3.5 4B with [Unsloth's Qwen3.5 4B notebook](https://colab.research.google.com/github/unslothai/notebooks/blob/main/nb/Qwen3_5_%284B%29_Vision.ipynb), with the image layers turned off because we train on text only. It needs about 10 GB of GPU memory, which should fit a free Colab T4 (16 GB). Don't use 4-bit training (QLoRA): [Unsloth advises against it](https://unsloth.ai/docs/models/qwen3.5/fine-tune) for this model. Start with rank 16, learning rate 2e-4 and 2 epochs |
| 5 | **Export** | Save as GGUF (4-bit) and load it in Ollama, with the same chat format and thinking setting as in training. A mismatch is the most common cause of bad results after export. Try it on 3 COs straight away |
| 6 | **Compare** | Run the test below |
| 7 | **Switch** | Change the model name in settings from normal Qwen to ours. Gemini stays the fallback |

**One training example (one line per question):**
```json
{
  "messages": [
    { "role": "user", "content": "Course: Operating Systems\nCO: CO3 - Apply scheduling algorithms to given workloads.\nBloom's level: Apply\nMarks: 5\nSyllabus topics: FCFS, SJF, Round Robin\nWrite one exam question." },
    { "role": "assistant", "content": "Draw the Gantt chart and find the average waiting time for the processes below using SJF scheduling." }
  ]
}
```

Past papers have questions but no reasons or marking schemes. So our model writes **the question**, and normal Qwen3.5 4B writes **the justification card**.

**Watch for copying.** A model trained on a small set can repeat its training questions almost word for word. That is why step 5 compares every new question with the training set, using the CO matching model.

**Do not train on Gemini's answers,** even if we are short of questions. [Google's terms](https://ai.google.dev/gemini-api/terms) do not allow using the API to build models that compete with it. Use real past questions and ones we write ourselves.

### The test before switching (30 Dec)
- Use 10 COs that were not in the training data.
- Compare our fine-tuned model with normal Qwen3.5 4B. Include Gemini too, so we know how far behind we are.
- Mix up the questions and hide which model wrote them. Two people score each one: fits the CO, right Bloom's level, correct, clear. A teacher is best, if one is free.
- **Switch only if** ours is as good as or better than normal Qwen on at least 7 of the 10 COs. Otherwise keep normal Qwen for the demo.
- Ten COs is a small test. Tell the judges the real result and the number of COs, and don't claim more than that.

### Timing

| When | Work |
|---|---|
| **28 Dec (tonight)** | Collect questions, everyone tags. Test the training notebook on about 20 questions, right through to Ollama, to find problems early. Note how long it takes, because this model can train slowly on a T4 |
| **29 Dec, by midday** | Finish tagging and checking, then freeze the data |
| **29 Dec, afternoon** | Train, export and load in Ollama |
| **30 Dec, morning** | One more training try if needed, then the test |
| **30 Dec, 2 pm** | **Final decision:** our model or normal Qwen. No model changes after this |
| **January** | Grow to 300 to 500 questions, train again, and test on 30 COs with two teachers |

**How many questions did we get? Decide tonight:**

| Questions in total | What we do |
|---|---|
| 150 or more | Follow the schedule |
| 100 to 150 | Train anyway, but keep normal Qwen ready for the demo |
| Under 100 | Plan the demo on normal Qwen. Fine-tuning is a bonus |

**Other risk:** free Colab GPUs are not guaranteed, so keep a second Google account holder ready to run the notebook.

---

## 8. Cost at scale (for the judges)

> With an API, our AI cost grows with every question. With our own small model, many colleges share one GPU, so the cost per college falls as we grow.

| Colleges | Gemini 3.8 Flash, per year | Our own model, per year |
|---|---|---|
| 1 | ₹36,000 | ₹2.1 lakh (1 GPU) |
| 6 | ₹2.2 lakh | ₹2.1 lakh (1 GPU) |
| 10 | ₹3.6 lakh | ₹2.1 lakh (1 GPU) |
| 100 | ₹36 lakh | About ₹6.4 lakh (3 GPUs for exam season) |

**Our own model becomes cheaper at about 6 colleges, and is over 80% cheaper at 100.**

**These are estimates. How we got them:**
- **Requests:** 200 courses × 3 papers × 15 requests × 2 semesters = 18,000 per college per year
- **Gemini:** about ₹2 per request, for roughly 1,500 tokens in and 2,700 out, at the [price from 1 January 2027](https://cloud.cloudquell.com/llm/price-calendar/gemini-api-2027-01-01-gemini-3-8-flash/) ($1.50 in and $7.50 out per million tokens). That is about ₹90 per course per semester.
- **GPU:** a rented 24 GB GPU at [$0.27 an hour](https://www.runpod.io/pricing), always on, at ₹90 per dollar
- **Not included:** website hosting, database, staff and training time
- **Still a guess:** 3 GPUs for 100 colleges. Measure the real speed before promising it.

**Already cheap today:** coverage and all maths are plain Python, and tagging uses free local models. Step 5 runs on our own laptop for the demo, so we pay for AI only when Gemini steps in.

**If a judge asks "why not a cheaper API?"** A smaller Gemini model could move the crossover to about 30 colleges. Our stronger reasons are that question papers can stay on the college's own machine, and that the model writes in the college's own style.

---

## 9. Tech stack and code

| Part | Use |
|---|---|
| Backend | Python 3.11, FastAPI, Pydantic v2 |
| Database | MongoDB with the **PyMongo Async API** (`AsyncMongoClient`). Do not use `motor`, which is [deprecated](https://www.mongodb.com/docs/drivers/motor.md). |
| Frontend | The Next.js app on the `frontend-design` branch: Next.js 16, React 19, TypeScript, CSS Modules. Add Recharts only if the coverage report needs a chart |
| Local models | `sentence-transformers`, `transformers` |
| LLM | Ollama for both Qwen models (main), `google-genai` for Gemini (fallback) |
| Fine-tuning | Unsloth on a free Colab GPU |
| Word files | `python-docx` |
| Tests | `pytest`, `hypothesis` |

**Branch:** `feat/feature2-paper-studio`, started from `frontend-design`. Do not start from `main`, because it doesn't have the Next.js app.

```text
backend/app/
  main.py                  # loads our routes
  core/settings.py         # model names, flag limits, keys
  db/mongo.py              # database connection
  data/sample_course.json  # sample course with approved COs
  schemas/                 # course.py, papers.py, bank.py
  routers/
    papers.py              # steps 1, 2, 3, 7, 8
    bank.py                # question bank upload and tags
    factory.py             # step 5, textbook fixer (T1)
  parsers/docx_text.py     # step 2, Word and pasted text
  engines/
    coverage.py            # step 3, marks, shares and flags
    everypath.py           # step 3, every-choice check
    progression.py         # 5.2 (T1)
  ml/
    tagger.py              # step 2, CO and Bloom's suggestions
    repeats.py             # repeat check (T1)
  services/
    courses.py             # get_approved_course(): the only place we read COs
    generator.py           # step 5, Qwen then Gemini, checks the JSON
    cache.py               # saved answers and cost meter (T1)
  exporters/word.py        # step 8
backend/tests/
training/                  # training notebook and tag format, no real questions in git
app/                       # the Next.js app
  components/              # shared Button, Card, Tabs, Badge: reuse, don't copy
  globals.css              # shared colours, fonts and spacing
  paper-studio/            # feature 2, all our screens
    page.tsx
    types.ts               # matches the JSON in section 10
    api.ts                 # calls to the backend
    components/            # SetupForm, TagConfirm, CoverageReport, OptionsPanel,
                           # JustificationCard, LiveDraft, ExportPanel
```

Before writing Next.js code, read `AGENTS.md`. Version 16 differs from older ones, and its guides are in `node_modules/next/dist/docs/` after `npm install`.

### UI design

Every screen follows the shared design. The rules are in `rubric.cloud_design_system.md` on `frontend-design` (called `DESIGN.md` on `main`).

- **Reuse:** Button, Card, Tabs, Badge, and the colours and fonts in `globals.css`.
- **Copy the layout idea** of the Factory screen (`FactoryView.tsx`) for step 5. It already has options, Refresh and an optional prompt.
- **Build ourselves**, in the same style: text inputs, checkboxes, dropdowns, file upload and the coverage table.
- **Main rules:** white cards, thin grey borders, rounded corners, solid buttons with text only, sentence case, and soft gradients on card edges only.

**Where the rules looked tight, we fit inside them instead of adding exceptions:**

| We need | How we show it |
|---|---|
| Coverage flags | Plain text in the flags column, not chips. Error red for "Missing", "Skippable" and "Below minimum", grey for the rest |
| Share of marks | A normal table column, not a summary footer |
| Reason for each option | Part of the option card's content, under the question |

**The one real exception: CO codes.** Teachers and the exported paper need CO1, CO2 and so on. Write them in the normal font as part of the text ("CO3: Analyze synchronization problems…"), with no separate code column and no monospace.
---

## 10. Data and API

### Collections

| Collection | Owner | Holds |
|---|---|---|
| `course_versions` | Read only, loaded from `sample_course.json` | Approved COs with Bloom's level and syllabus topics |
| `question_papers` | Feature 2 | Ticked COs, minimum marks, pattern, questions, accepted flags |
| `question_bank` | Feature 2 | Uploaded questions with confirmed tags, difficulty, topic and year. Past papers use `kind: "past_paper"` |
| `ai_cache` (T1) | Shared | Saved AI answers, tokens and cost |
| `audit_logs` (T1) | Shared | Who approved what, and when |

**The course and its COs** (format of `sample_course.json`):
```json
{
  "_id": "cv_cs301_2026_v1",
  "course_code": "CS301",
  "course_title": "Operating Systems",
  "status": "approved",
  "outcomes": [
    {
      "co_id": "CO1",
      "statement": "Explain OS structures and process scheduling.",
      "blooms_level": 2,
      "topics": ["OS structure", "Processes"]
    }
  ]
}
```

**Our paper** (shortened, only two questions shown):
```json
{
  "_id": "paper_001",
  "course_version_id": "cv_cs301_2026_v1",
  "status": "draft",
  "total_marks": 30,
  "cos_tested": [
    { "co_id": "CO1", "min_marks": 2 },
    { "co_id": "CO2", "min_marks": 2 }
  ],
  "sections": [
    { "name": "A", "attempt": 5, "children": ["Q1", "Q2", "Q3", "Q4", "Q5"] },
    { "name": "B", "attempt": 2, "children": ["Q6", "Q7", "Q8", "Q9"] }
  ],
  "questions": {
    "Q1": {
      "text": "What is a process?",
      "marks": 2,
      "co_id": "CO1",
      "blooms_level": 1,
      "tags_confirmed": true,
      "source": "uploaded",
      "card": null
    },
    "Q9": { "text": null, "marks": 10, "co_id": null }
  },
  "accepted_flags": [
    { "co_id": "CO4", "flag": "too_light", "reason": "Tested in the lab exam" }
  ]
}
```

- `source` is `uploaded`, `bank`, `modified` or `new`.
- "Q1 OR Q2" is a child group with `"attempt": 1`. A question with sub-parts is a child group where all are attempted.
- Before running the check, replace each question ID with its question, and treat unconfirmed ones as empty.

### Endpoints (all start with `/api/v1`)

| Method | Endpoint | Step | Purpose |
|---|---|---|---|
| POST | `/papers` | 1 | Create a paper with ticked COs, pattern and minimum marks |
| PUT | `/papers/{id}/setup` | 1 | Change them later |
| POST | `/papers/{id}/upload` | 2 | Read a paper or draft, return suggested tags |
| PUT | `/papers/{id}/tags` | 2 | Save confirmed tags |
| POST | `/bank/upload` | 2 | Read a question bank, return suggested tags |
| PUT | `/bank/tags` | 2 | Save confirmed tags |
| GET | `/papers/{id}/coverage` | 3 | Coverage, every-choice result and flags |
| POST | `/factory/options` | 5 | Options with justification cards for one CO |
| PUT | `/papers/{id}/questions` | 7 | Add, edit, swap or remove questions, return new coverage |
| PUT | `/papers/{id}/accepted-flags` | 7 | Accept leftover flags |
| POST | `/papers/{id}/approve` | 8 | Mark the paper as final |
| GET | `/papers/{id}/export?format=docx` | 8 | Word file (`format=json` for the question-to-CO list) |
| POST | `/factory/align` | T1 | Textbook question fixer |
| GET | `/usage` | T1 | Cost meter |

---

## 11. Work split and sprint

| Role | Owns | Picked by |
|---|---|---|
| **Models** | Fine-tuning Qwen, step 5 prompts and cards, Gemini fallback, tag suggestions | |
| **Backend** | Database, file reading, coverage, every-choice check, draft updates, Word export | |
| **Frontend** | The whole Paper Studio screen, and connecting it to the backend | |

| Day | Models | Backend | Frontend |
|---|---|---|---|
| **28 Dec (tonight)** | Lead collecting and tagging, test the training notebook end to end, time Qwen on the demo laptop | FastAPI and MongoDB setup, coverage and every-choice check with tests | Paper Studio page, form inputs and table in the shared design, setup form with CO ticks, coverage report on sample data |
| **29 Dec** | Finish the data by midday, train and export. While it trains: step 5 on normal Qwen with cards, then the tagger | Read Word and pasted text, tag, draft and coverage endpoints, start Word export | Confirm-tags screen, options panel, live draft |
| **30 Dec** | Test and choose the model by 2 pm, Gemini fallback, regenerate, copy check, fix weak prompts | Finish Word and JSON export, fix API bugs | Connect every screen to the real backend, export panel |
| **30 Dec evening** | Everyone: run the full loop from the sample COs to the Word file | | |
| **31 Dec** | Everyone: fix bugs, T1 only if T0 works, measure section 12, record the demo | | |

**First 30 minutes, everyone:** pick roles and agree on the two JSON formats in section 10. After that, each person can work on sample data.

**Tonight, everyone:** tag 50 to 70 past questions for training. Thirty of them also become the test for the tag suggestions, so we tag only once.

**Models is now the heaviest role.** If it falls behind on 29 Dec, Backend takes the tag suggestions, starting with the verb list for Bloom's level.

### Demo story
1. Open the sample course.
2. Upload a paper and confirm the tags.
3. Show the flag: "Picking Q6 and Q7 skips CO3".
4. Pick CO3, show options with reasons, and add one.
5. Coverage updates in front of the judges.
6. Export the Word file with tags.
7. Turn off the internet and show that our own model still gives options. Run MongoDB on the laptop for this, because a cloud database would stop too.
8. Turn the internet back on, stop Ollama, and show Gemini stepping in.

---

## 12. Tests and proof for judges

| What | How | Target |
|---|---|---|
| Every-choice check | Compare with trying every combination on 1,000 random papers | 100% match |
| Coverage | The example in section 5 | Exact match |
| CO tags | First guess right, and right in the top two, on 30 hand-tagged questions | Report the real number |
| Bloom's tags | Same 30 questions | Report the real number |
| Our fine-tuned model | Blind comparison with normal Qwen and Gemini on 10 unseen COs (section 7) | At least as good as normal Qwen on 7 of 10. Report the real number |
| Qwen speed | Time for one question and one card on the demo laptop | Under 60 seconds each |
| Gemini use | Share of requests that needed the fallback | Report the real number |
| Question quality | Share of options a teacher accepts without big edits | Report the real number |
| Speed | Time to recheck coverage | Under 50 ms |
| Cost | Rupees per paper from the cost meter (T1), Gemini requests only | Compare with ₹2 per Gemini request |

---

## 13. Done when

- [ ] COs load from the sample course without typing them
- [ ] The teacher can tick only some COs, and the others are not flagged
- [ ] Minimum marks that don't fit in the paper are refused
- [ ] A paper can start empty, from a Word file or from pasted text
- [ ] No uploaded question is counted until its tags are confirmed
- [ ] Coverage and flags match the example in section 5
- [ ] Skippable COs show the exact questions that cause it
- [ ] Each option shows a reason, and the teacher can add more than one
- [ ] Coverage updates by itself after every change
- [ ] Leftover flags can be accepted, and the paper still exports
- [ ] Options appear from Qwen with the internet off
- [ ] Gemini steps in when Qwen is stopped, and its options are labelled
- [ ] Our fine-tuned model has been tested against normal Qwen, and the better one is in use
- [ ] The Word file can be edited, and shows the CO and Bloom's level beside each question
- [ ] Generated questions do not appear in the question bank
- [ ] The screens use the shared components and follow the design rules

---

## 14. Privacy and licences

- **Free Gemini tier:** Google can use what we send to [improve its products](https://ai.google.dev/gemini-api/docs/pricing). Use sample papers only. Never send student data or real unreleased papers.
- **Real papers:** use Qwen with the Gemini fallback turned off, or the paid Gemini tier.
- **Training questions:** use past papers only with the college's permission. Remove names, and don't put the questions in a public GitHub repo.
- **Question bank:** store only what faculty upload, and show it only to their department.
- **Datasets for our own Bloom's model (T2):** the [Indian school board dataset](https://data.mendeley.com/datasets/48nfn95jc8/2) has 3,071 tagged questions, but its licence is non-commercial. Use it for research, not in a version we sell.
- **Models:** the two local models and Qwen3.5 4B have MIT or Apache 2.0 licences, which allow commercial use.

---

## 15. Still open

1. **Word copies:** one tagged file for now. Do we also want a clean student copy and a separate NBA copy?
2. **Question bank:** generated questions are not saved to it. Do we want a "Save to bank" button?
3. **Minimum marks:** is "one smallest question per CO" a good starting value?
4. **Bloom's too low:** it counts only Remember (L1) questions. Should Understand (L2) count too?
5. **Past questions (needed tonight):** who has them, how many are there, and are any already tagged?
6. **Work split:** who takes which role in section 11?
7. **Design exceptions:** is everyone fine with showing CO codes, the one exception in section 9?
