import asyncio
import time
from modules.input_processor import InputProcessor
from modules.web_retriever import WebRetriever
from modules.bias_analyzer import BiasAnalyzer
from modules.source_scorer import SourceScorer
from modules.context_builder import ContextBuilder
from modules.rag_engine import RAGEngine
from modules.aggregator import Aggregator

input_processor = InputProcessor()
web_retriever = WebRetriever()
bias_analyzer = BiasAnalyzer()
source_scorer = SourceScorer()
context_builder = ContextBuilder()
rag_engine = RAGEngine()
aggregator = Aggregator()

async def run_pipeline(claim: str) -> dict:
    started = time.time()
    processed = input_processor.process(claim)
    evidence = await web_retriever.retrieve_evidence(
        processed.nepali_query,
        processed.english_query,
        processed.original_text
    )
    bias_result = bias_analyzer.analyze(claim, processed.detected_language)
    source_score = source_scorer.score_evidence_list(evidence)
    prompt = context_builder.build_prompt(
        claim, processed.detected_language,
        evidence, bias_result, source_score
    )
    rag_result = rag_engine.verify(prompt, processed.detected_language)
    final = aggregator.compute_final(
        rag_result, bias_result, source_score,
        processed.detected_language
    )
    processing_ms = int((time.time() - started) * 1000)
    return {**final, "detected_language": processed.detected_language,
            "processing_ms": processing_ms, "evidence_count": len(evidence)}

def print_result(claim: str, result: dict):
    print(f"\n{'='*60}")
    print(f"CLAIM    : {claim}")
    print(f"LANGUAGE : {result['detected_language']}")
    print(f"VERDICT  : {result['verdict']}")
    print(f"SCORE    : {result['final_score']}")
    print(f"CONFIDENCE: {result['confidence']}")
    print(f"REASONING: {result['reasoning'][:150]}")
    print(f"EVIDENCE : {result['evidence_count']} items")
    print(f"TIME     : {result['processing_ms']}ms")
    print(f"BREAKDOWN: {result['breakdown']}")

def test_english_true_claim():
    result = asyncio.run(run_pipeline(
        "The capital of Nepal is Kathmandu"
    ))
    print_result("The capital of Nepal is Kathmandu", result)
    assert "verdict" in result
    assert result["detected_language"] == "ENGLISH"

def test_english_false_claim():
    result = asyncio.run(run_pipeline(
        "Nepal has a population of 100 million people"
    ))
    print_result("Nepal has a population of 100 million people", result)
    assert "verdict" in result

def test_nepali_true_claim():
    result = asyncio.run(run_pipeline(
        "नेपालको राजधानी काठमाडौं हो"
    ))
    print_result("नेपालको राजधानी काठमाडौं हो", result)
    assert result["detected_language"] == "NEPALI"

def test_nepali_false_claim():
    result = asyncio.run(run_pipeline(
        "नेपालको जनसंख्या १० करोड छ"
    ))
    print_result("नेपालको जनसंख्या १० करोड छ", result)
    assert result["detected_language"] == "NEPALI"

def test_roman_nepali_claim():
    result = asyncio.run(run_pipeline(
        "Nepal ko rajdhani Kathmandu ho"
    ))
    print_result("Nepal ko rajdhani Kathmandu ho", result)
    assert result["detected_language"] == "ROMAN_NEPALI"

def test_mixed_claim():
    result = asyncio.run(run_pipeline(
        "Nepal को GDP growth rate 6% भन्दा बढी छ"
    ))
    print_result("Nepal को GDP growth rate 6% भन्दा बढी छ", result)
    assert result["detected_language"] == "MIXED"
