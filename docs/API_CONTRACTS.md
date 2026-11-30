# API contracts

## Phase 13C

Chat sources now accept source_type=web and optional weather fields. Business results retain the current snapshot and stable IDs. GET /telephony/exotel/destination is isolated on port 8013. It requires Basic authorization, CallSid, AI mode and a configured allowlist. It returns 403 when disabled or unauthorized, 400 for a missing/oversized SID and an uncached plain-text destination once for a confirmed call. Missing, expired and consumed routes return empty text. Conditional bridging reports null until verified.

## Phase 1 HTTP endpoints

Both routes are public, read-only GETs. Request bodies and credentials are unnecessary.

| Route | Result |
|---|---|
| `/health` | HTTP 200 with `{"status":"ok"}` while the API process serves requests. Independent of storage. |
| `/api/v1/status` | HTTP 200 with `{"backend":"connected","postgres":"connected","redis":"connected"}` when both real probes succeed. If either fails or exceeds the configured deadline, HTTP 503 with the same three fields. Each failed store reports `unavailable`. Responses carry `Cache-Control: no-store`. |

The frontend recognizes both 200 and 503 payloads. Network errors, unexpected HTTP codes and invalid payloads clear any previous healthy readings. The UI then displays backend unavailable and both stores unknown.

The Phase 2 preview uses the two existing HTTP routes for service status and liveness. Call events, text, results, transfers, location and preference changes are browser-side preview interactions. This phase introduces no call or personalization API.

## Phase 3 text chat

- `POST /api/v1/chat` accepts a JSON ChatRequest with UUID `session_id`, `request_id`, and `generation_id`, optional `language` (`en-IN` by default, `hi-IN`, `hinglish`, or `ta-IN`) and `messages` (objects with `role` and `content`). Roles alternate from user through assistant and end with user. Limits are 9 messages, 2,000 characters per message, 8,000 characters total and 64 KiB per request. Invalid bodies return HTTP 422 or 413. Send only the newest user message. For compatibility, validated older messages may be included and are ignored. Redis supplies the authoritative history. An omitted language retains the current session language.
- Accepted POSTs return HTTP 200 and UTF-8 NDJSON. A ChatEvent has a `type` and echoes the request and generation UUIDs. Expect `started`, zero or more `delta` events with `text`, and a terminal `done` or `error`. A limit or limiter outage can return an immediate `error`. Errors carry `code`, a safe `message` and optional `retry_after` seconds. To stop, close or abort the stream.
- `/ws/chat` accepts the same ChatRequest with `type: "start"`. It returns events as individual JSON text frames. One generation can run per socket. Send `type: "cancel"` with the request and generation UUIDs to receive `cancelled` if still running. Disconnect cancels the active generation. Invalid frames receive an `invalid_request` error without IDs when unavailable. Origins must match the configured browser allowlist if supplied. Idle timeout is 120 seconds.
- `GET /api/v1/providers/status` returns `provider`, `model`, optional `fallback_model`, and `status` (`available` or `unavailable`) with optional error fields. It checks primary model visibility using Groq's model list. A successful probe establishes visibility and credentials. Completion can still be rate limited or fail.
- HTTP and WebSocket requests with the same session UUID share eight attempts per 60 seconds. The Redis counter expires automatically. The server issues the UUID on session creation. A session can run one generation at a time across both transports.

## Phase 4 guest sessions

| Route | Behavior |
|---|---|
| POST /api/v1/sessions | Optional JSON body such as `{"language":"ta-IN"}`. Returns 201 with a fresh session. |
| GET /api/v1/sessions/{session_id} | Returns the last committed session and refreshes idle expiry. Returns 404 after deletion or expiry. |
| DELETE /api/v1/sessions/{session_id} | Returns 204, including on repeated deletion. Removes the state, generation lease and rate counter. |

Creation and retrieval return the server-issued UUID, language, structured context, bounded transcript, compacted excerpts and last completed generation ID. Keep the UUID private. Possession authorizes retrieval, turns and deletion. Session responses use no-store. A Redis outage returns 503 on lifecycle routes.

For a result reference, send `result_snapshot_id` from the displayed result set with the chat request. A missing or obsolete revision triggers clarification. Concurrent turns receive `busy`, expired sessions receive `session_ended`, and invalid model decisions receive `invalid_context`. A transport reconnect can reuse the in-memory capability until expiry.

## Future contracts

The following operations are design drafts for later phases.

| Operation | Required behavior |
|---|---|
| Start / end call | Create a fresh guest capability. Authorize access to its session. Ending twice is safe. Reject subsequent turns. |
| Submit turn / interrupt | Validate Pydantic event envelopes. Bind events to session and generation. Invalidate pending playback and ignore stale provider completions. |
| Change constraints | Merge changed fields. Changing location invalidates outstanding searches and displayed candidates. |
| Return candidates | Include source, retrieval time and known fields. Surface provider failure distinctly from an empty result. |
| Confirm transfer | Bind confirmation to candidate, destination, method and current revision. Consume once. Reconfirm on change. |
| Write preferences | Require explicit consent and authorized profile access. Validate up to twenty allowlisted non-sensitive keywords. |

Record request/response examples, event ordering, authentication, expiry, retries and compatibility tests here as each contract ships.

## Phase 5 voice WebSocket

Connect to `/ws/voice` on the same origin. Create a temporary session first, then send `{"type":"join","session_id":"<UUID>"}` within ten seconds. The server acknowledges with `session_started` and a handshake generation ID. The browser sends a fresh UUID for each utterance. All server events carry a generation ID.

| Direction | Message | Behavior |
|---|---|---|
| Client to server | speech_started | Include generation_id, language and auto_detect. Cancels the previous generation and opens a new segment. |
| Client to server | Binary | One 640-byte frame of mono 16 kHz signed little-endian PCM. Ordered frames belong to the active generation on this socket. |
| Client to server | speech_ended | A matching generation closes the segment for file transcription. |
| Server to client | speech_started, audio_received, speech_ended | Acknowledges the boundary events and the first audio frame. |
| Server to client | processing, transcription | Processing starts before recognition. Transcription carries text and the effective language used for the reply. |
| Server to client | ai_response | Text deltas carry final=false. A final=true event follows successful session commit. |
| Client and server | speaking | Browser sends on actual speech synthesis start. Server acknowledges the current generation. |
| Client to server | cancel | Discards matching partial audio and interrupts recognition or generation. |
| Server to client | error | Safe code and text. Empty or unclear speech prompts a repeat. Missing credentials, provider limits and unavailable storage are surfaced. |
| Client and server | end / session_ended | Explicit end deletes the session. The browser also supports closing the transport and using the shared HTTP DELETE route. |

The server enforces 640,000 PCM bytes per phrase, 25 seconds of elapsed capture time, a 120-second idle receive timeout and eight transcription submissions per session per 60 seconds. Conversation generation also uses the existing chat quota. Unexpected socket closure cancels active work, frees audio and permits reconnection to the same unexpired call. Typed fallback continues through the existing HTTP chat endpoint.

## Phase 6 voice turns

New voice clients send a positive monotonically increasing version with speech_started. Older clients may omit it on unversioned connections. Repeated or regressing start versions close a versioned stream with stale_turn. Audio stays ordered on that socket and other controls target their generation UUID. Session deletion, transport closure and explicit cancellation retire active local work. Frames already in transit can arrive after cancellation and the client discards them.

Voice controls and POST chat accept previous_generation and played_chars (Unicode code points). Counts refer only to the matching preceding answer. POST clients requesting spoken delivery set voice_reply=true. In temporary session state pending_playback holds up to 2,000 generated characters until the next turn reconciles the receipt. Speech synthesis completion confirms device delivery. It cannot establish whether the listener heard the sound.

## Phase 7 call location

GET and POST `/api/v1/sessions/{session_id}/location` return the current confirmed location, pending review or lookup, straight-line radius in kilometers, and location revision. The default radius is 5 km. The session UUID is the same capability used for conversation. Responses use no-store.

| POST action | Additional fields | Behavior |
|---|---|---|
| lookup | query, optional source (manual, spoken, saved) | Return up to five candidates for explicit selection. Statuses include choose, unknown, rate_limited and unavailable. A spoken lookup must match the session's pending spoken query. |
| confirm | optional zero-based candidate index | Confirm that candidate or use the pending name alone when the index is omitted. |
| gps | coordinates with latitude and longitude, accuracy_m | Store a coarse browser point and conservative accuracy for the call. |
| radius | radius_km between 1 and 50 | Update the radius while preserving the rest of the task. |

Each action includes the displayed revision. A stale update receives HTTP 409 and requires a refresh. An expired or deleted session receives 404. A confirmed place carries the display name, source, retrieval time, optional city, locality, point, accuracy and attribution. GPS may have only coordinates and accuracy. Spoken and typed conversation can set a pending location with status review.

## Live information events

A retrieval turn can emit `sources` before its answer delta. HTTP and chat WebSocket events include request_id and generation_id. Voice socket events include generation_id. Each source carries title, URL, snippet, provider, retrieved_at, source_type, valid_at and a publication date when supplied. The weather source includes temperature_c and precipitation_mm. Empty results or missing evidence yield a concise acknowledgement and a structured code such as empty, stale_data, unavailable, location_required, rate_limited, provider_failure, conflicting or timeout. A conflicting result retains its source details. Existing terminal events and cancellation semantics apply.

## Nearby business results

GET /api/v1/sessions/{session_id}/businesses returns a no-store object with snapshot (UUID or null), status (text or null), results (visible ordered records) and total (bounded candidate count). An expired session returns 404. Each live record includes business_id, name, category, sources, field_sources, retrieved_at, ranking_reasons and conflicts. Commercial details, contact fields, coordinates, update date and distance can be null. Distance is straight-line kilometres. The initial page contains at most three records. A more_businesses turn reveals up to three additional records and versions the list.

Chat and voice turns accept result_snapshot_id. Ordinal and comparative references resolve within the displayed snapshot. A changed location, budget or service invalidates the previous selection. A lookup failure can yield an empty snapshot with explanatory status.

## Browser profile

The same-origin /api/v1/profile resource requires X-Vaani-Profile set to 1. GET returns profile (null for guests) plus the server's approved topic list. The profile projection includes name, language, locality, keywords, consented_at and updated_at. Guest reads create no row or credential.

POST accepts those four editable fields, consent=true and revision. Use null revision on creation and the most recently read updated_at on replacement. Omitted optional text fields are cleared and omitted keywords become an empty list. The server rejects invalid fields and keywords (422), foreign origins or missing request guard (403), and stale or unauthorized updates (409). The credential travels only in the browser cookie. An explicit GET with readback=true adds a spoken summary. The voice client uses a fresh HTTP read so a profile created during the same call is available immediately. DELETE requires confirm=true and revision in a JSON body. Success returns 204 and clears the cookie. Missing credentials return 401 and stale revisions return 409. API operations have no URL parameter for a target identity.

Supported profile requests produce a generation-scoped profile event on HTTP chat, chat WebSocket and voice WebSocket. Its profile_command contains action (language, locality, view, remove, delete or disable) and optional value. This opens browser review. A recognized view request reads the profile of the requesting browser. A session ID alone cannot retrieve the profile.

## Phase 11 connections

POST /api/v1/sessions/{sid}/connections accepts business_id, snapshot and method (dialler or copy). The response includes name, normalized phone, source URLs, method and a 60-second ticket. Issuing a ticket replaces the previous one for that call. POST to the same path plus /confirm with ticket and confirm=true. Redis consumes the ticket once and the API rechecks the current displayed record. Stale, expired and replayed confirmations fail. A session end removes its pending ticket.

POST /api/v1/transfers with confirm=true creates a private test room and returns room, caller and receiver capabilities. WS /ws/transfer authenticates the first JSON message containing room, role and key and requires a configured browser Origin. Each role can join once concurrently. Only the receiver can accept or reject, only the caller can offer, and only the receiver can answer. ICE candidates pass between admitted peers. Disconnect ends the entire room. State messages include waiting, incoming, accepted, rejected, busy, failed, timeout and disconnected. The browser reports connected only from RTCPeerConnection.connectionState.

## Input modes

GET /api/v1/input-options returns wispr_mode (host_dictation or disabled) and stt_provider (groq). The response describes configuration only.

## Phase 13 carrier status

GET /api/v1/telephony/status returns state=disabled, provider=null, incoming=false, bridging=false, outbound_enquiries=false and reason=no_authorized_carrier. It requires no account and returns no phone numbers or credentials. The existing session connection API still accepts only dialler and copy. It rejects pstn before preparing a confirmation.

## Demo diagnostics

GET /api/v1/readiness returns a flat map of service names to human-readable states. It probes PostgreSQL and Redis, checks provider configuration locally and leaves device voice detection to the browser. The telephone listener receives secrets separately; the website backend receives presence flags only. Configuration cannot establish that an external account has accepted a request or that speech was audible.

## Phase 13A

The optional telephone service exposes only WS /ws/telephony/exotel on port 8013. The browser backend reports configured_unverified and incoming=null when Exotel is selected. This reports configuration, not carrier acceptance. [Authentication, format and events](EXOTEL_INTEGRATION.md).


## Voice progress

The live voice WebSocket emits generation-scoped `searching` and `verifying` events during retrieval and source checks. Clients still receive `processing` during recognition. The live call’s typed fallback opts in with the `X-Vaani-Progress: 1` header on HTTP chat. Its NDJSON stream includes `type=progress` and a `code` of `searching` or `verifying`. The location panel shows lookup activity for its pending HTTP request. Telephone progress playback uses opaque marks prefixed with `progress-` and never contributes to the answer delivery receipt.
