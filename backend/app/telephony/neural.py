"""Optional Azure Speech synthesis for operator-provisioned free-tier resources."""
import re
from xml.sax.saxutils import escape

import httpx

from app.core.logging import logger
from app.telephony.media import synthesize

VOICES = {"en-IN":"en-IN-NeerjaNeural","hi-IN":"hi-IN-SwaraNeural","ta-IN":"ta-IN-PallaviNeural"}


def telephone_voice(settings):
    async def speak(text, language, rate):
        region = settings.azure_speech_region
        key = settings.azure_speech_key.get_secret_value()
        if key and re.fullmatch("[a-z0-9]+", region):
            locale = "hi-IN" if language=="hinglish" else language
            voice = VOICES.get(locale, VOICES["en-IN"])
            ssml = f'<speak xmlns="http://www.w3.org/2001/10/synthesis" version="1.0" xml:lang="{voice[:5]}"><voice name="{voice}">{escape(text[:900])}</voice></speak>'
            try:
                async with httpx.AsyncClient(timeout=4) as client:
                    response = await client.post(f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1",
                        headers={"Ocp-Apim-Subscription-Key":key,"Content-Type":"application/ssml+xml",
                                 "X-Microsoft-OutputFormat":f"raw-{rate//1000}khz-16bit-mono-pcm","User-Agent":"Vaani"},
                        content=ssml.encode())
                    response.raise_for_status()
                    if response.content and len(response.content)%2==0:
                        logger.info("telephone_synthesis provider=azure locale=%s",locale)
                        return response.content
            except httpx.HTTPError:
                logger.warning("telephone_neural_tts_unavailable")
        logger.info("telephone_synthesis provider=espeak")
        return await synthesize(text,language,rate)
    return speak
