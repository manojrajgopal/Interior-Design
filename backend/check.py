from groq import Groq
from dotenv import load_dotenv
import os

load_dotenv()

# Replace with your API key
client = Groq(api_key=os.getenv("GROQ_API_KEY"))


response = client.chat.completions.create(
    model="llama-3.1-8b-instant",
    messages=[
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Say hello in a funny way!"}
    ]
)

print(response.choices[0].message.content)
