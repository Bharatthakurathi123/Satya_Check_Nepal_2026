import asyncio
import time

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from api.schemas import PhishingRequest, PhishingResponse, VerifyRequest, VerifyResponse
from api.sse import EventEmitter, sse_format
from models import User
from persistence import record_phishing, record_verification
from security import get_current_user_optional
from validation import sanitize_text, sanitize_url
from modules.input_processor import InputProcessor
from modules.web_retriever import WebRetriever
from modules.bias_analyzer import BiasAnalyzer
from modules.source_scorer import SourceScorer
from modules.context_builder import ContextBuilder
from modules.rag_engine import RAGEngine
from modules.aggregator import Aggregator
from modules.phishing_detector import get_phishing_detector


# Pipeline singletons — models load once per process.
input_processor = InputProcessor()
web_retriever = WebRetriever()
bias_analyzer = BiasAnalyzer()
source_scorer = SourceScorer()
context_builder = ContextBuilder()
rag_engine = RAGEngine()
aggregator = Aggregator()

router = APIRouter()


@router.get("/health")
def health():
    return {"status": "ok", "message": "SatyaScan is running"}


async def run_verify_pipeline(claim: str, emitter: EventEmitter | None = None) -> dict:
    started = time.time()
    loop = asyncio.get_running_loop()

    if emitter:
        emitter.emit_sync("stage_start", stage="language_detection")
    processed = input_processor.process(claim, emitter)

    if emitter:
        emitter.emit_sync("stage_start", stage="web_search")
    evidence = await web_retriever.retrieve_evidence(
        processed.nepali_query,
        processed.english_query,
        processed.original_text,
        emitter,
    )

    if emitter:
        emitter.emit_sync("stage_start", stage="bias_analysis")
    bias_result = bias_analyzer.analyze(
        claim,
        processed.detected_language,
        emitter,
    )
    bias_result.evidence_style_score, bias_result.evidence_flags = bias_analyzer.analyze_evidence(
        evidence,
        emitter,
    )

    if emitter:
        emitter.emit_sync("stage_start", stage="source_scoring")
    source_score = source_scorer.score_evidence_list(evidence, emitter)

    if emitter:
        emitter.emit_sync("stage_start", stage="prompt_building")
    prompt = context_builder.build_prompt(
        claim,
        processed.detected_language,
        evidence,
        bias_result,
        source_score,
        emitter,
    )

    if emitter:
        emitter.emit_sync("stage_start", stage="ai_verification")
    rag_result = await loop.run_in_executor(
        None, rag_engine.verify, prompt, processed.detected_language, emitter
    )

    if emitter:
        emitter.emit_sync("stage_start", stage="final_scoring")
    final = aggregator.compute_final(
        rag_result,
        bias_result,
        source_score,
        processed.detected_language,
        emitter,
    )

    processing_ms = int((time.time() - started) * 1000)

    return {
        "status": final["status"],
        "error_code": final["error_code"],
        "error_message": final["error_message"],
        "ai_available": final["ai_available"],
        "claim": claim,
        "detected_language": processed.detected_language,
        "verdict": final["verdict"],
        "final_score": final["final_score"],
        "confidence": final["confidence"],
        "reasoning": final["reasoning"],
        "citations": final["citations"],
        "recommendation": final["recommendation"],
        "breakdown": {
            **final["breakdown"],
            "bias_method": bias_result.method,
        },
        "evidence_used": [
            {
                "source": e["source"],
                "url": e["url"],
                "title": e["title"],
                "snippet": e["content"][:200],
                "language": e["language"],
            }
            for e in evidence
        ],
        "processing_ms": processing_ms,
    }


@router.post("/verify", response_model=VerifyResponse)
async def verify(request: VerifyRequest, current_user: User | None = Depends(get_current_user_optional)):
    claim = sanitize_text(request.claim)
    if len(claim) < 5 or len(claim) > 1000:
        raise HTTPException(status_code=400, detail="Claim must be 5-1000 characters.")

    result = await run_verify_pipeline(claim)
    result["id"] = record_verification(result, claim, current_user.id if current_user else None)
    return result


@router.post("/verify/stream")
async def verify_stream(request: VerifyRequest, current_user: User | None = Depends(get_current_user_optional)):
    claim = sanitize_text(request.claim)
    if len(claim) < 5 or len(claim) > 1000:
        raise HTTPException(status_code=400, detail="Claim must be 5-1000 characters.")

    user_id = current_user.id if current_user else None
    queue: asyncio.Queue = asyncio.Queue()
    emitter = EventEmitter(queue, asyncio.get_running_loop())

    async def runner():
        try:
            result = await run_verify_pipeline(claim, emitter)
            result["id"] = record_verification(result, claim, user_id)
            await emitter.emit("done", result=result)
        except Exception as exc:
            await emitter.emit("error", message=str(exc))
        finally:
            await queue.put(None)

    asyncio.create_task(runner())

    async def gen():
        while (item := await queue.get()) is not None:
            yield sse_format(item)

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


async def run_phishing_pipeline(url: str, emitter: EventEmitter | None = None) -> dict:
    started = time.time()
    loop = asyncio.get_running_loop()
    on_event = emitter.emit_threadsafe if emitter else None

    try:
        prediction = await loop.run_in_executor(
            None, get_phishing_detector().predict_url, url, on_event
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=503,
            detail='Phishing model artifacts are not available. Run training/scripts/train_phishing.py first.',
        ) from exc

    return {
        'status': 'ok',
        'error_code': None,
        'error_message': None,
        'url': url.strip(),
        'normalized_url': prediction.normalized_url,
        'domain': prediction.domain,
        'model_name': prediction.model_name,
        'model_label': prediction.model_label,
        'page_fetch_status': prediction.page_fetch_status,
        'verdict': prediction.verdict,
        'risk_score': prediction.risk_score,
        'confidence': prediction.confidence,
        'class_probabilities': prediction.class_probabilities,
        'signal_probability': prediction.signal_probability,
        'final_probability': prediction.final_probability,
        'reasoning': prediction.reasoning,
        'recommendation': prediction.recommendation,
        'signals': prediction.signals,
        'feature_values': prediction.feature_values,
        'fetch_metrics': prediction.fetch_metrics,
        'analysis': prediction.analysis,
        'breakdown': {
            'model_name': prediction.model_name,
            'feature_count': len(prediction.feature_values),
            'probability': prediction.probability,
            'signal_probability': prediction.signal_probability,
            'final_probability': prediction.final_probability,
        },
        'processing_ms': int((time.time() - started) * 1000),
    }


@router.post('/phishing-check', response_model=PhishingResponse)
async def phishing_check(request: PhishingRequest, current_user: User | None = Depends(get_current_user_optional)):
    url = sanitize_url(request.url)
    if len(url) < 4:
        raise HTTPException(status_code=400, detail="Please enter a valid URL.")
    result = await run_phishing_pipeline(url)
    result["id"] = record_phishing(result, url, current_user.id if current_user else None)
    return result


@router.post('/phishing-check/stream')
async def phishing_check_stream(request: PhishingRequest, current_user: User | None = Depends(get_current_user_optional)):
    url = sanitize_url(request.url)
    if len(url) < 4:
        raise HTTPException(status_code=400, detail="Please enter a valid URL.")
    user_id = current_user.id if current_user else None
    queue: asyncio.Queue = asyncio.Queue()
    emitter = EventEmitter(queue, asyncio.get_running_loop())

    async def runner():
        try:
            result = await run_phishing_pipeline(url, emitter)
            result["id"] = record_phishing(result, url, user_id)
            await emitter.emit("done", result=result)
        except HTTPException as exc:
            await emitter.emit("error", message=exc.detail)
        except Exception as exc:
            await emitter.emit("error", message=str(exc))
        finally:
            await queue.put(None)

    asyncio.create_task(runner())

    async def gen():
        while (item := await queue.get()) is not None:
            yield sse_format(item)

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
