# Decisions

## Phase 13C

Use basic Tavily search with a shared 30-request daily cap, temporary caching and a duplicate-request guard. Keep website number handoff independent. Telephone forwarding requires a confirmed current listing and an operator-authorized controlled mobile destination. A separate stable secret supports PIN-authenticated caller preferences.

## Phase 3 decisions

- Keep live text chat separate from the simulated call interface. Use NDJSON for the website and expose an equivalent WebSocket protocol for future clients.
- Allow the Phase 0 verified GPT-OSS pair. Only an explicitly configured alternative can take over, on a primary model-not-found response before any text. Rate limits surface to the user with retry timing when Groq supplies it. The adapter keeps requests on the configured Groq project.

## Phase 2 decisions

- Give Start a Call an explicit preview description and keep a persistent development preview notice inside the call. The browser handles simulated phases, fixed results, and connection confirmation locally.
- Keep the product controls available in the Compose build so reviewers can exercise them without account setup. Use self-hosted fonts and motion that respects the device preference.

## Phase 1 decisions

- Serve compiled frontend assets through Nginx and proxy the API under the same origin. Bind the website and API to loopback for local development. Keep PostgreSQL and Redis on a private network.
- Use a dependency-independent liveness endpoint and a separate readiness endpoint with per-store results. A failed probe produces HTTP 503 while preserving evidence about the other service.
- Apply the empty Alembic baseline before API startup. Store only migration metadata in Phase 1. The default Compose deployment uses a named PostgreSQL volume and memory-backed Redis.

## Phase 0 decisions, 28 November 2026

**Feasibility verdict.** The documented APIs support a CPU-only web prototype within free allowances. Continuous public telephone access at ₹0 remains unverified. The latency, voice quality and spend of a complete call remain unmeasured. The [provider matrix](PROVIDER_MATRIX.md) records evidence and limitations for each choice.

| Area | Selected design | Revisit when |
|---|---|---|
| Groq | Proposed server configuration: `GROQ_LLM_MODEL=openai/gpt-oss-20b`, `GROQ_STT_MODEL=whisper-large-v3-turbo`. Leave `GROQ_FALLBACK_MODEL` unset by default. The documented alternative is `openai/gpt-oss-120b`. Keep strict extraction separate from streamed speech turns. | Account allowlist, quality, rate limits or catalog changes. |
| Wispr | Use existing Pro for host dictation during development and optionally in the editable guest input. The independently configured Groq backend serves website microphone sessions. | Official SDK terms grant streaming access or an organizer supplies a different requirement. |
| Speech output | Prefer matching local SpeechSynthesis voices. Evaluate eSpeak NG as the optional CPU server provider. Offer readable text when speech is unavailable. | Listener acceptance for each language and device. |
| Retrieval | Start with OSM provenance, bounded Overpass discovery and policy-compatible locality lookup. Use Open-Meteo for eligible forecasts. Keep providers with unclear access, billing or reuse rights disabled. | Actual traffic, rights or billing approval change. |
| Transfers | Design confirmed dialler and controlled WebRTC paths. Leave public numbers, PSTN bridging and outbound enquiries optional. | Carrier confirms eligibility, route, costs, media access and permitted use. |
| Delivery | Local CPU Docker Compose is the reproducible target. Optional public demo needs a separate deployment decision. The organizer's Round 2 live-link requirement still applies to an event submission. | An eligible entrant has the issued template and verifies hosting through the required date. |

## Phase 4 guest memory

Use a server-issued UUIDv4 bearer capability per call. Redis enforces a 15-minute idle timeout capped by one hour from creation. Both timeouts are configurable. A dropped transport releases its generation lease and leaves completed turns available until expiry. Explicit termination deletes immediately.

Each successful chat turn normally makes two requests to the configured Groq provider, one for a sparse JSON decision and one for streamed text. The server validates the decision before applying it. Sparse patches support changing individual constraints without restating the task. [Groq structured output documentation](https://console.groq.com/docs/structured-outputs)

## Phase 5 speech

Use the existing Groq project and configurable `GROQ_STT_MODEL`, default `whisper-large-v3-turbo`. The browser streams PCM to Vaani. Groq receives one completed WAV per utterance. Automatic detection omits the language hint. Manual English, Hindi and Tamil map to en, hi and ta. Hinglish also omits the hint and retains the mixed-language conversation preference. Code-switch accuracy requires device and provider testing.

The client retains captions for every turn. Playback uses matching installed local voices. Choose a specific voice in Speech settings or leave Automatic selected. The STT and TTS provider interfaces allow future adapters. No paid fallback is enabled. When both reported segment diagnostics suggest unclear speech (average log probability below -1 and no-speech probability above 0.6), Vaani requests a repeat. These thresholds are a conservative application heuristic. The interface reports no confidence percentage. [Groq speech recognition documentation](https://console.groq.com/docs/speech-to-text)

## Phase 6 playback accounting

Treat synthesis boundary offsets as a conservative lower bound on played text and convert browser UTF-16 offsets to Unicode code points before sending a receipt. Keep task constraints independently from answer delivery. Use the same abort and generation-ownership checks for delayed provider work and future search tasks. Live search remains outside this phase.

## Phase 7 location policy

Require review before exposing an extracted spoken place name to the map provider. Return candidate choices for every lookup and keep a label-only path for unmatched queries. Round browser coordinates to two decimals before upload and again at the API boundary. Add 800 m to browser-provided accuracy to account for rounding. Keep GPS in the ephemeral call session. Saved locality is an explicit tab preference and remains independent of call state. Radius means straight-line distance.

On the telephone, a caller's answer to a location question is an explicit lookup request. Keep that answer separate from business intent. Use a compact GeoNames India spelling index and at most one alternate Nominatim query. GeoNames provides spelling candidates only. Require spoken confirmation of the Nominatim result and keep search results fenced by the call generation. [Telephone workflow and index provenance](EXOTEL_INTEGRATION.md)

## Phase 8 provider scope

Use Open-Meteo only when the operator enables qualifying noncommercial access. Brave remains conditional on plan terms. Weather uses typed fields and localized response templates so external instructions and generated URLs cannot enter the answer. Current questions outside this adapter's coverage receive an explicit unavailable response. Provider selection reuses the existing multilingual classification request.

## Phase 9 — mapped business discovery

Use Overpass for bounded, user-triggered map queries. Device support, service-specific prices and stock need direct evidence. A retail phone shop alone does not qualify for phone repair. Merging requires an identical source ID, or a matching name and category within 50 metres plus a matching address or phone. Conflicting contact or commercial fields are withheld with an explicit conflict marker. When a ranking attribute is missing for any eligible candidate, omit that comparison for the whole group. A price comparison requires at least two displayed published prices. Registration and paid services are unnecessary.

## Phase 10 — consent and browser identity

Use a random browser capability with a one-way digest as the database identity. Profile mutations require an explicit approved full form and a current revision. No third-party login, paid verification, registration or browser-readable token is required. Withdrawing consent erases the profile immediately. The reviewed topic vocabulary prevents arbitrary sensitive tags. Keep editable names and locality optional. Voice commands propose changes; an explicit review step avoids persisting a recognition error. A future carrier integration must validate carrier authenticity and an independent subscriber challenge before using a dedicated server-secret HMAC of a canonical E.164 number. The Phase 10 adapter interface grants no profile write capability.

## Phase 11 — connection methods

Require field-level phone provenance, an unconflicted international number, a displayed stable business ID and the same result revision at review and confirmation. A separate user gesture launches the confirmed native handler or clipboard operation. Treat the handler handoff as unobservable beyond the browser request. Use host ICE candidates by default and no external relay or carrier. A controlled receiver is an explicitly invited browser, never a substitute for reaching the business phone number.

## Phase 12

Use Approach B. Pro does not establish server API access. No fallback uploads or OS automation are needed. [Evidence and configuration](WISPR.md).

## Phase 13 — leave PSTN disabled

No verified carrier selection or deployment entitlement was available. Define the carrier boundary without a carrier SDK, webhook or activation switch. Preserve all browser connection paths. Keep signed synthetic events in tests only. Revisit when there is a controlled incoming number, permission for both legs, account-specific media/codec and TTS support, permitted destinations, explicit spending authorization where needed, and enforceable usage limits.

## Phase 13A

Use inbound static WSS Basic authentication, isolated loopback ingress and eSpeak NG in the optional telephone image. Keep outbound legs and permanent telephone profiles disabled. Use a physical handset greeting as the gate before adding a Groq key.

## Final demo voice and provider checks

Keep local browser speech and CPU eSpeak NG as defaults. Operators with an existing authorized Azure F0 resource can opt into neural telephone replies with local fallback. Send synthesized response text only. Readiness uses local evidence so opening the dashboard consumes no provider credits.


Telephone search announcements follow actual provider operations. Work starts immediately and owns its cancellable progress task. A turn can receive one delayed reminder after 6.5 seconds in a long-running stage. The final answer can replace partially played progress. Same-stream stale sequenced frames are discarded before processing. Stream mismatches, replayed starts and malformed audio still undergo the existing rejection checks.
