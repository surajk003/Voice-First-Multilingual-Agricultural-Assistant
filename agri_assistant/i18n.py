"""Static, human-written message templates in Hindi / Marathi / English.

Fixed safety-critical wording (refusals, safety notes, consent) is NOT machine translated.
Have native speakers review before any pilot.
"""
from __future__ import annotations

KCC = "1800-180-1551"

MESSAGES: dict[str, dict[str, str]] = {
    "refuse": {
        "en": f"I am not sure about this, so I will not guess. Please call the Kisan Call Centre on {KCC} or contact your local KVK.",
        "hi": f"मुझे इसका पक्का जवाब नहीं पता, इसलिए मैं अंदाज़ा नहीं लगाऊंगा। कृपया किसान कॉल सेंटर {KCC} पर फोन करें या अपने नज़दीकी केवीके से संपर्क करें।",
        "mr": f"मला याचे नक्की उत्तर माहीत नाही, म्हणून मी अंदाज करणार नाही. कृपया किसान कॉल सेंटर {KCC} वर फोन करा किंवा जवळच्या केव्हीकेशी संपर्क साधा.",
    },
    "out_of_scope": {
        "en": f"I can only help with farming questions on crops, pests, schemes, market prices and weather. For other help call {KCC}.",
        "hi": f"मैं सिर्फ खेती के सवालों में मदद कर सकता हूं: फसल, कीट, योजनाएं, मंडी भाव और मौसम। अन्य मदद के लिए {KCC} पर फोन करें।",
        "mr": f"मी फक्त शेतीविषयक प्रश्नांत मदत करू शकतो: पीक, कीड, योजना, बाजारभाव आणि हवामान. इतर मदतीसाठी {KCC} वर फोन करा.",
    },
    "ask_repeat": {
        "en": "I could not hear that clearly. Please send your question again, slowly, in a quiet place.",
        "hi": "मैं ठीक से सुन नहीं पाया। कृपया शांत जगह से अपना सवाल धीरे-धीरे दोबारा भेजें।",
        "mr": "मला नीट ऐकू आले नाही. कृपया शांत जागेतून तुमचा प्रश्न हळू हळू पुन्हा पाठवा.",
    },
    "need_location": {
        "en": "Which state or district is your farm in? Please tell me, so I can give the right advice.",
        "hi": "आपका खेत किस राज्य या जिले में है? कृपया बताएं, ताकि मैं सही सलाह दे सकूं।",
        "mr": "तुमचे शेत कोणत्या राज्यात किंवा जिल्ह्यात आहे? कृपया सांगा, म्हणजे मी योग्य सल्ला देऊ शकेन.",
    },
    "need_commodity": {
        "en": "Which crop price do you want? Please tell me the crop and the market.",
        "hi": "आप किस फसल का भाव जानना चाहते हैं? कृपया फसल और मंडी का नाम बताएं।",
        "mr": "तुम्हाला कोणत्या पिकाचा भाव हवा आहे? कृपया पीक आणि बाजाराचे नाव सांगा.",
    },
    "safety_note": {
        "en": "Safety note: this is information only. Read the pesticide label, wear protective gear, and confirm with your local KVK or agriculture officer before spraying.",
        "hi": "सुरक्षा सूचना: यह सिर्फ जानकारी है। छिड़काव से पहले दवा का लेबल पढ़ें, सुरक्षा कपड़े पहनें और अपने केवीके या कृषि अधिकारी से पुष्टि करें।",
        "mr": "सुरक्षा सूचना: ही फक्त माहिती आहे. फवारणीपूर्वी औषधाचे लेबल वाचा, संरक्षक कपडे घाला आणि केव्हीके किंवा कृषी अधिकाऱ्याकडून खात्री करा.",
    },
    "source": {"en": "Source: {s}.", "hi": "स्रोत: {s}।", "mr": "स्रोत: {s}."},
    "consent": {
        "en": "Namaste. I give general farming information only, not a substitute for an expert. Your voice message is used only to answer you and is deleted after {h} hours. Reply YES to continue.",
        "hi": "नमस्ते। मैं सिर्फ सामान्य खेती की जानकारी देता हूं, यह विशेषज्ञ की सलाह का विकल्प नहीं है। आपका वॉइस संदेश सिर्फ जवाब देने के लिए इस्तेमाल होगा और {h} घंटे बाद मिटा दिया जाएगा। जारी रखने के लिए हां लिखें।",
        "mr": "नमस्कार. मी फक्त सामान्य शेतीविषयक माहिती देतो, ती तज्ज्ञांच्या सल्ल्याला पर्याय नाही. तुमचा आवाज संदेश फक्त उत्तर देण्यासाठी वापरला जाईल आणि {h} तासांनंतर काढून टाकला जाईल. पुढे जाण्यासाठी होय लिहा.",
    },
    "consent_yes": {"en": "YES", "hi": "हां", "mr": "होय"},
    "price": {
        "en": "{commodity} at {market}: modal price Rs {modal} per quintal, minimum Rs {min}, maximum Rs {max}. Data as of {date}. Source: {src}.",
        "hi": "{commodity}, {market} मंडी: औसत भाव {modal} रुपये प्रति क्विंटल, न्यूनतम {min}, अधिकतम {max}। डेटा {date} तक का। स्रोत: {src}।",
        "mr": "{commodity}, {market} बाजार: सरासरी भाव {modal} रुपये प्रति क्विंटल, किमान {min}, कमाल {max}. डेटा {date} पर्यंतचा. स्रोत: {src}.",
    },
    "weather": {
        "en": "Weather for {loc}: high {tmax} degrees, low {tmin} degrees, rain {rain} mm. Data as of {date}. Source: {src}.",
        "hi": "{loc} का मौसम: अधिकतम {tmax} डिग्री, न्यूनतम {tmin} डिग्री, बारिश {rain} मिमी। डेटा {date} तक का। स्रोत: {src}।",
        "mr": "{loc} चे हवामान: कमाल {tmax} अंश, किमान {tmin} अंश, पाऊस {rain} मिमी. डेटा {date} पर्यंतचा. स्रोत: {src}.",
    },
    "mock_data": {
        "en": "This is demo data, not real.",
        "hi": "यह डेमो डेटा है, असली नहीं।",
        "mr": "हा डेमो डेटा आहे, खरा नाही.",
    },
    "consent_ok": {
        "en": "Thank you. Now send your farming question as a voice note or text.",
        "hi": "धन्यवाद। अब अपना खेती का सवाल वॉइस नोट या टेक्स्ट में भेजें।",
        "mr": "धन्यवाद. आता तुमचा शेतीचा प्रश्न व्हॉइस नोट किंवा मजकुरात पाठवा.",
    },
    "consent_declined": {
        "en": "Okay. I will not process your messages. Send YES any time to start.",
        "hi": "ठीक है। मैं आपके संदेश प्रोसेस नहीं करूंगा। शुरू करने के लिए कभी भी हां लिखें।",
        "mr": "ठीक आहे. मी तुमचे संदेश प्रक्रिया करणार नाही. सुरू करण्यासाठी केव्हाही होय लिहा.",
    },
}


def msg(key: str, lang: str, **kw: object) -> str:
    table = MESSAGES[key]
    text = table.get(lang) or table["en"]
    return text.format(**kw) if kw else text


def is_consent_yes(text: str) -> bool:
    t = text.strip().lower().rstrip(".!। ")
    return t in {"yes", "y", "ok", "okay", "हां", "हाँ", "हा", "होय", "हो", "ji", "जी"}
