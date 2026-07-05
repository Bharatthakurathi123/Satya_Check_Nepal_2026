import google.generativeai as genai
import json
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import GEMINI_API_KEY

genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel("gemini-1.5-flash")

def test_gemini_basic():
    """Test if Gemini responds at all"""
    response = model.generate_content("Say hello in one word")
    print(f"Basic response: {response.text}")
    assert response.text

def test_gemini_json():
    """Test if Gemini can return JSON"""
    prompt = '''
    Respond with ONLY this JSON, no other text:
    {"verdict": "VERIFIED", "confidence": 0.95, 
     "reasoning": "test", "citations": [], 
     "recommendation": "ok"}
    '''
    response = model.generate_content(prompt)
    print(f"JSON response: {repr(response.text)}")
    cleaned = response.text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("```")[1]
        if cleaned.startswith("json"):
            cleaned = cleaned[4:]
    cleaned = cleaned.strip()
    result = json.loads(cleaned)
    print(f"Parsed: {result}")
    assert result["verdict"] == "VERIFIED"

def test_gemini_with_evidence():
    """Test Gemini with actual evidence like our system sends"""
    prompt = '''
You are a fact-checking assistant.

CLAIM: Lord Buddha was born in Nepal

EVIDENCE:
[1] Title: Buddha was born in Nepal, stresses India
URL: https://ummid.com/news/2013/September/15.09.2013/india-on-buddha-birth-place.html
Content: Kathmandu: The Indian embassy in Kathmandu has made it clear that Buddha was born in Nepal, not India.

[2] Title: Lumbini- Where was Buddha Born
URL: https://www.nepalhikingteam.com/lumbini-birthplace-lord-buddha  
Content: Lumbini is Lord Buddha birthplace in Nepal Rupandehi District. Buddha was born in Nepal.

[3] Title: New Currency Features Birthplace of Lord Buddha
URL: https://www.nepal.com/blog/new-currency-features-birthplace-of-lord-buddha/
Content: Lumbini in Nepal has long been valued as the birthplace of Lord Buddha.

Based on this evidence, respond with ONLY valid JSON:
{
  "verdict": "VERIFIED or FALSE or UNCERTAIN",
  "confidence": 0.0,
  "reasoning": "your reasoning here citing sources",
  "citations": ["url1"],
  "recommendation": "one sentence"
}
'''
    response = model.generate_content(
        prompt,
        generation_config={
            "temperature": 0.1,
            "max_output_tokens": 1000
        }
    )
    print(f"\nRaw response:\n{response.text}")

    text = response.text.strip()
    start = text.find("{")
    end = text.rfind("}") + 1
    if start != -1 and end > start:
        text = text[start:end]

    result = json.loads(text)
    print(f"\nParsed result: {result}")
    assert result["confidence"] > 0.0, \
        f"Confidence should be > 0, got {result['confidence']}"
    assert result["verdict"] == "VERIFIED"
