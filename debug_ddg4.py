import httpx
from urllib.parse import quote_plus

# Try POST to html.duckduckgo.com
url = 'https://html.duckduckgo.com/html/'
headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
data = {'q': 'Python 3.13 features'}

resp = httpx.post(url, headers=headers, data=data, timeout=15, follow_redirects=True)
# Print more to see results
print(resp.text[5000:15000])