import os
import time

from dotenv import load_dotenv
from google import genai
from google.genai import errors
from google.genai import types

from tools.runner import run_python
from tools.schema import get_schema

load_dotenv(override=True)
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
MODEL = os.getenv("GEMINI_MODEL")
MAX_STEPS = 6
RETRY_CODES = {429, 500, 502, 503, 504}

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

SYSTEM_PROMPT += """

Data cleaning tips:
- Use the exact column names from get_schema, including spaces and symbols, for example df['Math Score'].
- Before grouping or filtering by a text column, print its unique values. Clean it with .str.strip().str.lower() if the spelling or capital letters are inconsistent.
- If numbers are stored as text (for example '$1,200'), remove the symbols and convert them with pd.to_numeric before calculating.
- Dates may be stored as text. Convert them with pd.to_datetime before filtering by month or year.
- Missing values are ignored by most pandas calculations. Mention it in your answer when they affect a result.
- Each run_python call starts again from the original df. New columns and variables from earlier calls are not kept, so put every step of the calculation in the same call.
- If the user asks for a chart, plot or graph, use matplotlib: plt is already available. Create the figure with plt.figure(figsize=(8, 5)), add a title and axis labels, and call plt.tight_layout(). Do NOT call plt.show() or plt.savefig(); the chart is captured automatically. Make one chart per request unless asked for more, and also print the numbers you plotted.
- If the new question refers to earlier ones (for example 'that', 'it', 'the same', 'now split it by month'), use the earlier questions, answers and code shown under 'Earlier in this conversation'. Re-run the whole calculation with run_python (earlier variables are not kept) and never copy numbers from earlier answers.
- Be efficient: do the whole calculation in one run_python call when you can, print everything you need, and answer as soon as you have the result.
"""

WRAP_UP = """

You have used all your steps. Using only the results above, give your best final answer now. Do not call any tools. If the results are not enough, say what is missing."""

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
        "Only printed output is returned, so always use print(). "
        "The matplotlib module is available as plt; charts are captured automatically. "
        "Every call starts fresh from the original table: columns and variables from earlier "
        "calls are NOT kept, so do the whole calculation in one call."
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


def generate(contents):
    """Call Gemini; if we hit the rate limit (429), wait and try again."""
    for attempt in range(4):
        try:
            return client.models.generate_content(model=MODEL, contents=contents, config=config)
        except errors.APIError as e:
            if e.code in RETRY_CODES and attempt < 3:
                time.sleep(20 * (attempt + 1))
                continue
            raise


def call_tool(name, args, df):
    if name == "get_schema":
        return get_schema(df)
    if name == "run_python":
        return run_python(args.get("code", ""), df)
    return {"error": f"Unknown tool: {name}"}


def for_model(result):
    """Remove the (large) chart images before the result goes back to Gemini."""
    if isinstance(result, dict) and "charts" in result:
        slim = {key: value for key, value in result.items() if key != "charts"}
        slim["charts_created"] = len(result["charts"])
        return slim
    return result


def summarize(name, args, result):
    if name == "get_schema":
        text = f"{result['rows']} rows, {result['columns_count']} columns"
        return {"tool": name, "code": None, "success": True, "output": text}
    if name == "run_python":
        text = result["output"] if result["success"] else result["error"]
        return {
            "tool": name,
            "code": args.get("code"),
            "success": result["success"],
            "output": text,
            "charts_created": len(result.get("charts", [])),
        }
    return {"tool": name, "code": None, "success": False, "output": str(result)}


def run_agent(question: str, df) -> dict:
    contents = [types.Content(role="user", parts=[types.Part(text=question)])]
    steps = []
    charts = []

    for _ in range(MAX_STEPS):
        response = generate(contents)
        calls = response.function_calls

        if not calls:
            return {
                "answer": response.text or "No answer was produced.",
                "steps": steps,
                "charts": charts,
            }

        contents.append(response.candidates[0].content)

        result_parts = []
        for call in calls:
            args = dict(call.args or {})
            result = call_tool(call.name, args, df)
            if isinstance(result, dict):
                charts.extend(result.get("charts", []))
            steps.append(summarize(call.name, args, result))
            result_parts.append(
                types.Part.from_function_response(
                    name=call.name, response={"result": for_model(result)}
                )
            )
        contents.append(types.Content(role="user", parts=result_parts))

    # Out of steps: ask for the best answer from what we already have (no more tools)
    try:
        wrap_config = types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT + WRAP_UP,
            tools=config.tools,
            tool_config=types.ToolConfig(
                function_calling_config=types.FunctionCallingConfig(mode="NONE")
            ),
        )
        response = client.models.generate_content(model=MODEL, contents=contents, config=wrap_config)
        if response.text:
            return {"answer": response.text, "steps": steps, "charts": charts, "wrapped_up": True}
    except Exception:
        pass
    return {
        "answer": f"I could not finish within {MAX_STEPS} steps.",
        "steps": steps,
        "charts": charts,
    }