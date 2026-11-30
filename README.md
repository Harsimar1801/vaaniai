# Vaani AI

## Phase 13C

Team VaaniV builds Vaani for people who rely on ordinary phones. The [Phase 13C operator guide](docs/PHASE_13C.md) covers web and nearby business search, telephone memory, Exotel setup, controlled transfers, and the submission checklist. Start with the default local Docker stack. Carrier acceptance requires a real handset rehearsal.

One voice. Endless possibilities.

## Hackathon prototype

Start with the [18-step demo rehearsal and three-minute script](docs/DEMO_MANUAL.md) and [environment and cost guide](docs/DEMO_ENV.md). Website and telephone use the same temporary conversation and Groq pipeline. The website uses device voices. The optional Exotel Voicebot listener uses local CPU speech or opt-in Azure neural speech. Wispr Flow runs on the presenter's device and inserts editable text into the website. The fictional preview works offline after startup. External AI, carrier entitlement, voice quality and hackathon eligibility require separate verification.

Each guest text chat gets a fresh temporary Redis session. Vaani carries the current task and recent conversation across turns. Choose **End chat** to delete the session. **Start a Call** opens a browser voice conversation. Allow the microphone, ask a short question, then pause. Vaani sends the completed phrase to Groq Whisper, generates the reply using the current session, and reads it with a matching local device voice when available. Captions and typed input are available in the same call. **Try preview** still opens the fictional call simulator.

To enable **Start a Call** and **Text chat**, set `GROQ_API_KEY` in the untracked root `.env` and run `docker compose up -d --build --wait`. Use an authorized Groq project on the free plan for the ₹0 demo. The app uses the project's billing configuration. The default model is `openai/gpt-oss-20b`. The optional fallback is disabled by default. Phase 1 diagnostics and the call preview work without credentials.

## Run locally

Install Docker Engine with the Compose plugin, or Docker Desktop using Linux containers. Start the engine and run the following from this directory. The initial build needs internet access for images and dependencies. Running Phase 1 needs neither a provider key nor a GPU.

```sh
docker compose up --build --wait
docker compose ps
```

Open [Vaani AI](http://localhost:3000). Choose **Start a Call** to speak over localhost or HTTPS, **Try preview** to open the simulator, or scroll to **Service status** to see backend and store connectivity. The API exposes [liveness](http://localhost:8000/health) and [service readiness](http://localhost:8000/api/v1/status).

## Configuration and storage

Compose works with local development defaults. To override them, copy `.env.example` to `.env` before first startup. The sample PostgreSQL password is for this loopback-only demo. Set `SESSION_IDLE_SECONDS` (default 900) and `SESSION_ABSOLUTE_SECONDS` (default 3600) to control session lifetime. Blank provider entries document future integrations. Database initialization variables take effect on an empty PostgreSQL volume.

PostgreSQL persists across `docker compose down`. Redis data is ephemeral. Neither data service publishes a host port. The API applies the Alembic migration before serving. View logs with `docker compose logs --tail 25`.

## Verify

For the full Windows workflow, use PowerShell 7:

```powershell
pwsh -NoProfile -File ./scripts/test.ps1
```

On Linux, run the following after starting the stack:

```sh
docker compose -f docker-compose.yml -f infrastructure/compose.test.yml build backend-test frontend-test
docker compose -f docker-compose.yml -f infrastructure/compose.test.yml run --rm --no-deps backend-test
docker compose -f docker-compose.yml -f infrastructure/compose.test.yml run --rm --no-deps frontend-test
sh scripts/smoke-test.sh
```

The Linux smoke script uses curl and Python 3. Stop the local stack with `docker compose down`. See [manual acceptance](docs/TESTING.md), [observed results](docs/DEVELOPMENT_STATUS.md) and [HTTP contracts](docs/API_CONTRACTS.md).

## Repository

| Directory | Contents |
|---|---|
| frontend | React, TypeScript, Vite, Tailwind, live status view and component tests |
| backend | FastAPI packages, settings, async SQLAlchemy and Redis clients, Alembic migrations and tests |
| infrastructure | Nginx configuration and Compose test overlay |
| scripts | Windows regression runner and cross-platform smoke checks |
| demo-data | Reserved for explicitly labeled fixtures |
| docs | Product requirements, architecture, decisions, provider evidence and phase reports |

## Location during a call

Open **Start a Call** and use **Location** to review a spoken place, enter a public place or PIN code, share approximate browser GPS, or change the straight-line radius. If you saved a locality for the tab with consent, **Use saved locality** copies it into the call. Use the name without a map match when lookup is unavailable.

Map matching uses a Nominatim-compatible instance selected by `NOMINATIM_URL` and identified by `OSM_USER_AGENT`. Both settings are blank by default. The developer can configure a self-hosted or otherwise permitted endpoint. The public OSMF service requires a deliberate opt-in by the operator. Its limit applies across all app traffic. Use one shared Redis for the app, identify it, display attribution, cache repeated requests, and send only user-triggered public-place queries. Autocomplete, bulk or systematic lookups and personal or confidential data are excluded. A configuration change can switch endpoints. [Nominatim public usage policy](https://operations.osmfoundation.org/policies/nominatim/)

## Current weather in voice and text chat

For an eligible noncommercial demo, set `OPEN_METEO_ENABLED=true` and the server-side `GROQ_API_KEY` in .env. Run `docker compose up -d --build --wait`. In **Location**, confirm a map match or share approximate GPS. Ask “What is the current temperature here?” Vaani can report current modelled temperature and precipitation for the confirmed area. Expand **Sources** for the data link, valid time, retrieval time and attribution. General web queries, forecasts and live business details have no enabled provider in this release. [Open-Meteo terms](https://open-meteo.com/en/terms)

## Nearby businesses

In **Text chat** or **Start a Call**, describe the problem, for example “My bicycle has a puncture. Where can I get it fixed?” Confirm a public place in Location or choose **Use my location**. Vaani searches mapped businesses within your selected radius and shows up to three matches with OpenStreetMap sources. Ask for more options, refer to the second business, or change your budget or location. Coverage depends on local map contributions. A business can appear without registering with Vaani.

Low-volume local Compose uses the public Overpass interpreter. Set `OVERPASS_URL=` in the root `.env` and recreate the backend to disable it. An operator-managed compatible instance can be configured for a larger deployment.

## Optional browser preferences

Open **Privacy → Review browser preferences**, choose the fields to keep, tick the consent box and choose **Confirm and save**. Vaani can greet you by name, use your language for a new call, offer your topics in text chat and offer **Use saved locality** in Location. A guest can start any basic call without saving anything.

In a call, say “Remember my preferred language is Hindi” or “Save Chennai as my preferred locality” to open the same review form. “What do you remember about me?” reads the saved choices. “Remove that preference”, “Disable personalization” and “Delete my profile” also require review. Anyone using the same unlocked browser profile can access its preferences. Use HTTPS for deployments, or the documented localhost Compose setup. Preview preferences remain a separate tab-only simulator.

## Connecting

On a live business card with a sourced international number, choose **Use phone dialler** or **Copy number**. Review the name, method and destination, then confirm. Opening the system dialler starts a separate handoff. You control whether to dial.

For a private browser audio test, choose **Switch to controlled test receiver** from a call or chat. This ends the AI session. Confirm, open the receiver link in a second browser session on the same machine, join, accept and allow both microphones. Use headphones and **Disconnect** when finished. No API key or carrier account is needed. [Test procedure](docs/TESTING.md)

## Optional Wispr Flow dictation

Open **Text chat → Dictate with Wispr Flow**. Review the inserted draft and choose Send. [Setup and demonstration](docs/WISPR.md).

## Telephone access

This deployment has no Vaani telephone number. Browser voice, text chat, reviewed device dialler handoff and the private WebRTC receiver remain independently available. GET /api/v1/telephony/status reports the carrier capabilities. Carrier environment placeholders cannot activate calling. See [provider access findings](docs/PROVIDER_MATRIX.md).

## Indian cellular trial

Optional Exotel Voicebot ingress is available for a controlled diagnostic. Cellular acceptance is pending. Start with the [Windows setup and staged call checks](docs/EXOTEL_LIVE_TEST.md).
