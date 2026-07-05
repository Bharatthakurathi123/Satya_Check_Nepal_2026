import asyncio
from duckduckgo_search import DDGS
import requests
import wikipediaapi

print("=== TEST 1: Direct DuckDuckGo ===")
try:
    with DDGS() as ddgs:
        results = list(ddgs.text("Nepal population", max_results=3))
        print(f"DDG results: {len(results)}")
        for r in results:
            print(f"  {r.get('title','')[:50]}")
except Exception as e:
    print(f"DDG FAILED: {e}")

print("\n=== TEST 2: Wikipedia API ===")
try:
    wiki = wikipediaapi.Wikipedia(
        language="en", user_agent="SatyaScan/1.0"
    )
    page = wiki.page("Nepal")
    print(f"Wiki found: {page.exists()}")
    print(f"Summary: {page.summary[:150]}")
except Exception as e:
    print(f"WIKI FAILED: {e}")

print("\n=== TEST 3: Direct HTTP to Wikipedia ===")
try:
    url = "https://en.wikipedia.org/api/rest_v1/page/summary/Nepal"
    r = requests.get(url, timeout=5)
    data = r.json()
    print(f"Status: {r.status_code}")
    print(f"Extract: {data.get('extract','')[:150]}")
except Exception as e:
    print(f"HTTP FAILED: {e}")

print("\n=== TEST 4: Wikipedia REST for population ===")
try:
    url = "https://en.wikipedia.org/api/rest_v1/page/summary/Demographics_of_Nepal"
    r = requests.get(url, timeout=5)
    data = r.json()
    print(f"Extract: {data.get('extract','')[:200]}")
except Exception as e:
    print(f"FAILED: {e}")
