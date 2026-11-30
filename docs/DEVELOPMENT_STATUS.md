# Development status

## 30 November 2026 · Telephone conversation and progress feedback

The 18:55–18:57 IST listener trace showed completed recognition and generation, a generation cancelled by a new speech onset, and a 1008 close in sequence validation. The old rejection combined stream mismatch with a stale sequence, so the specific wire defect and the caller’s words cannot be reconstructed. A public synthetic telephone call separately reproduced a place reply being classified as unclear or a topic change. A controlled Groq Whisper probe of “Katpadi, Vellore” returned “Cut Paddy, Well Lord.” The India-wide GeoNames index now tests a short locality/district pair before allowing that fallback. Lookup and spoken confirmation remain mandatory.

Changes cover telephone scheduling and PCM continuation (telephony/exotel.py), localized progress and stand-alone gratitude (telephony/progress.py), provider-bound stages (search/discovery.py and search/tavily.py), geographic matching (location/geocoding.py), structured routing, chat and browser voice events (ai/groq.py, conversation/context.py, schemas/chat.py, api/chat.py and api/voice.py). The live frontend handles progress in audio/voice.ts, services/chat.ts, store/call.ts, LiveCall.tsx and LiveLocation.tsx. The synthetic conversation script and backend regressions cover stage timing, interrupted recognition, provider failure, result detail and cleanup.

Verified with Compose image builds, the Compose backend-test pytest suite (144 passed, two opt-in skips), frontend Vitest (14 passed), and desktop/mobile Playwright against the deployment (28 passed). One earlier browser run began during website recreation and encountered a connection refusal. scripts/smoke-test.ps1 passed. All eleven checked runtime source/index hashes matched. The listener was recreated after checking for established connections, using scripts/start-telephone.ps1 -Recreate. The existing Exotel route and tunnel stayed in service. Forwarding remained disabled.

On the deployed public WebSocket, the English synthetic caller requested hospitals, named Katpadi and Vellore, confirmed, received map results, asked about distance and then received an unrelated factual answer. Relative to confirmation, the first progress media frame left the listener at 1.67 seconds and the reminder at 7.59 seconds. The primary provider timed out at 10.63 seconds and fallback supplied results. These are listener-side timings from one run. Additional public audio checks during recovery exercised genuine gratitude followed by a question, greeting interruption, language switching, an unclear location and replacing a search in progress. A deployed geocoder probe matched six variant inputs for Katpadi, Vellore, Velachery, Chennai, Kelambakkam and Bhubaneswar. Synthetic calls use real providers and do not establish handset audibility or accent coverage.

The final deployed change-of-location scenario passed on the existing public WebSocket. The synthetic caller heard search progress, interrupted with a different locality, heard a new confirmation, and received hospital results after confirming. The deployed Hindi/Hinglish scenario also passed all four spoken-response checks. Physical handset acceptance remains open.

## 30 November 2026 · Telephone location clarification

In the 18:12 IST handset call, Vaani asked for a location after the hospital request. Whisper completed several utterances, one was cancelled by new speech, and one general routing attempt failed. No turn in that call reached geocoding. The audio and transcripts were ephemeral, so the original pronunciation and transcription could not be compared.

The telephone listener now keeps the hospital or business intent while independently extracting the caller's location-only reply. Whisper receives a hint during place clarification. The configured India-scoped Nominatim lookup compares returned candidate names and supplied qualifiers before offering a spoken confirmation. The GeoNames spelling index has 40,394 entries across 36 states and territories. It proposes alternates for phonetic spellings and split Hindi transcripts such as “वेला छेरी, चेन्नई के पास”, with no city-specific rules. An unresolved lookup asks for only the locality, landmark, district or PIN. An interrupted lookup cannot publish its candidate. [Operator details and data provenance](EXOTEL_INTEGRATION.md)

Backend and telephone images built successfully. The listener was recreated with no active call, deployed hashes matched and its environment matched the prior container. Backend pytest passed 136 tests with two opt-in skips. Frontend Vitest passed all 14. Playwright passed 27 of 28 on the first run, with the desktop voice case timing out during browser teardown. All four desktop and mobile voice cases passed in the isolated rerun. Frontend, backend and data-store smoke checks also passed.

The previous background call passed all three English responses. This run also passed the public WebSocket English hospital and greeting-interruption scenarios. The final build's Hindi/Hinglish hospital scenario passed all four spoken-response checks using live Groq Whisper, Groq extraction, Nominatim and Azure. The caller supplied the location in a separate turn, approved one of two mapped candidates, and heard hospital results despite an Overpass timeout. A provider-backed place probe on the final deployed build matched variants of Katpadi, Vellore, Velachery, Chennai, Kelambakkam, Kolkata, Bhubaneswar and Pune. An earlier run had a transient timeout in the separate Groq audio verifier. Automated tests cover failed lookup intent retention, PIN parsing and cancellation of obsolete lookups. A real handset check remains pending.

## 30 November 2026 · Cellular recovery and acceptance

The 17:52:42 IST carrier session authenticated in AI mode at 16 kHz. The listener decoded a 640-byte first packet and measured 5,760 bytes over 180 ms. Greeting synthesis took 3,436 ms and the carrier acknowledged its playback mark. No VAD onset, completed segment or Whisper operation followed. At 17:53:17 the listener ended the session at 35.4 seconds with caller_idle, TimeoutError and requested close 1008. Historical telemetry cannot distinguish quiet speech, silence, or loss of later inbound media. The current Quick Tunnel passed authenticated public WSS checks. A different, older tunnel process on this machine reports a dead hostname.

The previous fixed RMS gate missed low-level voice-band audio. The detector now measures a quiet noise floor, retains the 20 ms framing and pre-roll, and compares incoming frames to a bounded outbound reference during playback. Five-second aggregate diagnostics distinguish absent packets, silence, subthreshold energy, correlated echo, keypad mode and rejected unsequenced media. The carrier-specific decoder, authentication, absolute duration and forwarding restrictions are preserved. Event and byte token buckets tolerate three seconds of buffered normal traffic while bounding sustained load. Search latency acknowledgements, active-turn idle handling and a throttling prompt prevent several silent failure paths.

Hindi and Tamil literals in the deployed listener had been corrupted by a text-encoding conversion. Restored from an intact local backup, now excluded from Git and image builds. A controlled test also reproduced Whisper transcribing Velachery in Chennai as “Velacheri in Chinnai”. Spoken lookup normalizes these variants and still requires confirmation of a real map candidate.

The current operator .env persists AI mode, Exotel, the rotated WSS credential, Groq, Azure and search settings. Azure's alias resolves to azure-f0. The listener starts with a configuration error if required AI credentials are missing. The new Windows launcher discards inherited Compose overrides for its invocation. A rebuild and forced recreation from a fresh PowerShell process deliberately inheriting diagnostic mode still started AI mode. The effective environment matched the file-only Compose configuration. Exotel REST keys, region and number remain operator-side. The profile key was absent in the live container, local environment and recoverable project config history. The operator approved a new key after verification that PostgreSQL held zero phone-linked profiles. The private .env now holds it. In an isolated copy of the Compose project a PIN-authenticated, explicitly consented locality survived a full down/up including PostgreSQL and the listener.

The final backend suite passed 125 tests with two opt-in skips, including the added spoken-locality regression. Vitest passed 14 tests and desktop/mobile Playwright passed 28. The website smoke script passed direct and proxied connectivity checks. Live Nominatim returned two locality candidates, Tavily returned two sources and Open-Meteo returned one weather result. Overpass failed; the configured fallback returned five attributed hospital records.

Three consecutive authenticated synthetic calls on the operator's existing public WebSocket passed seven response checks by transcribing the returned audio. They exercised irregular frames, silence, interruption during greeting, two English questions including quiet narrow-band speech, Hindi selection, a Hinglish hospital question, switching back to English, spoken locality confirmation and hospital results. Azure success was logged explicitly. Slow search, timeout followed by another successful turn, excessive traffic, invalid authentication, cleanup and cross-caller privacy were exercised in automated tests. No real PSTN calls were initiated by automation. Post-fix handset acceptance is pending.

## 30 November 2026 · Telephone Hindi and nearby hospitals

The website and telephone listener use the same structured classifier and business discovery code. The category schema and Overpass query table previously omitted hospitals. A live Hindi classification also returned the hospital category with no retrieval action. The shared router now performs discovery for that combination on new tasks. The caller can provide a city, locality or landmark and confirm the mapped place for the call. An unlocked consented profile can supply a locality after the caller approves it. Explicit medical emergency requests receive immediate India 112 guidance.

Nominatim returned two Velachery locality candidates. The configured Overpass endpoint failed during the live probe. A bounded Nominatim hospital lookup with map attribution and an in-radius check allowed discovery to return five records for the confirmed test locality. A separate Tavily query returned two web sources. Actual results and provider availability vary.

The carrier's 16 kHz start descriptor advertised 128 kbps, while 5,760 decoded bytes across 180 ms measured 256 kbps, consistent with 16 kHz mono PCM16. Telephone recognition previously requested automatic language detection even after an explicit Hindi choice. Hindi now supplies Whisper's language hint, while Hinglish keeps multilingual recognition. Hindi and Hinglish allow an 800 ms end-of-utterance pause. In one real call a turn-limit rejection closed the socket after five completed transcriptions. Excess turns are now discarded within the existing quota. The logs do not establish whether noise, echo or deliberate interruptions triggered those turns.

Targeted Compose pytest run against `test_business.py`, `test_location.py`, `test_voice.py`, `test_neural.py` and `test_exotel.py` passed 56 tests. To check handset quality, ask “मेरे पास अस्पताल कहाँ है?”, supply a locality, confirm the mapped place, then switch to English and ask for another option. Verify the response language and that the confirmed locality remains in use. The handset check is pending.

After deployment, two Azure-generated hospital questions (Hindi and Hindi mixed with English loanwords) went through base64 decoding in 640-byte packets, telephone segmentation, live Groq Whisper and the shared classifier. Each produced one segment, an exact transcription and the hospital category. Both deployed discovery modules and the listener matched workspace source hashes. All five Compose services were healthy and the existing tunnel reported one active connection.

## Phase 14 · AI media lifecycle investigation

The 14:20:30 IST cellular session authenticated, accepted the 16 kHz carrier descriptor, created its Redis session, then cleaned up 109 ms later and requested close 1008. The active-call handler logged ValueError before the first decoded-media or playback event. Its historical log omitted the failing line, packet size and timestamp. A local replay against that same deployed build reproduced the early 1008 with a 1,600-byte PCM frame. A newly added inbound minimum of 3,200 bytes rejected such frames, whereas the successful earlier diagnostic build accepted them. The exact carrier packet remains unknown.

The deployed correction accepts bounded, sample-aligned PCM across packet boundaries, keeps sequence and authentication checks and records safe failure locations plus a short byte/time measurement. Backend suite: 115 passed, two opt-in tests skipped. Matching container/source SHA-256 verified. A public WebSocket replay using live providers and 1,600-byte frames completed greeting, transcription, contextual generation, speech playback acknowledgement and cleanup. The returned speech answered the test question correctly. PostgreSQL and Redis probes passed. This did not involve a cellular call.

## Phase 14 · carrier start-frame correction

At 14:04:29 IST on 30 November the carrier authenticated. At 14:04:30 the AI listener rejected the start frame and requested close 1008 before provider use. Temporary format telemetry identified encoding base64, bit_rate 128kbps, sample_rate 16000 and no channels field. The parser now recognizes this specific descriptor and enforces the documented mono PCM framing for it. The backend regression suite passed 113 tests with two skipped. Live Groq recognized generated speech after decoding and segmentation, and Azure returned speech without fallback. A real handset conversation after the correction remains pending.

## Phase 14 · AI telephone listener

The operator heard the diagnostic greeting on a cellular call. The 13:00 IST carrier session received inbound media at 16 kHz; the prior logger retained only "other" for encoding and bit rate. The AI listener validates mono PCM descriptors and checks the stated width or throughput against the sample rate. On a format rejection it retains only the four bounded format fields in private, nonpersistent Redis for 15 minutes.

Before switching, 110 backend tests passed and two optional tests skipped. A separate synthetic WebSocket call using live Groq Whisper, Groq conversation and Azure Speech successfully answered two linked English questions about a synthetic color. Both responses retained the color; Azure produced audio without fallback. Automated interruption and local fallback tests passed. Carrier recognition, codec compatibility, cellular barge-in and non-English handset quality require manual testing. Forwarding remains disabled and phone profile verification remains enabled.

## Phase 14 carrier diagnostic · 30 November

The 12:56:17 IST carrier connection passed authentication. The start frame advertised 16 kHz and omitted channels. Encoding and bit rate were logged as other; their original values are unavailable. At 12:56:18 IST the server rejected the format and requested close 1008 before starting media processing. Playback-only diagnostic mode now accepts unfamiliar input labels while enforcing supported rate, mono, authenticated session setup and bounded media framing. AI mode still requires a supported input format. Nine Exotel tests passed, including the observed start-frame shape in diagnostic and AI modes. Actual handset playback remains pending.

## Phase 14 · diagnostic endpoint ready, awaiting dashboard configuration

All five Compose services passed health checks. The telephone service runs in diagnostic mode on loopback port 8013 with an empty transfer allowlist. Stable phone profile and WebSocket secrets are configured privately. No database volumes were removed. The smoke script passed. Seven targeted Exotel tests passed using python -m pytest after the bare pytest launcher failed to import the application.

The existing synthetic client received 70,400 greeting samples at 16 kHz on both loopback and the public Quick Tunnel. Logs showed inbound media and session termination. Public unauthenticated upgrades returned 403, and both /docs and /api/v1/status returned 404 on the tunnel. No cellular call or transfer was made. Operator confirmation of entitlement, charges, recording settings, ExoPhone assignment and an audible handset greeting precedes AI mode. Keep the tunnel process running during the demonstration. A new Quick Tunnel needs a new dashboard hostname. Reuse the existing WebSocket password from the ignored environment file. [Operator guide](PHASE_13C.md)

## Phase 13C

30 November 2026 · Local acceptance passed. PowerShell 7 scripts/test.ps1 passed 101 backend tests and 14 Vitest tests; two opt-in live tests skipped. Compose startup, bundle and PostgreSQL/Redis smoke checks passed. Chrome Playwright passed 28 desktop/mobile cases after updating a fixture that incorrectly expected a third-party URL to be labeled OpenStreetMap. The configured azure selector initially blocked startup; it now resolves to the existing neural provider. A price-extraction regression caught punctuation after a rupee amount and was corrected.

| Feature | Evidence |
|---|---|
| Website chat, browser voice, typing, VAD, interruption, captions, GPS, manual locality, weather, language selection, Wispr input, mobile layouts | Automated regressions with mocked external generation, media or browser capabilities where needed. Actual host Flow and handset language quality pending. |
| Device/service/budget changes, grounded business ranking, stable references, isolation, expiry and errors | Backend and browser regression suite passed. Live two-locality branch coverage pending. |
| Current web information | Configured free Tavily account authenticated; one basic search returned two source records. Groq authenticated the configured model catalogue. Fresh end-to-end spoken generation pending. |
| Personalization and privacy | A synthetic preference survived a PostgreSQL restart and was erased (HTTP 204). Tests covered incorrect PIN rejection, consent, deletion, browser profiles and session cleanup. No live telephone PIN test. |
| Telephone audio | Local authenticated synthetic client received 70,400 greeting samples at 16 kHz. Azure regional voice-list API returned 200 and all three Indian neural voices. Mock synthesis and fallback passed for English, Hindi, Hinglish and Tamil. |
| Forwarding | Synthetic current-list selection, stale confirmation rejection, authorized one-shot number retrieval and replay rejection passed. Trial/KYC, handset-to-handset transfer, disposition and charging remain manual. |

Compared configured provider credential values against ordinary workspace source and log files, excluding local environment, caches, dependencies and build output. No duplicate values found in that scan. Root .env is ignored. No Git metadata was available to inspect commit history. No carrier credits consumed, public tunnel started, or deployment published.

[Operator checklist and dashboard configuration](PHASE_13C.md)

## Final prototype rehearsal · 30 November 2026

The website and local telephone protocol are ready for operator testing. PowerShell 7 scripts/test.ps1 passed 92 backend tests and 14 frontend tests. Two opt-in provider tests were skipped. Chrome Playwright passed 28 desktop/mobile tests. Smoke checks reached the frontend, backend, PostgreSQL and Redis. An initial telephone diagnostic hit a startup race. After adding a listener health check, docker compose --profile telephone up -d --wait and scripts/simulate-exotel.py returned 70,400 generated PCM samples at 16 kHz. Logs confirmed session cleanup. The optional listener was stopped after verification.

No public tunnel, cellular call, external AI generation, live search, Azure synthesis or host Wispr dictation was exercised during this rehearsal. Carrier recording and account entitlement require operator inspection. [Manual rehearsal and timed demo](DEMO_MANUAL.md) · [Credential guide](DEMO_ENV.md)


## Phase 13A · 30 November 2026 · offline implementation verified, cellular acceptance pending

Added isolated Exotel ingress, diagnostic/mock/AI modes, bounded PCM processing, local telephone speech synthesis and shared conversation turns. No public tunnel, carrier or paid API was activated. The optional telephone container was stopped after its local test.

PowerShell 7 scripts/test.ps1 passed with 90 backend and 14 frontend tests. Two opt-in live tests skipped. Python 3.12 audioop and the existing AnyIO test client emitted deprecation warnings. All four standard Compose services were healthy. The Chrome Playwright suite passed 28 tests across desktop and mobile. A loopback protocol client received 60,800 non-silent-containing PCM samples at 16 kHz from a generated diagnostic greeting. Container logs showed start, audio reception and cleanup. Hindi, Tamil and mixed-language synthesis produced PCM in the telephone image. Live acoustic quality and the cellular round trip remain unverified.

[Implementation and evidence](EXOTEL_INTEGRATION.md) · [Windows operator guide](EXOTEL_LIVE_TEST.md)


## Phase 13 — 29 November 2026

Completed the disabled-carrier path. Phase 0 selected no authorized provider and the deployment has no provisioned telephone number, credentials, confirmed media/bridge access, controlled destination or approved spend. Implemented the provider-neutral Python contract and a read-only capability endpoint. Browser voice and controlled WebRTC continue independently.

PowerShell 7 scripts/test.ps1 passed with 83 backend and 14 frontend tests. Two opt-in external integration tests skipped. All four Compose services were healthy. The desktop/mobile Chrome Playwright suite (npm run test:e2e -- --workers=2) passed all 28 tests. A GET through the running frontend proxy confirmed state=disabled. Synthetic carrier signatures, session lifecycle and unsuccessful leg states were exercised offline. No carrier calls, live transfers, outbound enquiries or provider-specific media acceptance were tested. [Blockers and carrier evidence](PROVIDER_MATRIX.md).


## Phase 12 — 29 November 2026

Implemented optional Wispr host dictation guidance and a review-before-send editor. The host lists Wispr Flow in Windows Start apps. Physical dictation, host sign-in and recognition quality remain unverified. No server API entitlement or competition acceptance was established.

PowerShell 7 scripts/test.ps1 passed with 77 backend tests and 14 frontend tests. Two optional live-provider checks skipped. All four Compose services were healthy. The Chrome Playwright suite (npm run test:e2e -- --workers=2 against Compose) passed all 28 desktop and mobile cases. Synthetic Hindi and Tamil insertions remained editable until Send and shared one session. Existing search, context, voice and missing-key regressions passed. [Manual demo and official sources](WISPR.md).


## Phase 11 — 29 November 2026

Live listings with sourced international numbers support confirmed native dialler handoff and clipboard copy. A separate controlled receiver demo exchanges browser audio after private invitation and acceptance. Entering that demo ends the prior AI session.

| Verification | Observed result |
|---|---|
| PowerShell 7 scripts/test.ps1 | First attempt encountered a stopped Docker engine. After docker desktop start, 73 backend and 14 frontend tests passed, including ticket replay and invalid number checks. Two optional external integration tests skipped. Build, docs, smoke and all four service health checks passed. |
| npm run test:e2e -- --workers=2 using Compose and Chrome | 26 passed across desktop and mobile emulation. The two-peer test measured a decoded synthetic tone at both ends, then checked remote disconnect. The business-card test covered cancellation, explicit confirmation and copying a fixture number. |
| Device and network limits | Native URI dispatch was tested with a mocked device handler. Physical phone diallers, microphone hardware, separate-device LAN routing and PSTN calls were not exercised. No carrier or relay account was used. |


## Phase 10 — 29 November 2026

Browser personalization is optional. The migrated PostgreSQL table holds approved preferences and consent dates. All six English profile commands route to local readback or browser review. A new call has its own Redis session; only approved browser defaults can carry over. Disabling personalization and deleting a profile both erase the row and credential.

| Verification | Observed result |
|---|---|
| PowerShell 7 scripts/test.ps1 | 70 backend tests passed, including real PostgreSQL and Redis cases. Two opt-in Groq/weather checks skipped. The existing Starlette/AnyIO deprecation warning remains. All 12 Vitest tests passed. Documentation, frontend build and smoke checks passed. All four Compose services were healthy. |
| npm run test:e2e -- --workers=2 in frontend with Compose and Chrome | 22 passed across desktop and mobile emulation. Browser tests saved an approved profile, loaded a fresh chat, checked the preferred language and readback, reviewed removal, cancelled withdrawal and confirmed deletion. |
| docker compose exec -T backend alembic current and alembic check | Database at 0002_profiles (head); model and migration agree. |
| Voice and telephone scope | Synthetic audio and mocked transcription exercised the voice protocol. Physical microphone recognition for these phrases and live telephone verification were not tested. No carrier is enabled. |


## Phase 9 — 29 November 2026

Business discovery is integrated with text chat, voice turns and location changes. The active adapter searches OpenStreetMap through Overpass. A confirmed point and supported service are required. The response includes stable, attributed cards and preserves unknown and disputed fields.

| Verification | Observed result |
|---|---|
| PowerShell 7 scripts/test.ps1 | 60 backend and 12 frontend tests passed. Two opt-in integration tests skipped. Docs, builds and smoke checks passed. Docker Desktop initially had to be started. All four Compose services healthy. |
| npm run test:e2e -- --workers=2 in frontend with Compose and Chrome | 20 passed across desktop and mobile emulation, including the business result card and its subsequent reference. |
| Live Overpass adapter probes from the backend container | Two low-volume café lookups timed out. A diagnostic GET returned HTTP 406. Real business retrieval and the complete live Groq-to-card interaction remain unverified on this host. No fictional fallback was substituted. |


## Phase 8 implementation — 29 November 2026

Text and voice can retrieve current temperature and precipitation from Open-Meteo when the operator enables noncommercial access and the session has a confirmed point. Replies distinguish model estimates, unavailable evidence and conflicting values. Source details include a data link and separate retrieval and validity timestamps.

| Verification | Observed result |
|---|---|
| `pwsh -NoProfile -File ./scripts/test.ps1` | 55 backend tests and 12 frontend tests passed. Two optional integration tests skipped. Docker build, docs and smoke checks passed. All four services healthy. |
| `npm run test:e2e -- --workers=2` in frontend with Compose and Chrome | 18 passed across desktop and mobile emulation, including the source card attached to a completed chat answer. |
| `docker compose logs --since 3m --no-color --tail 3` | Sample showed frontend startup and backend status events. |

Groq and weather HTTP traffic were mocked during automated acceptance. The deployed provider combination remains unverified. General web retrieval awaits approved provider entitlements. [Live adapter check and manual steps](TESTING.md)


## Phase 7 implementation — 29 November 2026

Live calls now accept a conversational place name, a manual or consented saved locality, or an approximate browser position. Lookup candidates require confirmation. Changes invalidate obsolete results and preserve committed constraints.

| Check | Observed result |
|---|---|
| `pwsh -NoProfile -File ./scripts/test.ps1` | Passed. 48 backend tests and 12 frontend tests passed. One opt-in Groq test skipped. The production build, connectivity checks and smoke test passed. All four services reported healthy. |
| `npm run test:e2e -- --workers=2` with the Chrome channel and base URL http://127.0.0.1:3000 | 16 passed across desktop and mobile emulation. Cases cover manual locality, browser permission denial, a successful rounded fix and changing the radius during the call. |
| `docker compose logs --tail 4 --no-color` | Sampled startup and request status. Application logs showed no location payloads. |

The tests used a mocked Nominatim response and mocked speech and model providers. Live geocoding, physical GPS and credentialed spoken place extraction were outside the automated run. Search can use the new location revision in a later phase. [Manual acceptance](TESTING.md)


## Phase 6 implementation — 29 November 2026

Two consecutive synthetic interruptions retired old playback and started a new turn. The browser rejected injected late finals. Backend tests exercised cancelled recognition that returned a late transcript, interruption during model streaming, preservation of played prefixes and task constraints, end during processing and a delayed synthetic search result.

| Final browser timing, milliseconds | Desktop Chrome | Mobile Chrome emulation |
|---|---:|---:|
| Synthetic tone scheduled to synthesis cancel call | 107.2 | 108.8 |
| Estimated first voiced frame to synthesis cancel call | 100 | 100 |
| End-of-phrase control to mocked transcript | 9 | 5 |
| Transcript to first mocked response delta | 0 | 0 |
| First delta to mocked synthesis start | 0 | 0 |

Timings are individual observations. Near-zero mocked stages rounded to whole milliseconds. The check exercises real browser capture processing and VAD. Physical speaker stop time, microphone echo performance and credentialed Groq latency remain unmeasured.

- `pwsh -NoProfile -File ./scripts/test.ps1` passed with 43 backend and 12 frontend tests, successful smoke checks and all four containers healthy. One opt-in live Groq test was skipped. The initial frontend build needed Vite environment typings, which were added before the successful run.
- `npm run test:e2e -- --workers=2` with Chrome against the running Compose stack passed all 14 cases. An intermediate run timed out checking a transient caption. The final regression waits for the third answer and still asserts the 250 ms cancellation target independently.
- `docker compose logs --since 2m --no-color --tail 4` showed normal startup and lifecycle status events. [Device acceptance instructions](TESTING.md)


## Phase 5 implementation — 29 November 2026

Start a Call opens the browser voice conversation. The existing preview and text chat remain available. Speech and typed fallback use the same temporary session. Audio is buffered in memory and uploaded to Groq only when the browser finishes a phrase.

| Check | Observed result |
|---|---|
| `pwsh -NoProfile -File ./scripts/test.ps1` | Passed. All four Compose services healthy. Documentation, TypeScript production build, backend and store connectivity, and HTTP smoke checks passed. Backend 41 passed, one opt-in Groq test skipped. Frontend 11 passed. |
| `npm run test:e2e -- --workers=2` with PLAYWRIGHT_CHANNEL=chrome and PLAYWRIGHT_BASE_URL=http://127.0.0.1:3000 | 14 passed across desktop Chrome and mobile emulation. A synthetic microphone drove real browser resampling, the AudioWorklet and segmentation. Mocked speech events produced captions and triggered the device synthesis interface. The permission-denial case exercised the deployed voice socket and same-session typed fallback. |
| `docker compose logs --since 5m --tail 12 --no-color` | Sampled normal frontend startup and backend request-status events. |
| Live Groq and physical microphone | The running backend had no configured Groq key. No credentialed or physical-device call was run. Real acoustic performance, language quality and audible playback on users' devices await the [manual microphone test](TESTING.md). |


## Phase 4 implementation — 29 November 2026

Redis-backed guest sessions now serve both text transports. Ending a session deletes its data. A new call starts with empty context. The default idle lifetime is 15 minutes, with a one-hour absolute cap.

| Verification | Observed result |
|---|---|
| `pwsh -NoProfile -File ./scripts/test.ps1` | Passed documentation, production build, Compose health, real store connectivity, HTTP smoke and 7 frontend tests. All four containers healthy. |
| `docker compose -f docker-compose.yml -f infrastructure/compose.test.yml run --build --rm --no-deps backend-test` | 29 passed, including real Redis isolation, expiry, concurrency, deletion and cross-transport disconnect recovery. One opt-in Groq test skipped. Starlette emitted its existing test-client deprecation warning. |
| `npm run test:e2e -- --workers=2` against Compose with the Chrome channel | 10 passed across desktop and mobile emulation, including browser-initiated deletion and fresh-call verification. |

Provider requests were mocked for deterministic checks. Live Groq interpretation of natural language and the credentialed two-request flow remain unverified.

## Phase 3 implementation — 28 November 2026

The Compose site serves Text chat with streamed responses, stop and retry. The Groq adapter uses the Phase 0 verified GPT-OSS models. Phase 1 connectivity checks and the Phase 2 call preview pass regression tests.

| Check | Observed result |
|---|---|
| `pwsh -NoProfile -File ./scripts/test.ps1` | Exit 0. All four containers healthy. Documentation checks, 18 backend tests, 7 Vitest tests and PowerShell HTTP smoke passed. The Starlette test-client deprecation warning persists. |
| Playwright against Compose using local Chrome | 8 passed across desktop and mobile emulation. The new browser cases exercise mocked text generation, stop, retry and follow-up context. |
| Proxied HTTP status, POST and WebSocket checks | Missing credentials returned `missing_api_key`. A WebSocket request following eight POST attempts with the same session ID returned the real Redis quota error with retry timing. |
| Opt-in Groq integration | Skipped. No Groq credential was configured. Real model responses and language quality are pending credentialed verification. |

See [manual acceptance and the opt-in live test](TESTING.md).

## Phase 2 complete — 28 November 2026

The local Compose site serves the redesigned landing page and the labeled call preview. The preview covers all six states, text and captions, mute, timing, language, location, fictional business cards, and consented tab-only preferences. Phase 1 connectivity indicators continue to reflect the actual backend and stores. Live audio, provider search, and telephone access are pending future phases.

| Check | Observed result |
|---|---|
| `pwsh -NoProfile -File ./scripts/test.ps1` | Exit 0. Compose rebuilt the frontend and reported all four services healthy. Documentation checks, 8 backend tests with live storage connectivity, 7 Vitest cases, and PowerShell HTTP smoke checks passed. The Starlette deprecation warning persists. |
| `npm run test:e2e -- --workers=2` with installed Chrome and the Compose URL | 6 passed across desktop and Pixel 7 emulation. Covered landing/navigation, keyboard skip link, reduced motion, language, state simulator, timer, mute, captions, results, missing fields, transfer confirmation, location permission and preference deletion. No physical mobile device was tested. |
| Playwright screenshots | Inspected landing and call layouts at desktop and mobile sizes. Both passed the horizontal overflow check. |
| POSIX smoke test through Git Bash with `PYTHON_BIN=python` | Passed. Frontend bundle, liveness and direct/proxied readiness responded. |
| `docker compose logs --tail 12 --no-color` | Nginx started and readiness stayed at HTTP 200. Redis and PostgreSQL reported ready. |

The initial browser runs identified a language control label issue and a reduced-motion configuration issue. The final run passed after both fixes. See [Phase 2 manual acceptance](TESTING.md).

## Phase 1 complete — 28 November 2026

The four-service CPU-only foundation runs locally on Windows Docker Desktop with Linux containers. The frontend at http://localhost:3000 uses actual dependency probes. Calling is visibly disabled. The repository includes modular application packages, the migration baseline, provider configuration placeholders and cross-platform smoke checks.

| Check | Observed result |
|---|---|
| `docker compose config --quiet` for runtime and test configurations | Both validated. |
| `docker compose up --build --wait --wait-timeout 180` | Built and started successfully. Frontend, backend, PostgreSQL and Redis all healthy. Only loopback ports 3000 and 8000 published. |
| `pwsh -NoProfile -File ./scripts/test.ps1` | Exit 0. Documentation regressions, container builds, backend and frontend suites and direct/proxied HTTP smoke checks passed. |
| Backend container tests | 8 passed, including live PostgreSQL and Redis probes. One upstream Starlette TestClient deprecation warning. Native Windows unit run outside the restricted socket environment had 7 passed, with its explicitly opt-in live test skipped. |
| Frontend production build and component tests | TypeScript and Vite build passed. All 4 DOM tests passed on Windows and inside the Linux test image. |
| Headless Chrome at localhost:3000 | Three Connected rows rendered from the live API. The call button was disabled. |
| `sh scripts/smoke-test.sh` | Passed via Git Bash after setting `PYTHON_BIN=python` to select the installed Windows Python 3 interpreter. The default on Linux is python3. |
| `docker compose logs --tail 12 --no-color` | PostgreSQL and Redis reported ready, Nginx started and the backend logged successful readiness responses. |

The restricted host shell initially blocked Docker and loopback access. The full runtime verification above ran with authorized local access. Native Linux host installation was not independently exercised. No external provider account or GPU was used. See [manual acceptance](TESTING.md).

## Phase 0 complete — 28 November 2026

The initial repository inventory was empty. The ten permanent project documents and the Windows test workflow now cover the product brief and the external dependency review. The [provider matrix](PROVIDER_MATRIX.md) records dated official evidence. The [decision log](DECISIONS.md) records selected defaults. Application implementation awaits a subsequent phase.

| Check executed from the project root | Observed result |
|---|---|
| `pwsh -NoProfile -File .\scripts\test.ps1` | Passed with exit 0. All ten documents and local links passed, as did Phase 0 provider coverage and model decisions. This includes the documentation baseline regression. |
| `powershell -NoProfile -File .\scripts\test.ps1` | The legacy Windows PowerShell host failed its AuthorizationManager check. The documented command uses PowerShell 7, which ran successfully. |
| `docker compose version` | Reported v5.5.1. |
| `docker version --format '{{.Server.Version}}'` | Exit 1. Docker Desktop Linux engine pipe unavailable in this session. |
| `docker compose config --quiet` | Exit 1. No Compose manifest exists at this documentation phase. Container health checks could not run. |

Research used public documentation. No inference, speech, search-provider test queries, telephony traffic or billable resources were used. Runtime, language and carrier acceptance remain untested. See [manual acceptance instructions](TESTING.md) and [open issues](KNOWN_ISSUES.md).

On the subsequent readiness check all five Compose services were healthy. The previously tested Quick Tunnel reported zero edge connections, and its hostname no longer resolved from either Windows or the telephone container. The public handset path requires tunnel recovery before another manual test.

Browser interruption adjustment uses 200 ms sustained energy during answer generation and queued/active speech, with 320 ms pre-roll. The noise floor freezes during these periods. Fifteen frontend tests passed. Jason was inspected as a reference and uses Silero and Smart Turn. Browser energy gating cannot establish semantic intent or guarantee echo rejection.
