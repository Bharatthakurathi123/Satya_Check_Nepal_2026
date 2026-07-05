# Evidence retrieval orchestrator.
#
# Composes the retrieval mixins (search backends, query building, ranking) and
# runs the async fan-out: build a small set of queries → search fast engines in
# parallel → merge/dedupe → PRE-RANK on title+snippet → fetch full text for only
# the most promising pages → rank → top 5.
#
# Speed design:
#   * A dedicated thread pool (not asyncio's tiny default executor) runs all the
#     blocking search/fetch calls in one wave instead of ~10 queued waves.
#   * DuckDuckGo (aggressively rate-limited) is called only on the two primary
#     queries; the fast news RSS feeds cover the rest.
#   * Only PAGE_FETCH_COUNT pages are downloaded (we keep the top 5), instead of 30.

import asyncio
from concurrent.futures import ThreadPoolExecutor

from config import PAGE_FETCH_COUNT
from modules.retrieval.backends import SearchBackendsMixin
from modules.retrieval.queries import QueryBuilderMixin
from modules.retrieval.ranking import EvidenceRankerMixin

# Sized so the ~two dozen blocking search + fetch calls all run concurrently
# rather than queueing behind asyncio's default min(32, cpu+4) executor.
_RETRIEVAL_POOL = ThreadPoolExecutor(max_workers=32, thread_name_prefix="retrieval")

# Hard cap per search engine. Past this budget we drop that engine's
# contribution rather than let it stall the whole run. DuckDuckGo rate-limits
# under concurrent calls and retries internally for tens of seconds, so it gets
# a shorter leash than the fast, reliable RSS/Wikipedia backends.
SEARCH_TIMEOUT = 9
DDGS_TIMEOUT = 6


class WebRetriever(SearchBackendsMixin, QueryBuilderMixin, EvidenceRankerMixin):
    @staticmethod
    async def _bounded(coro, seconds: float) -> list:
        """Await a search coroutine but give up (empty) past a time budget."""
        try:
            return await asyncio.wait_for(coro, seconds)
        except (asyncio.TimeoutError, Exception):
            return []
    async def retrieve_evidence(
        self,
        nepali_query: str,
        english_query: str,
        original_claim: str,
        emitter=None,
    ) -> list:
        loop = asyncio.get_running_loop()
        news_queries = self.build_news_queries(nepali_query, english_query, original_claim)
        if emitter:
            emitter.emit_sync("queries_built", queries=news_queries)

        async def run_search(executor_call, source: str, query_label: str) -> list:
            """Run one blocking search on the dedicated pool + stream its results."""
            items = await loop.run_in_executor(_RETRIEVAL_POOL, executor_call)
            if emitter:
                await emitter.emit(
                    "search_result",
                    query=query_label,
                    source=source,
                    items=[
                        {
                            "title": item.get("title", ""),
                            "url": item.get("url", ""),
                            "snippet": item.get("snippet", "")[:200],
                            "date": item.get("date", ""),
                        }
                        for item in items
                    ],
                )
            return items

        # Fast, throttle-tolerant news RSS on every query; each engine is bounded
        # so a single slow/rate-limited backend can't stall the whole gather.
        search_tasks = []
        for query in news_queries:
            search_tasks.append(self._bounded(
                run_search(lambda q=query: self.search_google_news_rss(q, max_results=3), "google_news", query),
                SEARCH_TIMEOUT,
            ))
            search_tasks.append(self._bounded(
                run_search(lambda q=query: self.search_bing_news_rss(q, max_results=3), "bing_news", query),
                SEARCH_TIMEOUT,
            ))

        # DuckDuckGo is rate-limited — one call per primary query, on a short leash.
        search_tasks.append(self._bounded(
            run_search(lambda: self.search_ddgs(english_query, max_results=5), "ddgs_text", english_query),
            DDGS_TIMEOUT,
        ))
        if nepali_query and nepali_query != english_query:
            search_tasks.append(self._bounded(
                run_search(lambda: self.search_ddgs(nepali_query, max_results=5), "ddgs_text", nepali_query),
                DDGS_TIMEOUT,
            ))

        # Encyclopedic anchors.
        search_tasks.append(self._bounded(
            run_search(lambda: self.search_wikipedia_smart(english_query), "wikipedia_en", english_query),
            SEARCH_TIMEOUT,
        ))
        if nepali_query and nepali_query != english_query:
            search_tasks.append(self._bounded(
                run_search(lambda: self.search_wikipedia_smart(nepali_query), "wikipedia_ne", nepali_query),
                SEARCH_TIMEOUT,
            ))

        results = await asyncio.gather(*search_tasks)

        # Merge all batches, deduplicating by normalized URL.
        merged = []
        seen = set()
        for batch in results:
            for item in batch:
                url = item.get("url", "")
                normalized = self.normalize_url(url)
                if normalized and normalized not in seen:
                    seen.add(normalized)
                    item["url"] = normalized
                    merged.append(item)

        if emitter:
            emitter.emit_sync("evidence_merged", count=len(merged))

        # Thin results: try Wikipedia on the lead entity as a backstop.
        if len(merged) < 2:
            first_word = english_query.split()[0] if english_query.split() else ""
            if first_word:
                extra = self.search_wikipedia_smart(first_word)
                for item in extra:
                    url = item.get("url", "")
                    if url and url not in seen:
                        seen.add(url)
                        merged.append(item)

        # Pre-rank cheaply on title + snippet so we only download the pages most
        # likely to matter (we keep the top 5 anyway). Fetching ~10 instead of 30
        # is the biggest single latency win.
        for item in merged:
            item.setdefault("content", item.get("snippet", ""))
        pre_ranked = self.rank_evidence(original_claim, merged)
        page_items = pre_ranked[:PAGE_FETCH_COUNT]

        async def fetch_one(item: dict, index: int, total: int) -> str:
            content = await loop.run_in_executor(_RETRIEVAL_POOL, self.fetch_page_content, item["url"])
            if emitter:
                await emitter.emit(
                    "page_fetched",
                    url=item["url"],
                    title=item.get("title", ""),
                    chars=len(content),
                    index=index,
                    total=total,
                )
            return content

        fetch_tasks = [fetch_one(item, index, len(page_items)) for index, item in enumerate(page_items)]
        contents = await asyncio.gather(*fetch_tasks) if fetch_tasks else []

        # Enrich into the evidence shape the rest of the pipeline expects.
        enriched = []
        for item, content in zip(page_items, contents):
            text = " ".join(
                part for part in [item.get("title", ""), item.get("snippet", ""), content] if part
            )
            enriched.append(
                {
                    "source": item["url"],
                    "url": item["url"],
                    "title": item.get("title", ""),
                    "content": text,
                    "published": item.get("date", ""),
                    # Devanagari characters anywhere → treat as Nepali.
                    "language": "NE" if any("ऀ" <= char <= "ॿ" for char in text) else "EN",
                }
            )

        # Always offer an encyclopedic anchor for the claim's lead entity.
        key_entity = english_query.split()[0] if english_query.split() else ""
        if key_entity:
            wiki_summary = self.get_wikipedia_summary(key_entity)
            if wiki_summary:
                wiki_url = f"https://en.wikipedia.org/wiki/{key_entity}"
                if wiki_url not in [item["url"] for item in enriched]:
                    enriched.append(
                        {
                            "source": "wikipedia.org",
                            "url": wiki_url,
                            "title": f"{key_entity} - Wikipedia",
                            "content": wiki_summary,
                            "language": "EN",
                        }
                    )

        # Final ranking on full page text; drop wrong-place evidence, keep top 5.
        ranked = self.rank_evidence(original_claim, enriched)
        on_topic = [item for item in ranked if not item.get("off_topic")]
        top_ranked = (on_topic or ranked)[:5]
        if emitter:
            emitter.emit_sync(
                "evidence_ranked",
                items=[
                    {
                        "title": item.get("title", ""),
                        "url": item.get("url", ""),
                        "score": item.get("relevance", 0.0),
                        "language": item.get("language", ""),
                    }
                    for item in top_ranked
                ],
            )
        return top_ranked
