"""Quick security verification tests."""
from src.tools import sanitize_tool_output

# Test tool output sanitization
xss_output = '<script>alert("xss")</script>'
sanitized = sanitize_tool_output(xss_output)
print(f'XSS sanitized: {sanitized}')
assert '&lt;script&gt;' in sanitized, 'XSS should be escaped'

null_output = 'hello\x00world'
sanitized = sanitize_tool_output(null_output)
print(f'Null byte removed: {repr(sanitized)}')
assert '\x00' not in sanitized, 'Null bytes should be removed'

long_output = 'x' * 20000
sanitized = sanitize_tool_output(long_output)
print(f'Long output truncated: {len(sanitized)} chars (was {len(long_output)})')
assert len(sanitized) < 20000, 'Long output should be truncated'

# Test dict sanitization
dict_output = {'result': '<script>bad</script>', 'data': 'safe'}
sanitized = sanitize_tool_output(dict_output)
print(f'Dict sanitized: {sanitized}')
assert '&lt;script&gt;' in str(sanitized)

# Test python_repl sandbox (dunder access blocked)
from src.tools import python_repl
import asyncio

async def test_repl():
    # Test dunder access blocked
    result = await python_repl("print(().__class__.__mro__)")
    print(f'Dunder blocked: {result}')
    assert 'forbidden' in str(result).lower() or 'error' in str(result).lower(), 'Dunder should be blocked'

    # Test forbidden import
    result = await python_repl("import os; print(os.listdir('.'))")
    print(f'Import blocked: {result}')
    assert 'not allowed' in str(result).lower() or 'forbidden' in str(result).lower(), 'Import should be blocked'

    # Test safe code works
    result = await python_repl("print(2+2); import math; print(math.pi)")
    print(f'Safe code: {result}')
    assert result.get('returncode') == 0, 'Safe code should run'
    assert '4' in result.get('stdout', ''), 'Should output 4'

asyncio.run(test_repl())

print()
print('All security tests PASS')