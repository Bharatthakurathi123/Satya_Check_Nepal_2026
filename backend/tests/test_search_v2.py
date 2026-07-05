import asyncio
from modules.web_retriever import WebRetriever
from modules.input_processor import InputProcessor

retriever = WebRetriever()
processor = InputProcessor()

def test_wikipedia_nepali_population():
    """Wikipedia must find Nepal population info"""
    results = retriever.search_wikipedia_smart("Nepal population")
    print(f"\nNepal population results: {len(results)}")
    for r in results:
        print(f"  {r['title']}: {r['snippet'][:100]}")
    assert len(results) > 0

def test_wikipedia_hantavirus():
    """Wikipedia must find Hantavirus info"""
    results = retriever.search_wikipedia_smart("Hantavirus")
    print(f"\nHantavirus results: {len(results)}")
    for r in results:
        print(f"  {r['title']}: {r['snippet'][:100]}")
    assert len(results) > 0

def test_wikipedia_summary_direct():
    """Direct Wikipedia summary fetch"""
    summary = retriever.get_wikipedia_summary("Nepal")
    print(f"\nNepal summary: {summary[:200]}")
    assert "Nepal" in summary
    assert len(summary) > 50

def test_retrieve_nepal_population():
    """Full evidence retrieval for Nepal population claim"""
    async def run():
        return await retriever.retrieve_evidence(
            "नेपालको जनसंख्या",
            "Nepal population statistics",
            "नेपालको जनसंख्या १० करोड छ"
        )
    evidence = asyncio.run(run())
    print(f"\nEvidence count: {len(evidence)}")
    for e in evidence:
        print(f"  [{e['language']}] {e['title'][:60]}")
        print(f"    {e['content'][:100]}")
    assert len(evidence) > 0

    # Check if any evidence mentions population
    all_content = " ".join([e["content"] for e in evidence])
    print(f"\nPopulation mentioned: {'population' in all_content.lower()}")

def test_retrieve_hantavirus():
    """Full evidence retrieval for Hantavirus claim"""
    async def run():
        return await retriever.retrieve_evidence(
            "Hantavirus",
            "Hantavirus deaths total statistics",
            "Hantavirus le 10000 maanchhe maarisakyo"
        )
    evidence = asyncio.run(run())
    print(f"\nHantavirus evidence: {len(evidence)}")
    for e in evidence:
        print(f"  [{e['language']}] {e['title'][:60]}")
    assert len(evidence) > 0
