import httpx
import re

url = "https://html.duckduckgo.com/html/"
headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
data = {'q': 'Python 3.13 features'}

resp = httpx.post(url, headers=headers, data=data, timeout=15, follow_redirects=True)
html = resp.text

# Find all result divs - they start with class="result results_links
# Split by the opening of each result div
# Pattern: <div class="result results_links results_links_deep web-result ">
result_starts = [m.start() for m in re.finditer(r'<div class="result results_links', html)]
print(f"Found {len(result_starts)} result starts")

for i, start in enumerate(result_starts[:5]):
    end = result_starts[i+1] if i+1 < len(result_starts) else start + 5000
    block = html[start:end]
    print(f"\n=== Block {i} ===")
    # Title
    title_match = re.search(r'class="result__title">.*?<a[^>]*href="([^"]+)"[^>]*>([^<]+)</a>', block, re.DOTALL)
    if title_match:
        print(f"Title: {title_match.group(2)}")
        print(f"Link: {title_match.group(1)}")
    
    # Snippet
    snippet_match = re.search(r'class="result__snippet"[^>]*>(.*?)</a>', block, re.DOTALL)
    if snippet_match:
        print(f"Snippet: {snippet_match.group(1)[:150]}")
    
    # Display URL
    url_match = re.search(r'class="result__url"[^>]*href="([^"]+)"[^>]*>([^<]+)</a>', block)
    if url_match:
        print(f"Display URL: {url_match.group(2)}")