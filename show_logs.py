import json
import os
from collections import Counter
from pathlib import Path

path = Path(os.getenv("AGENT_LOG_DIR", "logs")) / "agent.jsonl"
if not path.exists():
    raise SystemExit("No log file yet. Ask the agent a question first.")

records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
asks = [r for r in records if r["event"] == "ask"]
errors = [r for r in records if r["event"] == "ask_error"]

print(f"{'time':20} {'id':9} {'sec':>6} {'steps':>5} {'failed':>6}  question")
for r in asks[-15:]:
    print(
        f"{r['time'][:19]:20} {r['request_id']:9} {r['seconds']:6.1f} "
        f"{r['steps']:5d} {r['failed_steps']:6d}  {r['question'][:45]}"
    )

print("=" * 60)
print(f"questions answered : {len(asks)}")
print(f"agent crashes      : {len(errors)}")
if asks:
    average = sum(r["seconds"] for r in asks) / len(asks)
    with_failures = sum(1 for r in asks if r["failed_steps"] > 0)
    wrapped = sum(1 for r in asks if r["wrapped_up"])
    tools = Counter(tool for r in asks for tool in r["tools"])
    print(f"average seconds    : {average:.1f}")
    print(f"had a failed step  : {with_failures} of {len(asks)}")
    print(f"hit the step cap   : {wrapped} of {len(asks)}")
    print(f"tool calls         : {dict(tools)}")
for r in errors[-3:]:
    print(f"CRASH {r['request_id']}: {r['error']}")