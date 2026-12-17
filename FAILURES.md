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

