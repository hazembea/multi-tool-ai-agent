import asyncio
from src.agent import Agent

async def test():
    agent = Agent()
    thread_id = 'test-session'
    
    tests = [
        ('get_current_time', 'What time is it in Tokyo?'),
        ('calculator', 'Calculate 123 * 45 + 67'),
        ('web_search', 'Search for latest Python 3.13 features'),
        ('http_get', 'Fetch https://httpbin.org/json'),
        ('write_file', 'Write hello.txt with content: Hello from agent!'),
        ('read_file', 'Read hello.txt'),
    ]
    
    for tool_name, prompt in tests:
        print(f'\n=== Testing {tool_name} ===')
        print(f'Prompt: {prompt}')
        async for event in agent.run(thread_id, prompt):
            if event['type'] == 'tool_start':
                print(f'  TOOL START: {event["name"]} args={event["args"]}')
            elif event['type'] == 'tool_end':
                result_str = str(event["result"])
                if len(result_str) > 200:
                    result_str = result_str[:200] + "..."
                print(f'  TOOL END: {event["name"]} result={result_str}')
            elif event['type'] == 'assistant':
                text = event["text"]
                if len(text) > 200:
                    text = text[:200] + "..."
                print(f'  AGENT: {text}')

asyncio.run(test())