# Windows testing workflow

From the project directory in PowerShell run:

```powershell
pwsh -NoProfile -File .\scripts\test.ps1 -DocsOnly
```

Use PowerShell 7. Expect exit code 0 and two PASS lines for the ten documents and Phase 0 coverage. This offline check validates local links, required provider coverage and the selected model IDs. Accuracy of linked external policies requires the manual review below. Run the checks again in every phase.

## Manual acceptance for the documentation baseline and Phase 0

1. Open AGENTS.md and follow each handbook link. Expect the named document to open.
2. In MASTER_SPEC.md locate the twenty core features and thirty-five rules. Check the CPU submission, deletion and transfer requirements against the brief.
3. In PROVIDER_MATRIX.md follow the official sources for the proposed defaults. Check status, account prerequisites, quotas and fallback. Expect uncertain access to be labeled.
4. In DEVELOPMENT_STATUS.md compare the recorded commands to available artifacts. Expect runtime and live checks to be explicitly accounted for.

## Phase 1 acceptance

1. Start Docker Desktop in Linux container mode or start Docker Engine on Linux. From the repository root run `docker compose up --build --wait` and `docker compose ps`. Expect four healthy services.
2. Open http://localhost:3000 and scroll to Service status. Expect all three rows to say Connected. At narrow widths each service should remain readable.
3. Open http://localhost:8000/health and http://localhost:8000/api/v1/status. Compare their bodies with [the HTTP contracts](API_CONTRACTS.md).
4. On a disposable local stack run `docker compose stop redis`. After the next poll, expect only Redis to read Unavailable. The API status is HTTP 503 and liveness remains HTTP 200. Run `docker compose start redis` and wait for Connected. Repeat with the postgres service. Stopping backend should show both stores as Unknown. Restore all services with `docker compose up -d --wait`.
5. Run `pwsh -NoProfile -File ./scripts/test.ps1` for the full regression workflow. It builds the stack and dedicated test images, runs backend unit and real-store tests, exercises React with success/degraded/unreachable API responses, and verifies live direct and proxied HTTP. It leaves the stack available for inspection. For isolated runs use a separate Compose project name and free host ports 3000 and 8000.
6. With the stack running, use `pwsh -NoProfile -File ./scripts/smoke-test.ps1` or on Linux `sh scripts/smoke-test.sh` (curl and Python 3). Both must exit zero and report PASS. Inspect `docker compose logs --tail 25`. To stop, use `docker compose down`, which preserves the PostgreSQL volume.

## Phase 2 acceptance

1. On the landing page open How it works, Use cases, and Privacy using the navigation. With Tab, check the skip link and visible focus. On a narrow viewport verify the single-column layout and absence of horizontal scrolling.
2. Choose Tamil on the landing page and activate Start a Call. Expect the development preview notice, Call language set to Tamil, Connecting followed by Listening, and an advancing timer. Use the simulator to inspect each phase. Toggle Mute and Captions, then type a message. Expect Processing, Searching, Speaking, and Listening, with fictional results and sample captions.
3. Inspect Moonrise Tea Room and Paper Planet Books. Expect sources and available details only. Confirm the first card's Connect action and verify that the preview reports no call was placed.
4. Change the locality or search radius. The results should clear. Try Use my location and either allow or deny the browser prompt. Expect a permission message. End the preview to freeze the timer and clear text and results, then start another preview.
5. Under Privacy, enable consent, pick a language and keyword, enter a preferred locality, and save. Open a new call preview and check the language and locality. Return to Privacy and delete or disable the profile. Guest mode should return and the fields should clear.

Run `npm ci`, `npx playwright install chromium`, and `npm run test:e2e` from the frontend directory. The browser cases run on desktop Chromium and mobile emulation. Set `PLAYWRIGHT_BASE_URL=http://127.0.0.1:3000` to target a running Compose stack. Set `PLAYWRIGHT_CHANNEL=chrome` to use installed Google Chrome instead of Playwright-managed Chromium. Screenshots are written under the frontend test-results directory. Vitest runs through the standard PowerShell regression workflow.

## Phase 3 acceptance

1. Start the stack with no Groq key. Open Text chat at http://localhost:3000/#chat, submit a short message and expect a server configuration error. The provider status route should report `missing_api_key`, and Phase 1 readiness should still be healthy.
2. Start the stack with an authorized free-plan Groq project credential using the root `.env`. Check provider status, then ask a short general question. Expect streamed text and a completed response. Ask a follow-up and check that the reply refers to the preceding turn.
3. Try Stop during generation, then Retry. Expect partial text to be identified and excluded from later context. Return home and reopen Text chat. Expect an empty conversation.
4. Run the full Compose regression workflow and the Playwright suite. Playwright uses mocked chat responses and exercises stop, retry, multilingual text and recent context. Backend tests mock upstream requests by default.

For one real provider integration test, use an environment with an authorized `GROQ_API_KEY` already set. Install `backend/requirements-test.txt`, change into `backend`, set `$env:RUN_GROQ_LIVE = '1'` and run `python -m pytest -q tests/test_chat.py -k live_groq`. Expect a successful model visibility check and one short streamed response. Clear `RUN_GROQ_LIVE` after the test.

## Later phases

Extend the PowerShell entry point with deterministic backend, frontend and previous-phase suites, failing on any nonzero exit. Use fixtures for unavailable, empty, stale and rate-limited responses. Gate live checks behind an explicit switch and check credentials before sending one minimal request. Test fresh calls, expiry, explicit end, late results, location edits, interruptions, consent and transfer replay. Record language, OS, browser, voice, input and observed result for language acceptance.

Run `docker compose config --quiet`, then `docker compose up --build --wait` and `docker compose ps` in an isolated test project. Assert each expected service is healthy and exercise its actual readiness endpoint. Shut down that test project with `docker compose down`. Record commands, expected output, actual results and limitations for each phase.

## Phase 4 acceptance

Run `pwsh -NoProfile -File ./scripts/test.ps1`. The backend test container uses the internal Redis service for isolation, conflicting writers, termination during generation, lifecycle, expiry and reconnection. Classifier tests mock Groq HTTP. Reference tests publish two fictional records only in test memory. Point Playwright at the running Compose URL to include the browser deletion check.

For a credentialed manual check, open Text chat, ask for Nothing Phone 2a repair in Kelambakkam within 5,000 rupees today, then change the budget to 3,000 and locality to Velachery. Ask which requirements are still active. The device, service and urgency should carry over. Choose End chat and open Text chat again. Ask what device you mentioned. A fresh chat should have no previous device. For an API-only check, create a session, retrieve it, delete it twice and retrieve it again. Expect 201, 200, 204, 204 and 404 respectively.

## Phase 5 manual microphone test

1. Set the backend-only GROQ_API_KEY in the root .env for an authorized free-plan project. Run `docker compose up -d --build --wait`. Open http://localhost:3000 in a browser with a microphone. On a remote device use HTTPS and allow its origin in CORS_ORIGINS.
2. Choose Start a Call and allow microphone access. Say “What is photosynthesis?” and pause for a second. Expect a transcript, a streamed answer and audible playback if a matching local voice is installed. Ask “Explain that more simply” within the same call. The answer should refer to photosynthesis.
3. Switch Call language to Hindi and then Tamil. Try “पानी क्यों उबलता है?” and “மழை எப்படி உருவாகிறது?” separately. For Hinglish try “Rain kaise form hoti hai?” Try both automatic detection and a manual language hint. Record browser, OS, voice name and actual recognition quality. A missing voice should leave the complete reply visible.
4. Speak while playback is active. Expect old playback to stop and the new question to take its place. Mute, speak, and check that no new turn appears. Unmute and verify a new phrase works. Disconnect the microphone or deny permission in a fresh call. Type a question in the same call and expect a reply.
5. End the call during capture and again during playback. Expect the microphone indicator and speech output to stop. Start another call and verify it has no prior context. A missing server key should produce a configuration message after a phrase, with no invented transcript.

Automated browser tests use a synthesized 48 kHz tone, a real AudioWorklet, mocked recognition and mocked speech output. Unit and WebSocket tests cover WAV encoding, all language hints, missing diagnostics, unclear input, session history and cleanup. The manual check validates the physical device and actual provider quality.

## Phase 6 interruption check

Run the Compose test script, then run npm run test:e2e -- --workers=2 in frontend with PLAYWRIGHT_CHANNEL=chrome and PLAYWRIGHT_BASE_URL=http://127.0.0.1:3000. The synthetic test interrupts the speaking fixture twice, sends a stale final event and verifies only the third answer completes. The measured interval from test-tone scheduling to cancellation includes capture, buffering, VAD and dispatch. The four browser performance measures (prefix `vaani:`) retain the latest local durations in milliseconds. Recognition and speech callbacks in this fixture are mocked.

For hardware acceptance, use the Phase 5 credentialed microphone setup. Request a long explanation. During audible playback say “Actually, explain only the first step.” Repeat during the replacement answer. Expect immediate playback interruption, preservation of the original topic and no resumption of either old answer. End during processing and check that speech stays stopped. Run once with headphones and once on speakers at normal volume to check for self-interruption. Inspect `performance.getEntriesByType('measure').filter(m => m.name.startsWith('vaani:'))` in the browser for software timings. Acoustic stop latency requires measuring physical playback.

## Phase 7 location acceptance

1. Open **Start a Call**. Enter a public locality, select **Look up place**, and confirm the intended match. With the map provider disabled, select **Use name without map match** and expect the typed name to appear without coordinates. Use a permitted provider endpoint to check a landmark, institution and six-digit PIN code.
2. Speak a request such as “I need phone repair near Central Station within 3,000 rupees.” Verify that **Location** shows the extracted place for review. Look it up and select the intended candidate or enter a city qualifier. Ask “Actually, use Velachery.” Confirm the change and verify that phone repair and budget remain in the conversation.
3. Select **Use my location** and deny access. Expect the manual option to remain available. In a second attempt grant access and expect **Approximate browser location**. Select a different radius and confirm that the location name remains visible. End the call and start again. Expect a blank call location and the default radius.
4. For automation run the PowerShell test script and the Playwright suite with the running Compose URL. API tests use mocked map and model providers with real Redis. Browser tests use simulated permission denial and an emulated location fix.

## Phase 8 retrieval checks

Run the normal Compose test script and browser suite. The backend fixtures exercise successful data, conflicts, malformed or malicious content, empty responses, missing credentials, timeouts, rate limits and cancellation. Browser tests open the source attached to a completed reply.

For an eligible noncommercial provider test, run the following in a backend Python environment with network access and the test requirements installed. The fixed test point is in Chennai. No personal GPS data or Groq key is required for this adapter check.

```powershell
cd backend
$env:RUN_WEATHER_LIVE='1'
python -m pytest tests/test_retrieval.py -k live_open_meteo -q
```

For manual acceptance enable weather as described in README, confirm a mapped point and ask for current weather in chat and voice. Expect a short model estimate and a source card. Change location during a pending lookup and verify that the obsolete reply is discarded. Ask for live train departures and expect an acknowledgement that current information could not be verified.

## Phase 9 business discovery

Run the existing Compose regression script, then the frontend Playwright suite. Backend cases exercise normalization, conflicting records, ranking with missing prices, provider failure, cancellation, location and budget updates, pagination and stale references. Playwright uses fictional intercepted records. Offline raw map examples are in demo-data/businesses-fictional.json and have no runtime loader.

For live acceptance, configure Groq, start Compose, open Text chat, share an approximate position or confirm a geocoded place, and ask for a nearby café. With mapped coverage and a reachable interpreter, expect up to three attributed cards with a retrieval time and straight-line distance. Compare a card with its source. Ask for more results, then select the second option. Change the location and confirm the old list is replaced. Ask for the cheapest option where prices are unknown and expect no price claim. With OVERPASS_URL empty, expect an unavailable message. A provider timeout or lack of mapped businesses should also produce an explicit status.

## Phase 10 privacy acceptance

1. With the Compose stack running, open the website in a fresh browser profile. Start a guest text chat and end it. Open Privacy and verify guest access is still active.
2. Open browser preferences, choose a name, Hindi, Chennai and two topics. Cancel changes, reload and verify no fields were persisted. Repeat and explicitly confirm. Reload and check the saved fields; a separate browser profile should still be a guest.
3. Start a new call. Verify the preferred language, empty conversation and unset current location. Use saved locality only if desired. Say “What do you remember about me?” and check the readback against the form. For voice input configure Groq and a matching local voice; typed commands use the same handler without a model key.
4. Say “Save Chennai as my preferred locality”, review and save. Say “Remove that preference” and confirm the cleared locality. Remove one keyword in the form and confirm; other fields should remain. New sessions should have no transcript or search results.
5. Ask to delete the profile and cancel; reload and verify it remains. Then disable personalization and confirm erasure. Reload and verify guest mode. SQL-backed tests also cover twenty approved keywords, invalid keywords, revision conflicts, absent credentials, denial, and a separate browser. The session regression suite verifies expiry and cleanup.

## Phase 11 manual checks

1. Start Compose and open localhost:3000 in a browser. Start text chat, select **Switch to controlled test receiver** and confirm. Open the displayed private link in another browser session on the same machine within one minute.
2. Join and reject. The caller should see rejected and can return to Vaani. Repeat with a new invitation and accept. Grant both microphone permissions, use headphones, and check speech in both directions after both peers show connected. Remote audio controls allow manual playback. Disconnect either side and verify both microphones stop. With an unanswered invitation expect timeout after one minute.
3. On a live result with a cited international phone number, choose a method, review the displayed business and cancel. No external action should occur. Repeat with **Copy number**, confirm and copy; paste locally and compare with the cited listing. On a device with a telephone handler, confirm the dialler option and open it. Verify the displayed number and cancel in the dialler before placing any call.
4. The browser regression uses separate browser contexts, real RTCPeerConnections, synthetic tones and an analyser on each incoming audio track. Backend tests exercise expiry, rejection, busy roles, unauthorized access, invalid destinations, stale selections and confirmation replay.

For a two-device LAN test, serve the loopback frontend through a trusted HTTPS reverse proxy on the Docker host. Forward both HTTP and WebSocket upgrades to port 3000. Add that exact HTTPS origin to CORS_ORIGINS and recreate the backend. Open the same HTTPS hostname on both devices and allow microphone access. The receiver link uses that hostname. Client isolation or blocked peer traffic can prevent a connection even when both pages load. The same-machine procedure needs no proxy.

## Phase 12

Follow the [host dictation demonstration](WISPR.md). Browser tests simulate external Unicode edits. Real Flow microphone recognition needs a manual check.

## Phase 13 disabled-carrier acceptance

1. Start Compose and open http://localhost:3000/api/v1/telephony/status. Expect disabled and false for all three capabilities. The endpoint should work without a carrier credential.
2. Open Text chat or Start a Call and use the existing browser acceptance steps. Controlled WebRTC and dialler handoff keep their separate behavior.
3. Run the Compose test script. test_telephone.py uses synthetic signatures, timestamps and call states, checks replay and invalid signatures, creates and cleans up an actual temporary Redis session, wraps normalized audio in a WAV, and checks that PSTN requests are rejected. Prior tests cover one-use business selection confirmations. No carrier network calls are made. Carrier-native codecs, signatures, server speech playback, billing and real bridge outcomes require separately authorized live testing.

## Phase 13A

Run scripts/test.ps1 for synthetic protocol, segmentation, shared-engine and interruption regressions. Use the [separate staged live guide](EXOTEL_LIVE_TEST.md) for the isolated local simulation and controlled cellular acceptance.
