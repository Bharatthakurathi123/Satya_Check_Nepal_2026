from modules.input_processor import InputProcessor
processor = InputProcessor()

def test_nepali():
    result = processor.detect_language("नेपालको राजधानी काठमाडौं हो")
    assert result == "NEPALI", f"Got {result}"

def test_english():
    result = processor.detect_language("The capital of Nepal is Kathmandu")
    assert result == "ENGLISH", f"Got {result}"

def test_roman_nepali():
    result = processor.detect_language("Nepal ko rajdhani Kathmandu ho")
    assert result == "ROMAN_NEPALI", f"Got {result}"

def test_mixed():
    result = processor.detect_language("Nepal को GDP growth rate 6% भन्दा बढी छ")
    assert result == "MIXED", f"Got {result}"

def test_process_returns_all_fields():
    result = processor.process("The capital of Nepal is Kathmandu")
    assert result.detected_language == "ENGLISH"
    assert result.english_query != ""
    assert result.nepali_query != ""
    assert isinstance(result.entities, list)
