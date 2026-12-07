import asyncio
from src.agent import Agent

async def test():
    agent = Agent()
    thread_id = 'demo-test'
    
    tests = [
        'What time is it in Berlin?',
        'Calculate 45 * 32 + 100',
        'Search for latest AI news December 2024',
        'Fetch https://api.github.com/users/octocat',
        'Create a file demo.md with content: # Hello from agent test',
        'Read demo.md',
    ]
    
    for prompt in tests:
        print(f"\n{'='*60}")
        print(f"YOU: {prompt}")
        print(f"{'='*60}")
        async for event in agent.run(thread_id, prompt):
            if event['type'] == 'tool_start':
                print(f'  TOOL: {event["name"]}({event["args"]})')
            elif event['type'] == 'tool_end':
                result = str(event['result'])
                print(f'  RESULT: {result[:300]}{"..." if len(result)>300 else ""}')
            elif event['type'] == 'assistant':
                print(f'  AGENT: {event["text"][:500]}{"..." if len(event["text"])>500 else ""}')

asyncio.run(test())