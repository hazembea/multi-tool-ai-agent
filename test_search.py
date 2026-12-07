import asyncio
from src.tools import web_search

async def test():
    result = await web_search("Python 3.13 features", max_results=5)
    print(result)

asyncio.run(test())