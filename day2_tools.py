import os
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv(override=True)
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
MODEL = os.getenv("GEMINI_MODEL")


# 1. The real function (fake data for now)
def get_weather(city: str) -> dict:
    fake_data = {
        "pune": {"temp_c": 29, "condition": "Sunny"},
        "mumbai": {"temp_c": 32, "condition": "Humid"},
        "delhi": {"temp_c": 18, "condition": "Foggy"},
    }
    return fake_data.get(city.lower(), {"temp_c": 25, "condition": "Clear"})


# 2. Tell Gemini the tool exists (name, what it does, what input it needs)
weather_tool = types.FunctionDeclaration(
    name="get_weather",
    description="Get the current weather for a city.",
    parameters={
        "type": "object",
        "properties": {
            "city": {"type": "string", "description": "City name, e.g. Pune"}
        },
        "required": ["city"],
    },
)
config = types.GenerateContentConfig(
    tools=[types.Tool(function_declarations=[weather_tool])]
)

# 3. A list of tools our code can run
TOOLS = {"get_weather": get_weather}

# 4. Ask a question
question = "What's the weather in pune?"
contents = [types.Content(role="user", parts=[types.Part(text=question)])]

# 5. The loop: keep going until Gemini gives a text answer (max 5 rounds)
for step in range(5):
    response = client.models.generate_content(
        model=MODEL, contents=contents, config=config
    )
    calls = response.function_calls

    # No tool calls = Gemini is done, print the answer
    if not calls:
        print("Final answer:", response.text)
        break

    # Remember what Gemini said
    contents.append(response.candidates[0].content)

    # Run EVERY tool Gemini asked for
    result_parts = []
    for call in calls:
        print("Gemini wants to call:", call.name, dict(call.args))
        result = TOOLS[call.name](**call.args)
        print("Function returned:", result)
        result_parts.append(
            types.Part.from_function_response(
                name=call.name, response={"result": result}
            )
        )

    # Send all results back together
    contents.append(types.Content(role="user", parts=result_parts))