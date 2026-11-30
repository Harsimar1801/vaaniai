"""Localised speech for work that the telephone listener is actually performing."""
import re

PROGRESS_OPERATIONS = {"business_search", "geocoding", "live_search", "verification", "retry_source"}
_MESSAGES = {
    "business_search": ("One second, I’ll check nearby options.", "एक सेकंड, मैं आपके आस-पास के विकल्प देख रही हूँ।", "அருகிலுள்ள இடங்களைத் தேடுகிறேன்."),
    "geocoding": ("Let me check that location.", "मैं आपकी लोकेशन देख रही हूँ।", "உங்கள் இடத்தைத் தேடுகிறேன்."),
    "live_search": ("Let me look that up for you.", "मैं यह जानकारी ढूँढ रही हूँ।", "அந்தத் தகவலைத் தேடுகிறேன்."),
    "verification": ("I’m checking the information for accuracy.", "मैं जानकारी की पुष्टि कर रही हूँ।", "தகவலைச் சரிபார்க்கிறேன்."),
    "retry_source": ("I’m having trouble with that source. I’ll try another.", "इस स्रोत से जानकारी नहीं मिली। दूसरा स्रोत देख रही हूँ।", "இந்தத் தகவல் கிடைக்கவில்லை. வேறு ஆதாரத்தைப் பார்க்கிறேன்."),
    "delayed": ("I’m still checking. This is taking a little longer.", "थोड़ा और समय लग रहा है। मैं अभी जाँच रही हूँ।", "இன்னும் தேடுகிறேன். சிறிது நேரம் ஆகிறது."),
    "understanding": ("One moment while I work through your question.", "एक पल दीजिए, मैं आपका सवाल समझ रही हूँ।", "ஒரு கணம், உங்கள் கேள்வியைப் புரிந்துகொள்கிறேன்."),
    "transfer": ("Please hold while I connect you.", "कृपया लाइन पर रहें, मैं कनेक्ट कर रही हूँ।", "இணைக்கும் வரை காத்திருக்கவும்."),
    "thanks": ("You’re welcome.", "आपका स्वागत है।", "மகிழ்ச்சி."),
    "repeat": ("Could you repeat your question?", "कृपया अपना सवाल फिर कहें।", "உங்கள் கேள்வியை மீண்டும் சொல்ல முடியுமா?"),
}


def progress_text(operation, language):
    return _MESSAGES[operation][{"hi-IN": 1, "hinglish": 1, "ta-IN": 2}.get(language, 0)]


def gratitude(text):
    phrase = text.casefold().strip(" .!,?।")
    return bool(re.fullmatch(r"(?:thank you|thanks)(?: (?:very much|so much|a lot))?|धन्यवाद|शुक्रिया|shukriya|நன்றி", phrase))


def generic_closing(text):
    phrase = text.casefold().replace("’", "'").strip(" .!,?।")
    return bool(re.fullmatch(r"(?:you're welcome|you are welcome|any (?:other|more) questions|आपका स्वागत है|और कोई सवाल)(?:[.!?।, ]+(?:any (?:other|more) questions|और कोई सवाल))?", phrase))
