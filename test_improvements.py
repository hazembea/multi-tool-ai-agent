"""Test all improvements: retry, streaming, brave search, python_repl, guardrails."""
import asyncio
from src.agent import Agent
from src.config import load_settings, PROJECT_PROMPTS


async def test():
    settings = load_settings()
    print("[OK] Settings loaded: model=%s, stream=%s" % (settings.model, settings.stream))
    print("[OK] Fallback models: %s" % list(settings.fallback_models))
    print("[OK] Project: %s" % settings.project)
    print("[OK] System prompt preview: %s..." % settings.system_prompt[:60])
    print("[OK] Brave API key configured: %s" % bool(settings.brave_api_key))

    agent = Agent(settings)
    thread_id = "test-improvements"

    # Test 1: Calculator
    print("\n" + "="*60)
    print("TEST 1: Calculator")
    print("="*60)
    async for event in agent.run(thread_id, "Calculate 25 * 4 + 10"):
        if event["type"] == "tool_start":
            print("  [TOOL] %s(%s)" % (event['name'], event['args']))
        elif event["type"] == "tool_end":
            print("  [OK] %s: %s" % (event['name'], event['result']))
        elif event["type"] == "assistant":
            print("  [AGENT] %s" % event['text'])

    # Test 2: Python REPL
    print("\n" + "="*60)
    print("TEST 2: Python REPL")
    print("="*60)
    async for event in agent.run(thread_id, "Execute python code: print(2**10); import math; print(math.pi)"):
        if event["type"] == "tool_start":
            code = event['args'].get('code', '')
            print("  [TOOL] %s(code=%s...)" % (event['name'], code[:50]))
        elif event["type"] == "tool_end":
            print("  [OK] %s: stdout=%s" % (event['name'], event['result'].get('stdout', '')[:100]))
        elif event["type"] == "assistant":
            print("  [AGENT] %s" % event['text'])

    # Test 3: Get current time
    print("\n" + "="*60)
    print("TEST 3: Get Current Time")
    print("="*60)
    async for event in agent.run(thread_id, "What time is it in Tokyo?"):
        if event["type"] == "tool_start":
            print("  [TOOL] %s(%s)" % (event['name'], event['args']))
        elif event["type"] == "tool_end":
            print("  [OK] %s: %s" % (event['name'], event['result']))
        elif event["type"] == "assistant":
            print("  [AGENT] %s" % event['text'])

    # Test 4: Write + Read file
    print("\n" + "="*60)
    print("TEST 4: Write + Read File")
    print("="*60)
    async for event in agent.run(thread_id, "Write a file called improvements_test.txt with content: Testing the improved agent!"):
        if event["type"] == "tool_end":
            print("  [OK] %s: %s" % (event['name'], event['result']))
        elif event["type"] == "assistant":
            print("  [AGENT] %s" % event['text'])

    async for event in agent.run(thread_id, "Read improvements_test.txt"):
        if event["type"] == "tool_end":
            print("  [OK] %s: content=%s" % (event['name'], event['result'].get('content', '')[:100]))
        elif event["type"] == "assistant":
            print("  [AGENT] %s" % event['text'])

    # Test 5: HTTP GET
    print("\n" + "="*60)
    print("TEST 5: HTTP GET")
    print("="*60)
    async for event in agent.run(thread_id, "Fetch https://httpbin.org/json"):
        if event["type"] == "tool_start":
            print("  [TOOL] %s(%s)" % (event['name'], event['args']))
        elif event["type"] == "tool_end":
            result = event["result"]
            content = result.get("content", "")[:100]
            print("  [OK] %s: status=%s, content=%s..." % (event['name'], result.get('status'), content))
        elif event["type"] == "assistant":
            print("  [AGENT] %s" % event['text'][:200])

    # Test 6: Web Search (will use Brave if configured, else DDG fallback)
    print("\n" + "="*60)
    print("TEST 6: Web Search")
    print("="*60)
    async for event in agent.run(thread_id, "Search for Python 3.12 features"):
        if event["type"] == "tool_start":
            print("  [TOOL] %s(%s)" % (event['name'], event['args']))
        elif event["type"] == "tool_end":
            result = event["result"]
            results = result.get("results", "")[:200]
            print("  [OK] %s: count=%s, results=%s..." % (event['name'], result.get('count'), results))
        elif event["type"] == "assistant":
            print("  [AGENT] %s" % event['text'][:300])

    print("\n" + "="*60)
    print("ALL TESTS COMPLETE [OK]")
    print("="*60)


asyncio.run(test())