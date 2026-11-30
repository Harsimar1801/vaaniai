# Development status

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
