import asyncio
from modules.input_processor import InputProcessor
from modules.web_retriever import WebRetriever

processor = InputProcessor()
retriever = WebRetriever()

def test_keyword_extraction():
    # Roman Nepali health claim
    result = processor.generate_search_queries(
        "Hantavirus le 10000 maanchhe maarisakyo",
        "ROMAN_NEPALI"
    )
    print(f"Query: {result}")
    # Should return something like "Hantavirus 10000"
    # NOT the full sentence
    assert "Hantavirus" in result["english_query"]

def test_keyword_extraction_nepali():
    result = processor.generate_search_queries(
        "नेपालको जनसंख्या १० करोड छ",
        "NEPALI"
    )
    print(f"Nepali query: {result}")
    assert len(result["nepali_query"]) < len("नेपालको जनसंख्या १० करोड छ")

def test_hantavirus_search():
    results = retriever.search_for_claim(
        "Hantavirus deaths statistics", "en"
    )
    print(f"\nHantavirus results: {len(results)}")
    for r in results:
        print(f"  {r['title'][:60]}")
    assert len(results) > 0

def test_retrieve_hantavirus():
    async def run():
        return await retriever.retrieve_evidence(
            "Hantavirus 10000",
            "Hantavirus deaths 10000 statistics",
            "Hantavirus le 10000 maanchhe maarisakyo"
        )
    evidence = asyncio.run(run())
    print(f"\nEvidence found: {len(evidence)}")
    for e in evidence:
        print(f"  [{e['language']}] {e['title'][:60]}")
    assert len(evidence) > 0
