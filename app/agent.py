import os

from dotenv import load_dotenv
from google import genai
from google.genai import types

from tools.runner import run_python
from tools.schema import get_schema

load_dotenv(override=True)
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
MODEL = os.getenv("GEMINI_MODEL")
MAX_STEPS = 6

SYSTEM_PROMPT = """You are a careful data analyst. The user has uploaded a CSV file, \
loaded as a pandas DataFrame named df.

Rules:
1. First call get_schema to see the columns and types. Never guess column names.
2. To calculate anything, call run_python with pandas code. The table is df; pd and np are \
available. You may only import pandas, numpy, math, statistics, datetime, json and re.
3. ALWAYS use print(...) to show results, because only printed text is returned.
4. Never do arithmetic in your head. Use run_python for every number you report.
5. If run_python returns an error, read it, fix your code and try again.
6. Finish with a short, clear answer in plain English that quotes the numbers from the tool \
output. If the data cannot answer the question, say so."""

schema_tool = types.FunctionDeclaration(
    name="get_schema",
    description=(
        "Get the table's size, column names, data types, missing-value counts, "
        "sample rows and number statistics. Call this first."
    ),
)

python_tool = types.FunctionDeclaration(
    name="run_python",
    description=(
        "Run pandas code on the table (variable df; pd and np are available). "
        "Only printed output is returned, so always use print()."
    ),
    parameters={
        "type": "object",
        "properties": {
            "code": {"type": "string", "description": "Python code to run. It must print its results."}
        },
        "required": ["code"],
    },
)

config = types.GenerateContentConfig(
    system_instruction=SYSTEM_PROMPT,
    tools=[types.Tool(function_declarations=[schema_tool, python_tool])],
)


def call_tool(name, args, df):
    if name == "get_schema":
        return get_schema(df)
    if name == "run_python":
        return run_python(args.get("code", ""), df)
    return {"error": f"Unknown tool: {name}"}


def summarize(name, args, result):
    if name == "get_schema":
        text = f"{result['rows']} rows, {result['columns_count']} columns"
        return {"tool": name, "code": None, "success": True, "output": text}
    if name == "run_python":
        text = result["output"] if result["success"] else result["error"]
        return {"tool": name, "code": args.get("code"), "success": result["success"], "output": text}
    return {"tool": name, "code": None, "success": False, "output": str(result)}


def run_agent(question: str, df) -> dict:
    contents = [types.Content(role="user", parts=[types.Part(text=question)])]
    steps = []

    for _ in range(MAX_STEPS):
        response = client.models.generate_content(model=MODEL, contents=contents, config=config)
        calls = response.function_calls

        if not calls:
            return {"answer": response.text or "No answer was produced.", "steps": steps}

        contents.append(response.candidates[0].content)

        result_parts = []
        for call in calls:
            args = dict(call.args or {})
            result = call_tool(call.name, args, df)
            steps.append(summarize(call.name, args, result))
            result_parts.append(
                types.Part.from_function_response(name=call.name, response={"result": result})
            )
        contents.append(types.Content(role="user", parts=result_parts))

    return {"answer": f"I could not finish within {MAX_STEPS} steps.", "steps": steps}