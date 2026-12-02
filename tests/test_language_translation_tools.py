import pytest

from agri_assistant.language.understanding import QueryUnderstander, detect_language, is_dosage_question
from agri_assistant.tools.live import MockPriceTool, MockWeatherTool, RateLimiter, TTLCache
from agri_assistant.translation.glossary import Glossary
from agri_assistant.translation.translators import GlossaryTranslator, make_translator
from agri_assistant.types import Intent

G = Glossary.load()
U = QueryUnderstander(G)


@pytest.mark.parametrize("text,intent", [
    ("मेरे कपास की पत्तियां पीली पड़ रही हैं", Intent.CROP_ADVICE),
    ("माझ्या कापसाची पाने पिवळी पडत आहेत", Intent.CROP_ADVICE),
    ("Wheat price in Pune mandi today", Intent.MARKET_PRICE),
    ("गेहूं का भाव क्या है", Intent.MARKET_PRICE),
    ("आज पुण्यात पाऊस पडेल का", Intent.WEATHER),
    ("पीएम किसान योजना की पात्रता", Intent.SCHEME),
    ("कपास में गुलाबी सुंडी का इलाज", Intent.PEST_DISEASE),
    ("Who won the cricket match?", Intent.OTHER),
])
def test_intent(text, intent):
    assert U.understand(text).intent == intent


def test_entities_and_state_inference_code_mixed():
    u = U.understand("Pune mandi में wheat का भाव")
    assert u.entities["crop"] == "wheat" and u.entities["mandi"] == "Pune" and u.entities["state"] == "Maharashtra"


def test_marathi_inflection_resolves_crop():
    assert U.understand("माझ्या कापसाची पाने").entities["crop"] == "cotton"


def test_language_detection():
    assert detect_language("my cotton is yellow") == "en"
    assert detect_language("माझ्या कापसाची पाने पिवळी पडत आहेत") == "mr"
    assert detect_language("मेरे कपास की पत्तियां पीली हैं") == "hi"


def test_dosage_detection():
    assert is_dosage_question("कपास में कीटनाशक कितना डालें")
    assert is_dosage_question("how much pesticide per acre")
    assert not is_dosage_question("wheat price today")


def test_glossary_protects_terms_through_mt():
    class Mangler:  # a bad MT that destroys any word it sees
        name = "mangler"

        def translate(self, text, src, tgt):
            return text.replace("is", "XX")

    t = GlossaryTranslator(Mangler(), G)
    assert "कापूस" in t.translate("cotton is good", "en", "mr")


def test_mock_translator_phrasebook():
    t = make_translator("mock", G)
    assert t.translate("My cotton leaves are turning yellow.", "en", "hi").startswith("मेरे कपास")
    assert t.translate("anything", "en", "en") == "anything"


def test_mock_tools_flagged_and_dated():
    p = MockPriceTool().get_price("Wheat", "Pune", None)
    assert p and p.is_mock and p.data_as_of and p.data["modal"]
    assert MockPriceTool().get_price("Wheat", "Atlantis", None) is None
    w = MockWeatherTool().get_weather("Pune")
    assert w and w.is_mock


def test_cache_ttl_and_rate_limit():
    now = [0.0]
    c = TTLCache(10, clock=lambda: now[0])
    c.set("k", 1)
    assert c.get("k") == 1
    now[0] = 11
    assert c.get("k") is None
    rl = RateLimiter(2, 60, clock=lambda: now[0])
    assert rl.allow() and rl.allow() and not rl.allow()
    now[0] += 61
    assert rl.allow()


def test_latin_glossary_terms_need_word_boundaries():
    # regression: 'rice' used to match inside 'price' and turn "What is the price?" into a rice question
    assert "crop" not in U.understand("What is the price?").entities
    assert U.understand("rice price in Pune").entities["crop"] == "rice"


def test_grounding_score_flags_ungrounded_claims():
    from agri_assistant.gate.confidence import grounding_score
    from agri_assistant.types import Chunk, Evidence

    ev = [Evidence(Chunk("1", "Check the field for standing water.", {}), 1.0, 1.0)]
    assert grounding_score("Check the field for standing water.", ev) == 1.0
    assert grounding_score("Spray 50 ml of chlorpyrifos per litre every day.", ev) == 0.0
