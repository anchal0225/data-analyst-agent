import os
from dotenv import load_dotenv
from google import genai

load_dotenv(override=True)  # reads your .env file

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

response = client.models.generate_content(
    model=os.getenv("GEMINI_MODEL"),
    contents="Explain what a CSV file is in one simple sentence.",
)

print(response.text)
