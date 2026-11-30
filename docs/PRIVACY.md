# Privacy and data lifecycle

## Phase 13C

Tavily receives web queries or service/device terms, public business names and locality. Results use a five-minute nonpersistent Redis cache. Provider-side retention is separate. Phone PIN entry suppresses microphone processing. Only a protected identifier and explicitly approved profile fields enter PostgreSQL. Private readback can send response text to Azure when selected. Turn recording off on both applets. A destination expires after 20 seconds or one retrieval.

Phase 2 uses guest mode by default. With explicit consent, the preview holds language, locality, and selected keywords in tab memory. Disabling personalization or deleting the preview profile clears those values. Ending or leaving the call clears its text, location, and results. The browser discards coordinates after the optional location permission check. Preview data is neither sent to a provider nor written to browser storage or the database.

| Data | Planned handling |
|---|---|
| Audio | Process bounded buffers in memory. Release after recognition, interruption or end. Exclude from files, logs and tracing. |
| Turns, search context and location | Session-scoped only. Delete at call end. Apply an idle TTL in Redis and disable snapshots and append-only persistence for this store. Clear browser state and reject delayed writes after closure. |
| Preferences | Guest calls need no profile. Save only explicitly selected minimal preferences, including at most twenty approved non-sensitive keywords. Provide withdrawal and deletion. Never authenticate by caller ID. |
| Credentials | Server configuration only. Exclude from bundles, logs and repository. |

## External handling

During text chat Groq receives bounded recent turns, compacted excerpts and task context for interpretation and reply generation. The Redis session lives only in memory. Ending a session deletes that state. The browser attempts deletion on navigation or page exit. Idle and absolute expiries cover interrupted cleanup. A reconnect within the same open page can resume the call. PostgreSQL, browser storage and application logs receive no transcript. The Groq account's independent retention settings still apply.

Local deletion cannot erase a provider's independent records. Document each enabled endpoint, payload, retention and account settings before use. Send recognition only the necessary audio, the LLM only necessary context and search only the relevant query and coarse location. Keep phone numbers and unrelated personal details out of prompts. See the [provider matrix](PROVIDER_MATRIX.md) for sources. Review browser remote voices, host dictation and carrier metadata separately from the Vaani backend.

## Microphone data

Choosing Start a Call opens the browser permission flow. The browser keeps a short pre-roll in memory and sends voice-active segments, including their short leading and trailing buffers, over the call WebSocket. The backend wraps a completed segment in an in-memory WAV for Groq. Segment buffers and file handles are released after recognition, cancellation, timeout and disconnect. Ending the call or leaving the page stops microphone tracks and playback, closes the audio context and releases the session. The application writes no audio to Redis, SQL, disk or logs. Transcript text follows the Phase 4 session policy. Groq's account-level data handling applies to uploads. Playback uses device voices marked local by the browser.

## Phase 7 location handling

Browser GPS runs only after **Use my location** and the browser permission check. The browser reduces coordinates to two decimal places before sending them to Vaani. The API rounds again and keeps the coarse fix only in Redis for the call. Geocoding and language-model requests exclude GPS coordinates. When the operator enables weather and the user requests current conditions, Vaani sends the rounded point to Open-Meteo. The shared in-memory weather cache retains this point and report for up to five minutes independently of the call. Source links include the approximate point. Speaking and typing place names follow the ordinary transcript policy. Only explicitly submitted place labels go to the configured geocoder. Repeated public-place results may be retained in the in-memory lookup cache for 24 hours. The cache key uses a query hash. Location changes do not alter saved preferences.

## Nearby business queries

The Overpass adapter sends a fixed category filter, search radius and map centre. Browser GPS uses the existing two-decimal-place approximation. The adapter excludes transcript, budget, device, guest identifier and preferences from the query. Public listing data can remain in a shared volatile Redis cache for ten minutes, keyed by a hash of the endpoint and query. Ending a call deletes its selected business and result list. Source links open the public map operator's site.

## Phase 10 persistent preferences

An unregistered guest receives a fresh temporary call ID. A profile is created only on an explicit affirmative save. PostgreSQL stores a keyed phone identifier when applicable, an internal identifier, approved name, language, locality, zero to twenty allowlisted topic words, consent and its creation and latest approval times. A profile has no call-history foreign key. The browser holds a 256-bit random host-only credential in a Secure, HttpOnly, SameSite=Strict cookie. The database holds its SHA-256 digest as the internal ID. The UI never returns either identifier. The credential is bound to possession of that browser and has a one-year cookie lifetime renewed on save. Clearing cookies loses access to the profile. Choose **Delete saved profile** first to erase it.

Viewing a profile or starting a call loads approved defaults. Only a user-initiated lookup can use a saved locality. An exact supported memory command is handled locally on the server after transcription. The model cannot approve or execute changes. Review shows the complete proposed state. Unchecking a keyword, clearing a field or erasing the profile takes effect after confirmation. Disabling personalization erases the entire row and cookie. A denied or cancelled proposal creates no persistent record. Profile data and consent decisions are excluded from ordinary LLM prompts. Choosing to send a suggested topic makes that topic part of the current conversation.

Groq still receives submitted microphone segments for recognition, including spoken memory commands. Its independent retention and account settings are documented in the provider matrix. Browser confirmation, readback, and profile storage use no external identity or AI service. Local device TTS can read saved details aloud on request. Search providers receive data only through their documented lookup paths. Ending a call cancels local playback and capture, releases work and deletes temporary Redis state. An unexpected disconnect releases transport resources immediately; existing idle and absolute TTLs remove abandoned conversation state while allowing a brief reconnection.

## Connection privacy

The device dialler receives only the confirmed public number. Clipboard contents remain under device control. A test invite is a bearer credential in the URL fragment; share it only with the intended receiver. Random caller and receiver credentials expire with the private room. Peers exchange audio and ICE network information. Vaani has no recorder in this flow. The signalling server receives SDP and ICE in memory and sends no transcript, saved preferences or business search history to the receiver.

## Host dictation

The external client handles speech under its own policies. Vaani receives draft text through the editor and sends it on explicit submission. [External handling](WISPR.md).

## Conventional telephone calls

Phase 13 receives no live carrier metadata, call audio or call-detail records. A future verified carrier event carries caller metadata separately from assistant messages. Caller ID cannot authorize profile reads or writes. Carrier retention, recording defaults and billing records require review for the actual route before activation.

## Phase 13A optional carrier ingress

Guest telephone sessions discard caller numbers, DTMF and raw audio after processing. A hashed stream identifier is retained in volatile Redis for one hour for replay detection. Turn limits and deletion apply separately. Disable recording on the carrier flow. [External processing and retention](EXOTEL_INTEGRATION.md).
