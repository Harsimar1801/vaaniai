from app.ai.provider import ProviderError
from app.search.provider import SearchQuery


async def retrieve(provider, tool, query, location, language):
    sources = []
    code = None
    if provider is None:
        code = "unavailable"
    else:
        try:
            sources = await provider.search(SearchQuery(query=query, location=location, limit=3 if tool == "unsupported_live" else 1))
        except ProviderError as error:
            code = error.code
    if sources and tool == "unsupported_live":
        first = sources[0]
        return f"According to {first.url.host}: {first.snippet[:320]}", sources, None
    if sources and len({(s.temperature_c, s.precipitation_mm) for s in sources}) > 1:
        code = "conflicting"
    lang = language.split("-")[0]
    if code or not sources:
        phrases = {
            "location_required": ("Confirm a map location or share approximate GPS in Location first.",
                                  "पहले अपना स्थान चुनें या GPS साझा करें।", "முதலில் இடத்தைத் தேர்ந்தெடுக்கவும் அல்லது GPS பகிரவும்."),
            "conflicting": ("The sources disagree. I can’t confirm a single value.",
                            "स्रोतों में अंतर है। एक मान की पुष्टि नहीं हो सकी।", "தரவுகள் முரண்படுகின்றன. ஒரு மதிப்பை உறுதிப்படுத்த முடியவில்லை."),
            "missing": ("I couldn’t verify that current information.", "इस समय इस जानकारी की पुष्टि नहीं हो सकी।",
                        "தற்போதைய தகவலை உறுதிப்படுத்த முடியவில்லை."),
        }
        phrase = phrases.get(code, phrases["missing"])
        return phrase[{"hi":1, "hinglish":1, "ta":2}.get(lang, 0)], sources, code or "empty"
    first = sources[0]
    temp, rain = first.temperature_c, first.precipitation_mm
    answer = f"Open-Meteo estimates {temp:g} degrees Celsius and {rain:g} millimetres of precipitation for the current interval."
    if lang in {"hi", "hinglish"}:
        answer = f"Open-Meteo के अनुसार अभी तापमान लगभग {temp:g} डिग्री सेल्सियस और इस अवधि में वर्षा {rain:g} मिलीमीटर है।"
    elif lang == "ta":
        answer = f"Open-Meteo கணிப்பின்படி இப்போது வெப்பநிலை {temp:g} டிகிரி செல்சியஸ். இந்த இடைவெளியில் மழையளவு {rain:g} மில்லிமீட்டர்."
    return answer, sources, None
