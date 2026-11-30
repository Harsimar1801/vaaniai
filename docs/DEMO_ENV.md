# Demo environment

## Phase 13C

`TAVILY_API_KEY` is optional and server-only. Use a free Tavily project with pay-as-you-go disabled. `PHONE_PROFILE_SECRET` is a separate stable local secret of at least 32 characters. Empty disables telephone memory. Rotation invalidates existing phone credentials. `EXOTEL_TRANSFER_ALLOWLIST` is an optional comma-separated set of consenting controlled Indian mobile destinations in E.164 format. Empty disables forwarding. Carrier second legs can incur charges. `EXOTEL_TRANSFER_CONFIGURED` is an internal presence flag. Both `azure` and `azure-f0` select Azure speech. Check the resource SKU before use. [Setup instructions](PHASE_13C.md)

Edit the ignored root .env. Copy .env.example only if .env is absent. Recreate affected containers after editing. Below, “default” means leave the supplied example value or omit the variable. Only entries explicitly called keys or secrets require credentials. Local settings have no service charge.

| Variables | Required value, source and cost |
|---|---|
| POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD | Compose supplies local database defaults. Keep existing values for an initialized volume. Password is a database credential you choose. |
| POSTGRES_HOST, POSTGRES_PORT, REDIS_HOST, REDIS_PORT | Backend settings for native deployments. Compose uses internal service DNS and default ports; omit when using Compose. |
| PROBE_TIMEOUT_SECONDS, SESSION_IDLE_SECONDS, SESSION_ABSOLUTE_SECONDS | Local numeric deadlines in seconds. Defaults 2, 900 and 3600. |
| CORS_ORIGINS | Default JSON list covers localhost. For other deployments supply your exact browser origin. |
| AI_PROVIDER, STT_PROVIDER | Default groq for model and microphone transcription. |
| GROQ_API_KEY | Server secret from your Groq project, required for live AI. Leave blank for diagnostics, preview and local commands. Use a free-plan project within quota for ₹0; billing depends on your project. |
| GROQ_LLM_MODEL, GROQ_STT_MODEL | Use supplied Groq catalog defaults openai/gpt-oss-20b and whisper-large-v3-turbo. |
| GROQ_FALLBACK_MODEL, GROQ_TIMEOUT_SECONDS | Optional supported model in the same Groq account (blank disables) and numeric request timeout. Model use counts toward project quota. |
| WISPR_ENABLED, WISPR_INTEGRATION_MODE | Defaults true and host_dictation. Set false or disabled to hide guidance. Host sign-in and its free allowance or existing Pro plan are separate. |
| TTS_PROVIDER | Browser placeholder. Device speech uses installed local voices. Leave default. |
| TELEPHONY_TTS_PROVIDER | Default espeak-ng requires no service key. Optional azure-f0 selects neural speech only in telephone AI mode; local eSpeak handles missing credentials or provider failure. |
| AZURE_SPEECH_KEY, AZURE_SPEECH_REGION | Optional. For azure-f0 obtain both from an existing authorized **F0** Speech resource's Keys and Endpoint page. Verify SKU and quota in Azure; software cannot determine your billing tier. Paid resources can charge. Keep both blank for default. Only spoken reply text is sent to Azure. |
| OVERPASS_URL | Default public OSM interpreter for low-volume user searches. Empty disables. A private instance may incur costs. |
| NOMINATIM_URL, OSM_USER_AGENT | Both required for named locality lookup. Use a permitted endpoint (for eligible low-volume requests, https://nominatim.openstreetmap.org) and a distinctive app identifier with operator contact. Leave blank for GPS-only. See README usage policy. |
| OPEN_METEO_ENABLED | Set true for eligible free noncommercial current weather. Default false. |
| TELEPHONY_PROVIDER, EXOTEL_MODE | Empty disables carrier selection. Use exotel plus diagnostic, mock or ai with the telephone Compose profile. Real carrier minutes may consume credits in any mode. |
| EXOTEL_WS_SECRET | Required only for telephone ingress. Generate a random local password of at least 32 characters as shown in the manual. Shared with your applet. |
| EXOTEL_ACCOUNT_SID | Optional additional account check; obtain from your Exotel dashboard. Leave blank otherwise. |
| TELEPHONE_MAX_CALLS, TELEPHONE_DURATION, TELEPHONE_IDLE | Local guardrails. Default one call, 120 seconds total, 25 seconds idle. These do not establish a carrier tariff. |
| TELEPHONE_BUFFER_SECONDS, TELEPHONE_TURNS_PER_MINUTE | Default ten seconds per segment and five recognition turns/minute. |
| TELEPHONY_NUMBER, EXOTEL_API_KEY, EXOTEL_API_TOKEN, EXOTEL_REGION | Reserved, leave blank. Static inbound Voicebot uses the WSS password. |
| BUSINESS_WEBSITE_ALLOWLIST, BRAVE_SEARCH_API_KEY, GOOGLE_PLACES_API_KEY, JUSTDIAL_PARTNER_ENDPOINT, JUSTDIAL_PARTNER_TOKEN, REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET, REDDIT_USER_AGENT | Reserved for future approved providers. Leave blank; buying access does not enable these adapters. |
| TURN_URL, TURN_USERNAME, TURN_CREDENTIAL, TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, PLIVO_AUTH_ID, PLIVO_AUTH_TOKEN, VONAGE_APPLICATION_ID, VONAGE_PRIVATE_KEY_PATH | Reserved relay/carrier settings. Leave blank. The controlled WebRTC demo uses local candidates. |
| VITE_VAD_SILENCE_FRAMES | Optional frontend build-time tuning. Keep default 32 frames for the demo. Never place secrets in VITE variables. |
| PLAYWRIGHT_BASE_URL, PLAYWRIGHT_CHANNEL | Optional browser-test overrides. Use http://127.0.0.1:3000 and chrome for installed Chrome against Compose. |
| RUN_CONNECTIVITY_TESTS, RUN_GROQ_LIVE, RUN_WEATHER_LIVE | Test-only switches. Compose test configuration enables local store checks. Leave external live switches unset for mock regression tests. |

**₹0 prototype:** standard Docker startup and simulated calls need no external keys. Add only a free-project GROQ_API_KEY for live browser AI. Keep default local voices. For a qualifying weather demo enable OPEN_METEO_ENABLED. Use GPS for nearby searches or configure both geocoding settings. Actual cellular testing requires an entitled trial and may use carrier credit. No verified per-minute price supports a zero-cost guarantee for a handset call.

Compose derives EXOTEL_SECRET_PRESENT, AZURE_SPEECH_CONFIGURED_KEY and AZURE_SPEECH_CONFIGURED_REGION for diagnostics from the nonempty settings above. Leave these internal flags unset. They carry no credentials and incur no cost.
