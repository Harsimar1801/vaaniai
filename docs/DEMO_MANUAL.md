# Prototype rehearsal on Windows

## Phase 13C

Use the [updated operator checklist](PHASE_13C.md) for the installed Cloudflare executable, both handset types, search and memory tests, and the optional controlled second leg.

Run PowerShell 7 from C:\Projects\vaaniai. Stop at each failed gate. [Environment settings and costs](DEMO_ENV.md).

| Step | Action and credentials | Expected outcome and troubleshooting |
|---|---|---|
| 1 | Run docker compose up -d --build --wait. No key. | Four healthy services in docker compose ps. Start Docker Desktop if the engine is unavailable. |
| 2 | Open http://localhost:8000/health and http://localhost:3000/api/v1/status. | ok and connected stores. Inspect docker compose logs --tail 20 backend on failure. |
| 3 | On the home page choose Check provider readiness. | Store checks run now; configured means settings present. Missing browser voices may require installing a device language voice. |
| 4 | In PowerShell set $env:TELEPHONY_PROVIDER='exotel', $env:EXOTEL_MODE='diagnostic' and generate a secret with the block below. Start the phone profile and run the simulator. | Expect generated PCM samples. On rejection, verify secret, profile, mode and listener port. No external key. |
| 5 | Start the tunnel below and use its printed hostname. | Use the simulator with the hostname as its final argument to check public WSS. If it fails, check tunnel process and updated hostname. |
| 6 | Configure a **Voicebot** applet with the WSS URL below, recording off, Hangup on both exits. Assign to the trial number. | Requires Exotel operator access. Stop if entitlement or a purchase is requested. |
| 7 | A consenting tester dials the trial number and enters its PIN if asked. | Caller hears the AI test greeting. Check Exotel's exact error, balance and docker compose logs telephone before any retry. |
| 8 | After step 7 for telephone AI, put a free-project GROQ_API_KEY in the ignored .env, set $env:EXOTEL_MODE='ai', run docker compose --profile telephone up -d --force-recreate backend telephone. Website-only testing can proceed independently. | Readiness shows configured. Authentication/model failures need project settings checked. |
| 9 | Open Text chat. Ask “Explain an eclipse in one sentence.” | Streamed reply. A missing or invalid key produces a configuration/provider error. |
| 10 | Open Start a Call on localhost and allow the microphone. Speak and pause. | Captions and reply audio for an installed matching voice. Check input device and language selector if silent. |
| 11 | Call again in AI mode and ask the same question. | Hear the response through the handset. Check Groq quota and the telephone logs if the caller hears a retry prompt. |
| 12 | Ask “Can you explain your last answer more simply?” within the same call. | Related reply; ending and restarting creates a fresh session. |
| 13 | Speak English, then say “switch to Hindi” and ask a Hindi question. | Listen for pronunciation, pace and response language. Record actual results. Try captions on the website if voice is missing. |
| 14 | In Text chat choose Dictate with Wispr Flow, use a signed-in host Flow shortcut, dictate a place, correct it and Send. | Draft appears before submission. Check focus, Flow microphone permission and language if it does not. Host dictation entitlement is separate from Groq. |
| 15 | For eligible noncommercial use set OPEN_METEO_ENABLED=true, recreate backend and telephone and confirm a location. Ask for current temperature. | Sourced model estimate or explicit unavailable message. Check weather setting and confirmed coordinates. |
| 16 | Ask for Nothing Phone 2a repair near Kelambakkam within ₹5,000. For named places configure NOMINATIM_URL and OSM_USER_AGENT. Browser GPS is an alternative. | Confirm place and review source, timestamp and unknown prices. A missing geocoder or busy Overpass can prevent results. |
| 17 | Say “Actually, Velachery, and my budget is ₹3,000.” Confirm the revised place. | Device and service stay in context. Check updated results or provider limitation; repeat place if ambiguous. |
| 18 | End chat or hang up. Check session-ended event and trial balance, then start a fresh session. Stop tunnel with Ctrl+C and run docker compose stop telephone. | Previous turns and results are absent. Abandoned sessions expire by TTL. Verify the carrier leg actually ended. |

~~~powershell
$env:TELEPHONY_PROVIDER='exotel'
$env:EXOTEL_MODE='diagnostic'
$env:EXOTEL_WS_SECRET=[Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
docker compose --profile telephone up -d --build --wait
Get-Content -Raw scripts/simulate-exotel.py | docker compose exec -T telephone python -
~~~

In a second terminal:

~~~powershell
winget install --id Cloudflare.cloudflared --exact
cloudflared tunnel --url http://127.0.0.1:8013
~~~

Use **wss://vaani:<EXOTEL_WS_SECRET>@<generated-hostname>/ws/telephony/exotel?sample-rate=16000**. The [Exotel guide](EXOTEL_LIVE_TEST.md) includes clipboard commands and the public simulator check.

## Three-minute demo

- **0:00–0:25** Introduce Vaani for a caller using an ordinary Indian phone. The backend needs internet; the caller needs cellular service.
- **0:25–1:05** After handset verification, dial, enter the PIN privately and let the audience hear a reply. Switch to Hindi and follow up. If streaming is blocked, state the blocker, show the labeled diagnostic result and demonstrate browser voice instead.
- **1:05–2:00** Run the two-location repair example from steps 16–17. Show sourced results or the actual unavailable message. Mention any unverified price.
- **2:00–2:40** Show actual Wispr host dictation, review a place name and send. Demonstrate keyboard controls and captions. Start a fresh subject when opening a new chat.
- **2:40–3:00** End the session. Show provider readiness and summarize which live routes worked during rehearsal.

## Security and judging limits

.env is ignored, and .env.example is allowed. This workspace lacks Git metadata, so commit history cannot be verified. A source scan found a synthetic telephone fixture. Keep the local .env and applet URL private. The telephony listener exposes one authenticated WebSocket. Databases have no published ports. Audio stays in transient buffers and transcripts in expiring nonpersistent Redis. Duration and concurrency limits apply. Verify Exotel recording in the account before dialing.

Wispr's official developer offering describes dictation into websites. Pro raw-audio API access remains unverified. The public Scaler schedule lists Round 2 submission on 29 November and shortlisting on 2 December. Verify your team’s dashboard and the round-specific instructions for your demonstration. Scaler describes building by voice and separate submission requirements. Product input compatibility alone cannot establish event compliance. [Flow for developers](https://wisprflow.ai/developers) · [Scaler event](https://hackos.scaler.com/wispr/).

## Voice choices

The browser prefers a matching Indian locale among installed local voices. Telephone eSpeak NG is a free CPU baseline. Piper requires per-language model and licence checks. Optional Azure neural synthesis uses an operator-provisioned F0 Speech resource for Indian English, Hindi and Tamil, with Hindi for Hinglish. Only AI mode sends reply text to Azure. Local eSpeak handles missing credentials and network failures. Actual intelligibility, latency and SKU/quota need operator verification. [Piper](https://github.com/OHF-Voice/piper1-gpl) · [Azure REST API](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/rest-text-to-speech) · [Speech pricing](https://azure.microsoft.com/en-us/pricing/details/cognitive-services/speech-services/).
