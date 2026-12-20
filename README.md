\# Data Analyst Agent



An AI agent that answers questions about a CSV file in plain English. It looks at the data, writes pandas code, runs that code in a locked-down sandbox, and replies with an answer and, when asked, a chart.



> \*\*Status:\*\* Week 2 of a 4-week build. Conversation memory, a Streamlit interface, a larger evaluation set and deployment are planned (see the roadmap).



\## What it can do



\- Upload a CSV and ask questions such as "Which region sold the most units?" or "Show a pie chart of spending by category".

\- Cleans messy data on its own: money stored as text (`$1,200`), inconsistent spelling (`Food` / `food` / `Travel `), dates stored as text, awkward column names.

\- Fixes its own mistakes: error messages (including the real column names) go back to the model, which tries again.

\- Returns charts as images, a step-by-step trace of the code it ran, and a request id.

\- Says so when the data cannot answer a question (for example "average salary" when there is no salary column).

\- Writes one structured log line per question, with timing, tools used and failures.



\## How it works



```

Browser (/demo) or API client

&#x20;       |

&#x20;  FastAPI   (/upload, /schema/{file}, /ask, /files, /demo, /health)

&#x20;       |

&#x20;  Agent loop (app/agent.py)  <---- function calling ---->  Gemini

&#x20;       |

&#x20;       +-- get\_schema(df)    describes the table: columns, types, missing values, samples

&#x20;       +-- run\_python(code)  runs pandas / matplotlib code

&#x20;                 |

&#x20;         Sandbox (tools/runner.py starts tools/worker.py in a separate process)

```



1\. The user uploads a CSV and asks a question.

2\. Gemini calls `get\_schema` to see the data, then writes pandas code and calls `run\_python`.

3\. If the code fails, the error goes back to Gemini, which fixes the code and retries (maximum 6 steps; if the cap is reached it gives its best answer from the results so far).

4\. The answer, the steps and any charts (base64 PNG) are returned.



\## Safety: running AI-written code



The model's code is treated as untrusted, and so is the uploaded data (prompt injection).



| Layer | What it does |

|---|---|

| Separate process | The code runs in its own worker process, in a throw-away folder |

| Time and memory limits | Killed after 20 seconds or above 1024 MB (a watchdog checks memory 20 times a second) |

| Clean environment | The worker cannot see variables whose names contain KEY, TOKEN, SECRET or PASSWORD |

| Code check (AST) | Refuses code that names file, network or program functions, or reaches for Python internals (`\_\_class\_\_`) |

| Audit hook | Python itself refuses file writes, reads outside Python's own folders, network access and starting programs |

| Import allowlist | Only pandas, numpy, matplotlib, math, statistics, datetime, json and re |



No Python sandbox is perfect. For real production use, add container-level isolation (for example Docker).



\## Project structure



```

app/

&#x20;   main.py        FastAPI endpoints, request ids, logging, friendly errors

&#x20;   agent.py       system prompt, tools, agent loop, retry on temporary API errors

&#x20;   models.py      Pydantic request and response models

&#x20;   logs.py        JSON-lines logger (rotating file)

&#x20;   demo.html      small browser page (upload, ask, charts, steps)

tools/

&#x20;   schema.py      get\_schema: describes a table

&#x20;   runner.py      starts the worker with time and memory limits

&#x20;   worker.py      runs the code inside the sandbox

tests/             sample CSV files (clean, messy, awkward column names, injection trap)

examples/          first experiments (Gemini call, function calling)

try\_\*.py           test and demo scripts (see Testing)

check\_all.py       runs the whole check suite

show\_logs.py       summary of the log file

FAILURES.md        failures found, their causes and fixes

```



\## Setup (Windows PowerShell)



You need Python 3.10 or newer and a free Gemini API key from https://aistudio.google.com/apikey.



```powershell

git clone https://github.com/anchal0225/data-analyst-agent.git

cd data-analyst-agent

python -m venv venv

venv\\Scripts\\activate

pip install -r requirements.txt

copy .env.example .env

notepad .env

```



Put your key in `.env`. Check that the model name is current in AI Studio.



\## Run



```powershell

uvicorn app.main:app --reload

```



\- Web page: http://127.0.0.1:8000/demo

\- API docs: http://127.0.0.1:8000/docs



Example API call (after uploading `sales.csv`):



```powershell

Invoke-RestMethod -Uri http://127.0.0.1:8000/ask -Method Post -ContentType "application/json" -Body '{"filename": "sales.csv", "question": "Which region sold the most units?"}'

```



The response has `answer`, `steps`, `charts`, `request\_id` and `seconds`.



Keep the server on your own computer for now. Do not expose it to the internet without container-level isolation.



\## Testing



```powershell

python check\_all.py        # free checks, no AI: syntax, sandbox attacks, API contract, limits

python check\_all.py --ai   # also runs the tests that use Gemini (about 30 minutes)

```



| Script | What it checks |

|---|---|

| `try\_attacks.py` | 11 direct attacks and normal-use checks against the sandbox |

| `try\_sandbox.py` | infinite loop and memory bomb are stopped; charts are captured |

| `try\_api.py` | 15 API checks with a faked agent: validation, errors, logging |

| `try\_week1.py` | 12 questions on 3 messy CSVs with known answers |

| `try\_charts.py` | 6 chart questions, image validation and a gallery page |

| `try\_malicious\_prompts.py` | malicious requests and a prompt-injection trap; checks nothing leaks |

| `try\_selfcorrect.py` | tricky column names and self-correction |



Latest recorded results: on the 12-question set, 11 of 11 automated checks passed (one question is judged by eye), and the 6 chart tests passed. A larger evaluation set is planned for Week 3. Failures found along the way, and how they were fixed, are in `FAILURES.md`.



\## Limitations



\- Results vary a little between runs because the model is not fully repeatable.

\- The test checker uses simple word matching.

\- The memory limit is checked by polling, not enforced by the operating system.

\- Each tool call starts a new Python process, which adds one to three seconds.

\- Free API plans have rate limits; the agent retries automatically.

\- There is no conversation memory yet: every question is independent.



\## Roadmap



\- Week 3: conversation memory, a Streamlit interface, an evaluation set of 30 to 50 questions with measured accuracy.

\- Week 4: Docker, deployment, architecture diagram and demo video.

