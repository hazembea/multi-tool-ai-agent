import httpx
import re

url = "https://html.duckduckgo.com/html/"
headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
data = {'q': 'Python 3.13 features'}

resp = httpx.post(url, headers=headers, data=data, timeout=15, follow_redirects=True)
html = resp.text

# Find result blocks
result_blocks = re.findall(r'<div class="result[^"]*">(.*?)</div>\s*<div class="clear"></div>', html, re.DOTALL)
print(f"Found {len(result_blocks)} blocks")

for i, block in enumerate(result_blocks[:3]):
    print(f"\n=== Block {i} ===")
    # Title
    title_match = re.search(r'class="result__title">.*?<a[^>]*href="([^"]+)"[^>]*>([^<]+)</a>', block, re.DOTALL)
    if title_match:
        print(f"Title: {title_match.group(2)}")
        print(f"Link: {title_match.group(1)}")
    
    # Snippet - try different patterns
    snippet_match = re.search(r'class="result__snippet"[^>]*href="[^"]*"[^>]*>([^<]+)</a>', block)
    if snippet_match:
        print(f"Snippet1: {snippet_match.group(1)}")
    else:
        # Try without href in pattern
        snippet_match2 = re.search(r'class="result__snippet"[^>]*>([^<]+)</a>', block)
        if snippet_match2:
            print(f"Snippet2: {snippet_match2.group(1)}")
        else:
            # Try to find any text in result__snippet
            snippet_match3 = re.search(r'class="result__snippet"[^>]*>(.*?)</a>', block, re.DOTALL)
            if snippet_match3:
                print(f"Snippet3: {snippet_match3.group(1)[:200]}")
            else:
                print("No snippet found")
                # Print part of block for debugging
                print(f"Block preview: {block[:500]}")