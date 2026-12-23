import time

import pandas as pd

from app.agent import run_agent
from app.memory import ConversationStore, contextual_question, make_turn, worth_remembering

# Each conversation: (csv file, [(question, words the answer must contain, charts needed)])
CONVERSATIONS = [
    ("tests/sales.csv", [
        ("What is the total units sold per region?", ["south", "14"], 0),
        ("Now show that as a bar chart.", [], 1),
        ("Which of those regions has the lowest total?", ["north", "5"], 0),
    ]),
    ("tests/expenses.csv", [
        ("What is the total spent on food?", ["5870"], 0),
        ("And on travel?", ["1530"], 0),
        ("What is the sum of those two amounts?", ["7400"], 0),
    ]),
    ("tests/students.csv", [
        ("Which class has the highest average Math Score?", ["10a", "82"], 0),
        ("What is the average Science Score for that class?", ["88.3"], 0),
    ]),
]


def normalize(text):
    return text.lower().replace(",", "").replace("$", "")


store = ConversationStore()
passed = 0
total = 0

for number, (path, turns_to_ask) in enumerate(CONVERSATIONS, start=1):
    df = pd.read_csv(path)
    session_id = f"test-{number}"
    print(f"--- Conversation {number}: {path}")
    for question, expect, charts_needed in turns_to_ask:
        total += 1
        history = store.history(session_id, path)
        try:
            result = run_agent(contextual_question(history, question), df)
        except Exception as e:
            print(f"ERROR | {question}\n      {str(e)[:200]}\n")
            time.sleep(15)
            continue

        answer = normalize(result["answer"])
        missing = [word for word in expect if word not in answer]
        enough_charts = len(result["charts"]) >= charts_needed
        ok = not missing and enough_charts
        passed += ok
        if worth_remembering(result):
            store.add(session_id, make_turn(path, question, result))

        print(f"{'PASS' if ok else 'FAIL'}  | {question}   (earlier turns used: {len(history)})")
        if missing:
            print("      answer is missing:", ", ".join(missing))
        if not enough_charts:
            print("      expected a chart but none was returned")
        print("      ANSWER:", result["answer"][:200].replace("\n", " "), "\n")
        time.sleep(15)

print("=" * 60)
print(f"PASS {passed} of {total}")