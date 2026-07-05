import asyncio
from modules.web_retriever import WebRetriever

retriever = WebRetriever()

def test_duckduckgo_returns_list():
    results = retriever.search_duckduckgo("Nepal capital Kathmandu")
    assert isinstance(results, list)
    print(f"DDG results: {len(results)}")

def test_wikipedia_english():
    results = retriever.search_wikipedia("Kathmandu", "en")
    assert isinstance(results, list)
    if results:
        assert "url" in results[0]
        print(f"Wiki title: {results[0]['title']}")

def test_fetch_page_content():
    content = retriever.fetch_page_content("https://en.wikipedia.org/wiki/Nepal")
    assert isinstance(content, str)
    print(f"Fetched {len(content)} chars")

def test_retrieve_evidence():
    async def run():
        evidence = await retriever.retrieve_evidence(
            "नेपालको राजधानी काठमाडौं हो",
            "The capital of Nepal is Kathmandu",
            "The capital of Nepal is Kathmandu"
        )
        return evidence

    evidence = asyncio.run(run())
    assert isinstance(evidence, list)
    print(f"\nEvidence items returned: {len(evidence)}")
    for item in evidence:
        print(f"  [{item['language']}] {item['title'][:50]} — {item['url'][:50]}")
