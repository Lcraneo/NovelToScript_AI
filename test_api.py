import os
import asyncio
from openai import AsyncOpenAI

async def test_api():
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        print("ERROR: DEEPSEEK_API_KEY not set")
        return
    
    print(f"API Key found: {api_key[:10]}...")
    
    try:
        client = AsyncOpenAI(api_key=api_key, base_url="https://api.deepseek.com")
        response = await client.chat.completions.create(
            model="deepseek-chat",
            messages=[{"role": "user", "content": "Hello, what is your name?"}],
            max_tokens=50
        )
        print(f"Response: {response.choices[0].message.content}")
        print("API test PASSED!")
    except Exception as e:
        print(f"API test FAILED: {e}")

if __name__ == "__main__":
    asyncio.run(test_api())
