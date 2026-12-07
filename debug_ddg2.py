import httpx
from urllib.parse import quote_plus

# Try lite.duckduckgo.com
url = f'https://lite.duckduckgo.com/lite/?q={quote_plus("Python 3.13 features")}'
headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}

resp = httpx.get(url, headers=headers, timeout=15, follow_redirects=True)
print(resp.text[:5000])