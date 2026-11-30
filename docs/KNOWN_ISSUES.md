# Known issues and evidence needed

## Handset speech and progress

The last handset trace captured stage timings and a sequence validation failure. Original audio and words are unavailable. Synthetic telephone audio reproduced Whisper splitting locality names into ordinary words and Groq treating a place-only reply as unclear or a topic change. The map candidate still requires spoken confirmation. Handset accents, noise and audibility require manual validation. Provider availability and the operator’s absolute call-duration limit still apply.

## Phase 13C

Check Voicebot entitlement, caller PIN behavior, dynamic Connect authentication, second-leg duration and tariff in the account. Phone profile and forwarding command phrases currently use English. Website and phone identities are independent. Lost phone PINs have no recovery workflow. Web excerpts retain the source language. Web-only candidate admission requires an exact mapped name, and published branch-specific evidence can be sparse. The regional Azure catalogue confirms voice availability; handset pronunciation and synthesis still require live testing.

| Open question | How to resolve |
|---|---|
| Live context classification | The opt-in Groq test exercises the classifier and streaming generation when enabled. Validate multilingual decisions and representative follow-ups with a configured account. Compaction retains structured constraints and short excerpts, so older conversational details can be lost. |
| Device speech quality | Microphone gain, background noise, echo cancellation and local voice availability vary by browser and device. Complete the Phase 5 microphone test for each claimed language. |
| Live search and transfer | Weather and OSM business lookup require live provider availability. Review source coverage for the demonstration locality. Carrier bridging remains disabled. |
| Spoken language quality and installed voices | Test English, Hindi, Hinglish and Tamil end to end on named devices before claiming support. |
| Judge environment and event conditions | Public rules require entrants aged 18+ and a live demo link through 2 December. Team registration, exact Round 2 problem fit, official template and judge environment remain unverified. |
| Indian phone number, KYC and costs | Obtain written provider eligibility, inventory and tariff for the intended deployment before enabling a carrier. |
| Minimum CPU and memory | Benchmark the completed Compose stack on a CPU-only machine. |
| Account limits and external retention | Record enabled endpoints and effective settings at integration time. |

## Interruption verification

SpeechSynthesis supplies device-dependent boundary events and cancellation behavior. Loopback audio and mocked synthesis exercise the software path. Physical speaker echo, soft speakers over loud playback, remote processing latency and hardware stop latency require device testing. Future live search adapters must use the generation ownership guard before publishing results.

## Location provider coverage

Locality, institution, landmark and PIN coverage depend on the selected Nominatim instance and its map data. Live provider coverage remains unverified. GPS accuracy depends on the browser and device. Travel distance requires a future routing provider.

## Phase 8 coverage

Weather coverage is limited to current temperature and precipitation at a confirmed point. A label-only location requires a map match or browser GPS. Live provider performance, credentialed intent selection and spoken answers require deployment acceptance. General web search entitlement remains unconfirmed.

## Phase 9 coverage

Mapped names and service tags can be incomplete or outdated. Phone, computer, bicycle and car repair, cafés, pharmacies, bakeries, plumbers and electricians are supported. A category match does not establish expertise with a particular model. Public opening-hours expressions are displayed as published. Current availability, ratings and repair quotes generally remain unknown. Candidate limits can omit a nearer business in dense areas. Business reply templates currently use English. Unavailable map service is reported in chat and the result panel.

## Phase 10 scope

The supported English memory phrases use deterministic matching. Changes require browser confirmation, including during voice calls. A browser cookie does not distinguish people sharing the same browser. Removing the credential before deleting a profile loses self-service access. Telephone metadata verification has an adapter contract only. No carrier or subscriber challenge service is configured.

## Connection reachability

WebRTC uses local ICE candidates. STUN can discover a public-facing address; restrictive NATs and firewalls can still require a TURN media relay. Neither service is configured. The single-worker room registry resets on restart. Localhost supports same-machine testing; other devices need a trusted HTTPS origin, allowed WebSocket origin and a reachable frontend. The Compose port binds to loopback by default. Phone links depend on a device handler and clipboard writes depend on browser permissions. [WebRTC TURN guidance](https://webrtc.org/getting-started/turn-server) · [Microphone secure-context requirements](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia)

## Phase 13 acceptance

An actual incoming PSTN conversation and bridge could not be demonstrated. Account authorization, a provisioned number, controlled destination, media/bridge entitlements and an operational telephone TTS path are absent. No tariff or payment was approved. The synthetic tests do not establish carrier compatibility.

## Phase 13A acceptance

Exotel entitlement, public WSS, physical playback, multilingual intelligibility and barge-in timing await operator testing. The applet must lead to Hangup on success and failure. Trial rates and bridge permissions are unverified. Persistent phone profiles require independent subscriber verification.
