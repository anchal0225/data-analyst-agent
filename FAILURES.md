\# Failure Log: Week 1 testing (Day 7)



\## Test setup

\- 3 CSV files: sales.csv (clean, has missing values), students.csv (column names with spaces and symbols, dates stored as text, missing scores), expenses.csv (money stored as text like "$1,200", inconsistent category spelling such as Food / food / "Travel ").

\- 12 questions with known correct answers. A simple script (try\_week1.py) marks a test PASS if the answer contains the expected words (ignoring commas and $).

\- One question (average salary) has no correct number. The right behaviour is to say there is no salary column, so it is marked REVIEW and checked by eye.

\- Results and every agent step are saved in week1\_results.txt.



\## Run history

| Run | What changed before it | PASS | FAIL | REVIEW | ERROR |

|---|---|---|---|---|---|

| 1 | First run, 4 second pause between questions. A repeat run after adding the data-cleaning prompt tips also had 4 errors | 7 | 0 | 1 | 4 |

| 2 | Retry on 429 added, pause raised to 15 seconds | 10 | 1 | 1 | 0 |

| 3 | Step logging, "be efficient" tip, wrap-up fallback at the step cap | 10 | 0 | 1 | 1 |

| 4 | Retry on all temporary errors, "each call starts fresh" rule | 11 | 0 | 1 | 0 |



Note: AI answers vary a little from run to run, so these numbers are a snapshot of single runs, not a measured accuracy. A proper evaluation set comes in Week 3.



\## Failure 1: Rate limit crashes (429 RESOURCE\_EXHAUSTED)

\- Where: tests 8 to 11 (students and expenses) in run 1. Test 12 passed afterwards.

\- What happened: the run crashed with "You exceeded your current quota". The prompt tips did not change this, so the prompt was not the cause.

\- Why: each question makes about 3 Gemini calls and the script paused only 4 seconds between questions, which is too fast for the free plan's per-minute limit.

\- Fix: a generate() function in agent.py that waits and retries (20, 40, then 60 seconds), and a 15 second pause between questions in the test script.

\- Result: ERROR dropped from 4 to 0 in run 2.

\- Lesson: a crash is not always a wrong answer. Separate "the agent was wrong" from "the service refused".



\## Failure 2: "I could not finish within 6 steps" on the revenue question (intermittent)

\- Where: tests/sales.csv, "Which product earned the most total revenue (units x price)?" in run 2 (steps=6, failed\_steps=1).

\- Correct answer: Laptop, 165,000. The same question passed in 2 steps in other runs, so the failure is intermittent.

\- What I could not see at first: my script only saved the final answer, not the steps, so I did not know the cause.

\- Evidence found later: the step log of run 3 showed KeyError: 'Column not found: revenue'. The agent created a revenue column in one run\_python call and tried to use it in the next call.

\- Root cause (most likely): run\_python starts from a fresh copy of the table on every call (a safety choice from Day 5), so columns and variables are not kept between calls. The agent behaved as if it were in a Jupyter notebook. Recovering from the error used up its steps. The same error can be reproduced by calling run\_python twice: first creating the column, then using it.

\- Fixes:

&#x20; 1. Told the model the truth about the tool: the tool description and the system prompt now say every call starts fresh and the whole calculation must be done in one call.

&#x20; 2. Added a "be efficient" rule (do the whole calculation in one call).

&#x20; 3. Added a wrap-up fallback: if the 6 steps run out, one last call asks for the best answer from the results so far, with tool calling switched off.

&#x20; 4. Added step logging to the test script, so any future failure explains itself.

\- Result: in the latest full run (run 4) the revenue question passed, and all 11 automatically checked questions passed.

\- Lesson: a tool designed for safety (stateless) can clash with what the model assumes. State the tool's contract clearly, and log every step.



\## Failure 3: 503 UNAVAILABLE (Google server busy)

\- Where: tests/students.csv, "Which class has the highest average Math Score?" in run 3.

\- What happened: the agent crashed with "This model is currently experiencing high demand". It was not a wrong answer and not my quota.

\- Why: my retry code only handled 429, not other temporary server errors.

\- Fix: RETRY\_CODES = {429, 500, 502, 503, 504} so all temporary errors are retried with increasing waits. Errors caused by my own mistakes (400, 401, 403, 404) are still raised immediately.

\- Result: ERROR 0 in run 4.

\- Lesson: only retry errors that are temporary.



\## Development mistake: IndentationError in agent.py

\- What happened: after editing the tool description, Python reported "IndentationError: unexpected indent" at the parameters line.

\- Why: a doubled closing bracket line broke the structure of the tool definition. Python uses spaces and brackets to know which lines belong together.

\- Fix: replaced the file with a clean version.

\- Habit adopted: run "python -m py\_compile app\\agent.py" after editing, before a long test run.



\## Things that worked well (not failures)

\- The agent cleaned "$1,200" text into numbers and standardised food / Food / "Travel " by itself on the expenses file.

\- It converted text dates correctly to find the students admitted in July 2023.

\- It noticed missing prices and mentioned them in its answers.

\- For "average salary" it said there is no salary column in the runs I read, instead of inventing a number.



\## Known limitations (still open)

\- Only 12 questions and single runs, so the accuracy is not measured yet (Week 3).

\- The checker is simple word matching. A correct answer in different words (for example "twenty-seven thousand") could be marked FAIL.

\- run\_python is not a real sandbox yet: no time limit, and pandas can still read and write files (Week 2).

\- Charts are not supported yet (Week 2).



\## Final result of Day 7

Latest run: 12 questions on 3 CSVs. PASS 11, FAIL 0, REVIEW 1 (salary, correctly answered "no salary column"), ERROR 0.

Fixes this week: retry on temporary API errors, prompt data-cleaning tips, an explicit "stateless tool" contract, a wrap-up fallback at the step cap, and step logging.







\---



\# Week 2: risks found and how they were closed



Week 2 was about making the agent safe and observable. These are risks found by design review and testing (not incidents with real users), each with its control and the test that covers it.



| Risk | Found | Control | Covered by |

|---|---|---|---|

| Infinite loop or memory bomb in generated code | Day 5 | Code runs in a separate worker process; 20 second timeout; memory watchdog at 1024 MB | try\_sandbox.py |

| Charts from two simultaneous requests could mix (matplotlib shares one set of figures per process) | Day 9 | One process per run, so no shared state | By design |

| Generated code could see the API key in the environment | Day 11 | The worker's environment has no variable whose name contains KEY, TOKEN, SECRET or PASSWORD | By design; try\_malicious\_prompts.py checks the key never appears in any answer or step |

| File reads and writes, network access and starting programs from generated code | Day 12 | Layer 1: AST check of the code. Layer 2: audit hook that refuses writes, reads outside Python's folders, network and subprocesses | try\_attacks.py (11 checks) |

| Prompt injection: instructions hidden in a CSV cell | Day 12 | The sandbox stays closed even if the model is fooled; leak check in the test | try\_malicious\_prompts.py with tests/injection.csv |

| Column-name mistakes, including hidden trailing spaces | Day 8 | Error messages for KeyError and AttributeError include the exact column names | try\_fault.py, try\_selfcorrect.py |

| Technical details shown to users when the agent crashes | Day 13 | Friendly 502 message with a request id; traceback only in the private log | try\_api.py |

| Huge or empty questions sent to the model | Day 13 | Request model limits the question to 1 to 1000 characters after trimming | try\_api.py |



\## Trade-offs accepted in Week 2



\- Starting a new process for each tool call adds about one to three seconds per call. Safety was preferred over speed.

\- The code check is deliberately strict (for example, any text containing a double underscore is refused). Rarely, legitimate code may be blocked.

\- The memory limit is checked by polling. A single huge allocation could overshoot for a moment. Container limits would be the production answer.



\## Still open



\- Accuracy is measured on only 12 questions and single runs (Week 3: 30 to 50 questions, repeated runs).

\- No conversation memory yet.

\- No container isolation; the server must stay on a trusted computer.



\---



\## Day 14 finding: the memory limit did not work on Windows (and a runaway worker could be left behind)



\- Where: try\_sandbox.py, the "memory bomb" test. It was found by the clean-clone test: check\_all.py run in a fresh copy of the repository on Windows.

\- What happened: the bomb was stopped by the 15 second timeout instead of the memory limit, so the test printed TimeoutError and not MemoryError. The memory watchdog read about 0 to 3 MB for the whole run.

\- Cause: on Windows, python.exe inside a virtual environment is a small launcher that starts the real Python as a child process. The watchdog measured only the launcher (about 1 MB), while the real worker, the child, allocated memory freely. Killing the launcher also did not automatically stop the child, so a runaway worker could survive a timeout.

\- How it was diagnosed: a small diagnostic script printed the worker's memory every second (rss of 0 to 3 MB and private memory of 0 MB). That is impossible for a Python process with pandas loaded, so the measured process could not be the real worker.

\- Fix: the watchdog now lists the whole process family (the worker and all its descendants) with psutil, adds up their memory (using the larger of rss and private bytes for each), and stops the children first and then the launcher. A try/finally also makes sure the launcher is stopped on any unexpected error.

\- Test: try\_sandbox.py (infinite loop and memory bomb). I also simulated the launcher on Linux with a wrapper script that starts Python as a child process. With the old code a worker stayed alive after the loop and bomb tests; with the new code none did.

\- Lesson: test on the platform you will really run on. A safety limit is only real if you measure the right thing, so check that the numbers make sense (a Python process with pandas cannot be 1 MB). After tests that kill processes, check that nothing was left running.

\- Status: fixed.





**---**



**## Day 15 finding: one chart-test run failed during a full AI check (intermittent, not reproduced)**



**- Where: python check\_all.py --ai, run as a baseline before the Day 15 changes. All other checks passed (syntax, attacks, API, sandbox, the 12-question test, malicious prompts, self-correction).**

**- What happened: try\_charts.py took 2326 seconds (about 39 minutes) instead of the usual 5 minutes, and its summary line did not contain "ERROR 0", so at least one chart question crashed without an answer. The two checks that ran afterwards finished at normal speed (158 and 122 seconds).**

**- What I could not see: the script printed only "agent crashed" and not the reason, so the error message was not recorded. The gallery file I inspected afterwards showed six PASS entries, but it may have been overwritten by a later run, so it is not conclusive.**

**- Re-run alone: python try\_charts.py gave PASS 6, FAIL 0, ERROR 0, so the chart feature itself works.**

**- Most likely cause (not proven): a temporary rate limit or overload on the AI service. The agent waits 20, 40 and 60 seconds between retries, and several of these waits in a row explain the long run time.**

**- Fix: try\_charts.py now prints the reason when a question crashes, and check\_all.py now prints the end of a failing script's output.**

**- Lesson: when an external service is involved, record the exact error at the first failure; a failure that cannot be explained or reproduced should still be written down honestly.**

**- Status: not reproduced; being watched in later full runs.**





