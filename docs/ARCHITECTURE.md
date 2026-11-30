# Architecture

## Phase 13C

Tavily handles non-weather live questions and adds source-backed candidates and branch-specific facts to map discovery. Name, locality and geocoded distance constrain web candidates. Existing ranking, budget filtering and snapshot references apply across channels. Telephone profiles use a stable server secret, protected caller identifier and eight keypad digits. The isolated telephone process can release one confirmed destination to an authenticated Connect applet.

## Delivered in Phase 1

The browser loads a Vite production build from Nginx on port 3000. Nginx proxies same-origin API requests to FastAPI on port 8000 using Docker DNS. Only these two ports bind to the host loopback. A separate internal data network connects the backend to PostgreSQL and Redis. Frontend containers have no route on that network.

FastAPI creates one asynchronous SQLAlchemy engine and Redis client per worker lifespan. Readiness concurrently checks SQL and Redis with per-probe deadlines. Alembic advances to the empty foundation revision on startup. PostgreSQL uses a named volume. Redis disables AOF and snapshots and mounts a tmpfs at its data path. API application events use JSON logs without request bodies, headers, URLs or credentials.

## Delivered in Phase 2

The landing page links to a browser-only call preview at `/#call`. A React reducer owns call phase, timing, language, mute, captions, and result visibility. Preview timers carry a revision so an ended call or a change in language or location invalidates pending results. Business cards render optional fields from a fixed fictional fixture. The connect action requires explicit confirmation and displays a preview outcome.

Opt-in preferences remain in React memory for the lifetime of the page and apply language and locality to the preview. Leaving the call clears its local input and results. Device location uses the browser permission prompt and discards the coordinates. Phase 1 remains responsible for the real service status panel.

## Delivered in Phase 3

The browser streams NDJSON from the chat endpoint and can abort in progress. A WebSocket transport exposes the same typed generation events and correlated cancellation. Both use the same Redis attempt counter and an asynchronous provider interface. Groq credentials stay in the backend process. The chat view owns bounded context in memory and isolates partial responses from the next turn.

## Delivered in Phase 4

Both chat transports acquire a token-fenced Redis lease before loading session state. Groq classifies the newest message and Pydantic validates the decision. A partial update merges only explicitly supplied fields. A new task clears the old constraints, result snapshot and conversational excerpts. Changing a search constraint invalidates current results and pending operations. Result references resolve against the caller's displayed snapshot and stable business IDs.

The server supplies the updated context and bounded history to the streaming provider. Successful stream completion commits the full turn atomically before emitting done. Cancellation or an invalid model decision leaves the previous completed state available for reconnection. Deletion and expiry fence out late writes. Recent history holds up to four pairs or 6,000 characters. Older pairs contribute short excerpts to an 800-character buffer alongside the structured task.

## Later phases

A guest opens the accessible React/TypeScript website (Vite and Tailwind, with Framer Motion where appropriate). Microphone capture through an AudioWorklet or equivalent and voice activity detection feed a FastAPI WebSocket. The browser also accepts typed or dictated text. All provider credentials belong on the server.

The call coordinator owns session state in ephemeral Redis. Each turn carries a generation number. Speech onset immediately stops client playback and advances the generation. The server cancels outstanding tasks where possible. Both ends discard late text, search results and audio for obsolete generations. A location edit advances the search revision and retains other constraints.

Provider interfaces cover recognition, generation, synthesis, geocoding, retrieval, discovery and telephony. Normalize business records with field-level sources, deduplicate conservatively and rank by requested constraints, location and evidence. Missing contact details, prices or ratings remain unknown. Separate current source-backed answers from general assistance.

PostgreSQL, SQLAlchemy and Alembic handle consented preferences. The browser opens the native dialler only after confirmation. A controlled receiver accepts a WebRTC transfer through signaling. An optional carrier adapter would own real phone numbers, call legs and bridging. Deployment target is a CPU-only Compose stack with web, API, Redis and PostgreSQL services.

## Phase 5 browser voice

The landing page opens live voice at `/#voice`. The simulator stays at `/#call`. Both speech and typed fallback share the same Redis session. The browser requests mono microphone capture with echo cancellation, noise suppression and automatic gain control. Its 16 kHz AudioContext resamples device input before an AudioWorklet converts it to signed PCM16 in 20 ms frames. The worklet limits outstanding messages to eight. An energy detector retains 200 ms of pre-roll, opens after three voiced frames, and closes after 640 ms of quiet or 20 seconds of captured samples. The socket disconnects on excessive send backlog.

The voice WebSocket accumulates one utterance in memory. GroqWhisper implements STTProvider and sends a completed WAV to the transcription endpoint. The existing chat coordinator owns context updates and generation. A new speech onset cancels outstanding work and playback. The call reducer receives live transport and device playback states. Nonempty text deltas become visible immediately. After a committed answer, TTSProvider plays the caption through a matching local SpeechSynthesis voice. A missing voice or synthesis error leaves the caption readable. Browser, recognition and conversation errors offer typed input. No GPU or local speech model is required.

## Phase 6 interruptions

Microphone capture continues during playback. The segmenter tracks the background level, retains ten frames of pre-roll, and requires five consecutive above-threshold frames during playback. Normal onset takes three frames. Playback uses a higher amplitude threshold in addition to the browser's requested acoustic echo cancellation. A debounce resets on a quiet frame. Set VITE_VAD_SILENCE_FRAMES at Vite build time to change the trailing silence interval (5–100 frames, 20 ms each, default 32).

InterruptionController invalidates the active ID, cancels synthesis and its queue, aborts any HTTP generation and sends a cancel control. Each new turn receives a UUID and increasing request version. GenerationOwner cancels the backend asyncio task and invalidates its ownership token. Token-checked Redis releases let the next utterance proceed without waiting for a slow obsolete task. Recognition and future async tool operations can use GenerationOwner.result. Generation checks before publication and Redis commit fencing protect against a provider returning after cancellation. Closing an HTTP stream or task releases local work. External inference may still finish on the provider.

Voice turns checkpoint validated user intent before generating the answer. Generated text stays temporarily available for a playback receipt. The next turn supplies the last confirmed synthesis boundary or the full character count after successful playback. The server uses that prefix only when the previous generation matches. When a device sends no boundary before interruption, the assistant history records no confirmed spoken reply. Captions can show more than was spoken. Text-only chat retains the Phase 4 completed-turn behavior.

## Phase 7 location

The shared conversation classifier can mark a location from speech or typed conversation for review. The live call refreshes the separate location resource after turns. Explicit lookup calls the configured GeocodingProvider. All map matches, including single candidates, require selection. Browser GPS goes straight to the call session as an approximate point. A reviewed name can serve as a location label while coordinates remain unknown.

The call keeps a location revision separate from the result snapshot. Manual, GPS and radius updates compare-and-set the session JSON in Redis. A successful update revokes the existing turn lease atomically and invalidates the result snapshot and pending operations. This preserves constraints from the most recent committed state. The browser invalidates its active generation when editing location. The backend checks the lease before streaming subsequent response deltas. The same context invalidation applies to conversational changes. Future search execution can use the confirmed point and revision to launch or replace a search. The distance helper computes great-circle distance in kilometers.

## Phase 8 retrieval

The conversation decision selects none, current_weather or unsupported_live. The backend owns endpoints, parameters, credentials, result schema and deadlines. Open-Meteo receives only a rounded confirmed location and fixed weather variables. It returns at most one result. Application-wide Redis budgets and a five-minute maximum cache lifetime bound requests. Verify valid time, unit declarations and numeric fields before answering. Untrusted extra fields are discarded. Sources are tied to the request and generation on HTTP and both WebSockets. Redis lease and cancellation checks precede evidence publication. Source cards are transient in the browser. The model handles ordinary conversation and cannot call URLs.

## Phase 9 business discovery

Text and voice use the same validated business intent. An allowlist maps nine categories to specific map tags. Only a confirmed point can launch a bounded lookup. Each adapter returns normalized businesses with source identifiers and retrieval times. Ranking merges duplicate records, filters incompatible known prices and orders comparable evidence, then breaks ties by stable ID. Redis retains the result snapshot for the call. Chat turns and location revisions fence updates using the existing session lease. The browser fetches the committed snapshot after completed turns and location edits, and sends its identifier with references.

## Phase 10 personalization

The profile resource and SQLAlchemy model are separate from the Redis conversation model. An Alembic migration creates the PostgreSQL table. A browser credential resolves to its own row. All updates and erasures compare the last approval timestamp in the same SQL statement. There is no profile enumeration route. The profile form receives the keyword vocabulary from the API. The website reads the profile independently of call creation and can use guest mode when the read fails. Profiles never supply prior call turns or an active location.

Supported English memory commands are intercepted before LLM classification and return a structured review event. Confirmation occurs in the browser form over the profile API. The backend builds a spoken readback from the browser-authorized record on request. The carrier verifier contract accepts authenticated carrier payloads and requires separate subscriber verification before deriving a pseudonymous match key. No telephone endpoint or caller-ID login is active.

## Business connections

ConnectionProvider separates destination handling from selection. Dialler and clipboard consume reviewed, source-backed numbers. VoicePeer implements a separate controlled browser endpoint. PSTNProvider reserves the carrier integration contract. Transfer rooms use two random role credentials and process-local signalling in the single-worker Compose backend. A room expires after 60 seconds awaiting acceptance, 30 seconds awaiting an answer, or 15 minutes after the answer. The clients additionally time out if media negotiation stalls. Switching to the test room unmounts the AI session and closes its capture and playback before a new peer microphone opens.

## Phase 12 host dictation

Host dictation supplies ordinary Unicode edits to the chat composer. Sending the draft enters the existing session, context, search and streaming response path. Groq Whisper remains independent.

## Phase 13 carrier boundary

The backend TelephoneProvider protocol describes authenticated incoming/status events, caller metadata, normalized 16 kHz mono PCM16 audio, playback, status and termination. Optional protocols isolate playback clearing and bridging. A bridge request identifies a session, result revision, business and PSTN-specific confirmation; the caller cannot supply a number through that contract. Real providers would need to validate, consume and enforce these claims before placing a leg. The existing independent caller-verification contract applies to access to saved preferences.

No carrier is instantiated. The only external telephone API surface is a read-only disabled capability report. There is no inbound webhook, media ingress, PSTN bridge or outbound enquiry operation. Real codec conversion, server synthesis, carrier signature and replay verification, duration budgets and destination policies are deferred until an authorized route and its actual formats are known. The effective allowed number of PSTN calls and minutes is zero.

## Phase 13A

A separate authenticated WebSocket ingress adapts Exotel PCM to shared recognition, session, conversation and search services. Local eSpeak NG handles telephone playback. [Wire protocol and lifecycle](EXOTEL_INTEGRATION.md).
