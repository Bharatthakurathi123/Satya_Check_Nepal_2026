# Individual search backends — each returns a list of
# {title, url, snippet[, date]} dicts and swallows its own failures so one
# dead engine never kills the whole retrieval run.

import xml.etree.ElementTree as ET
from urllib.parse import quote_plus

import requests
import wikipediaapi
from bs4 import BeautifulSoup
from ddgs import DDGS
from googlesearch import search as google_search

from config import FETCH_TIMEOUT, MAX_PAGE_CHARS

WIKI_USER_AGENT = "SatyaScan/1.0"


class SearchBackendsMixin:
    def search_ddgs(self, query: str, max_results: int = 4) -> list:
        """DuckDuckGo web search."""
        try:
            results = []
            with DDGS() as ddgs:
                for result in ddgs.text(query, max_results=max_results, region="wt-wt", safesearch="off"):
                    results.append(
                        {
                            "title": result.get("title", ""),
                            "url": result.get("href", ""),
                            "snippet": result.get("body", ""),
                        }
                    )
            return results
        except Exception:
            return []

    def search_ddgs_news(self, query: str, max_results: int = 4) -> list:
        """DuckDuckGo news vertical (has publish dates)."""
        try:
            results = []
            with DDGS() as ddgs:
                for result in ddgs.news(query, max_results=max_results, region="wt-wt", safesearch="off"):
                    results.append(
                        {
                            "title": result.get("title", ""),
                            "url": result.get("url", ""),
                            "snippet": result.get("body", ""),
                            "date": result.get("date", ""),
                        }
                    )
            return results
        except Exception:
            return []

    def search_google_news_rss(self, query: str, max_results: int = 4) -> list:
        url = (
            "https://news.google.com/rss/search?q="
            f"{quote_plus(query)}&hl=en-US&gl=US&ceid=US:en"
        )
        return self.search_rss_feed(url, max_results)

    def search_bing_news_rss(self, query: str, max_results: int = 4) -> list:
        url = f"https://www.bing.com/news/search?q={quote_plus(query)}&format=rss"
        return self.search_rss_feed(url, max_results)

    def search_rss_feed(self, feed_url: str, max_results: int = 4) -> list:
        """Shared RSS parser for the Google/Bing news feeds."""
        try:
            response = requests.get(feed_url, timeout=FETCH_TIMEOUT, headers={"User-Agent": "Mozilla/5.0"})
            response.raise_for_status()
            root = ET.fromstring(response.content)
            results = []
            for item in root.findall(".//item")[:max_results]:
                title = item.findtext("title", default="")
                link = item.findtext("link", default="")
                snippet = item.findtext("description", default="")
                published = item.findtext("pubDate", default="")
                if link:
                    results.append(
                        {
                            # Feed titles/descriptions often embed HTML — strip it.
                            "title": BeautifulSoup(title, "html.parser").get_text(" ", strip=True),
                            "url": link,
                            "snippet": BeautifulSoup(snippet, "html.parser").get_text(" ", strip=True),
                            "date": published,
                        }
                    )
            return results
        except Exception:
            return []

    def search_duckduckgo(self, query: str, max_results: int = 4) -> list:
        return self.search_ddgs(query, max_results)

    def search_google(self, query: str, max_results: int = 4) -> list:
        """Plain Google results (URLs only — no titles/snippets from this lib)."""
        try:
            urls = list(google_search(query, num_results=max_results, sleep_interval=1))
            return [{"title": url, "url": url, "snippet": ""} for url in urls]
        except Exception:
            return []

    def search_wikipedia(self, query: str, lang: str) -> list:
        """Direct page lookups: the query itself, then its first word."""
        results = []
        seen = set()

        try:
            wiki = wikipediaapi.Wikipedia(language=lang, user_agent=WIKI_USER_AGENT)
            candidates = [query]
            first_word = query.split()[0] if query.split() else ""
            if first_word and first_word != query:
                candidates.append(first_word)

            for candidate in candidates:
                page = wiki.page(candidate)
                if page.exists() and page.fullurl not in seen:
                    results.append(
                        {
                            "title": page.title,
                            "url": page.fullurl,
                            "snippet": page.summary[:500],
                        }
                    )
                    seen.add(page.fullurl)
                if len(results) >= 2:
                    break
        except Exception:
            return []

        return results[:2]

    def search_wikipedia_smart(self, query: str) -> list:
        """Try full query, first two words, then Nepali wiki — dedup by URL."""
        results = []
        seen = set()
        words = query.split()
        first_two = " ".join(words[:2]) if len(words) >= 2 else query

        search_plan = [
            (query, "en"),
            (first_two, "en"),
            (query, "ne"),
        ]

        for wiki_query, lang in search_plan:
            for item in self.search_wikipedia(wiki_query, lang):
                url = item.get("url", "")
                if url and url not in seen:
                    results.append(item)
                    seen.add(url)
                if len(results) >= 4:
                    return results[:4]

        return results[:4]

    def get_wikipedia_summary(self, topic: str, lang: str = "en") -> str:
        """Fetch a topic summary directly (up to 800 chars)."""
        try:
            wiki = wikipediaapi.Wikipedia(language=lang, user_agent=WIKI_USER_AGENT)
            page = wiki.page(topic)
            if page.exists():
                return page.summary[:800]

            # Fall back to the first word ('Balen Shah' → 'Balen').
            first = topic.split()[0]
            page2 = wiki.page(first)
            if page2.exists():
                return page2.summary[:800]
        except Exception:
            pass
        return ""

    def fetch_page_content(self, url: str, max_chars: int = MAX_PAGE_CHARS) -> str:
        """Pull readable text from a result page (paragraphs, else meta tags)."""
        try:
            response = requests.get(url, timeout=FETCH_TIMEOUT, headers={"User-Agent": "Mozilla/5.0"})
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "html.parser")
            paragraphs = [p.get_text(" ", strip=True) for p in soup.find_all("p")]
            text = " ".join(paragraphs)
            if len(text) < 250:
                # Thin pages: fall back to social/meta descriptions.
                meta_text = []
                for selector in [
                    {"property": "og:description"},
                    {"name": "description"},
                    {"name": "twitter:description"},
                ]:
                    tag = soup.find("meta", attrs=selector)
                    if tag and tag.get("content"):
                        meta_text.append(tag["content"])
                text = " ".join(meta_text) or soup.get_text(" ", strip=True)
            return text[:max_chars]
        except Exception:
            return ""
