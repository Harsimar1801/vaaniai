# Vaani AI master specification

These are product requirements. See [development status](DEVELOPMENT_STATUS.md) for delivered functionality.

## PROJECT INFORMATION

Name: Vaani AI
Team: VaaniV
Tagline: One voice. Endless possibilities.
Hackathon: Scaler × Wispr Flow
Development budget: ₹0 target
Submission requirement: Docker Compose

## DEVELOPER MACHINE

Operating system: Windows
Processor: Intel Core i5 12th generation HX
RAM: 24 GB
GPU: NVIDIA RTX 4060

The submitted application must work on ordinary computers
without a dedicated GPU.

## PRODUCT VISION

Vaani AI is a multilingual voice-first information assistant,
intelligent search engine, local business discovery platform
and telephone operator.

The ultimate goal is to allow people to access information
and real-world services through a single telephone number,
without needing a smartphone, internet access on their phone,
application installation, registration or English proficiency.

The product must also provide a complete website-based
voice calling experience.

## CORE FEATURES

1. Guest usage without registration.
2. Natural multilingual conversations.
3. General information assistance.
4. Live information retrieval.
5. Local business discovery.
6. Multi-source business aggregation.
7. Intelligent business ranking.
8. Dynamic location management.
9. Real-time conversational interruptions.
10. Continuous context during a call.
11. Temporary conversation memory.
12. Minimal consented persistent user preferences.
13. Native phone dialler connections.
14. WebRTC transfers to controlled test receivers.
15. Optional conventional telephone calling.
16. Optional actual telephone call bridging.
17. Optional authorized AI outbound business enquiries.
18. Wispr Flow integration.
19. Responsive and accessible website.
20. Docker Compose deployment.

## TECHNOLOGY STACK

Frontend:
- React
- TypeScript
- Vite
- Tailwind CSS
- Framer Motion where appropriate

Backend:
- Python
- FastAPI
- WebSockets
- Pydantic
- SQLAlchemy
- Alembic

Runtime AI:
- Groq free-tier API
- Configurable Groq LLM
- GPT-OSS 20B as proposed default
- Optional verified Groq fallback model
- Groq Whisper Large V3 Turbo for speech recognition
- Wispr Flow Pro integration where officially supported

Audio:
- Browser AudioWorklet or equivalent
- Voice activity detection
- Configurable text-to-speech providers
- WebRTC

Storage:
- Redis for temporary conversation sessions
- PostgreSQL for minimal consented persistent profiles

Search:
- Modular provider architecture
- OpenStreetMap
- Overpass
- Nominatim
- Permitted general web search APIs
- Optional Google Places
- Optional authorized Justdial access
- Optional permitted Reddit retrieval
- Official business websites where permitted

Deployment:
- Docker Compose
- CPU-compatible containers

## NON-NEGOTIABLE RULES

1. Do not use Ollama as a mandatory dependency.
2. Do not require local LLM downloads.
3. Do not require CUDA or a dedicated GPU.
4. Do not introduce paid services without explicit approval.
5. Verify API availability, terms and free-tier limits.
6. Never expose API keys to the frontend.
7. Never commit secrets.
8. Never fabricate businesses, prices, ratings, contact details,
   reviews, availability or search results.
9. Never present simulated functionality as live functionality.
10. No mandatory user registration.
11. No mandatory business registration.
12. No mandatory business dashboard.
13. Every new call starts a fresh conversational session.
14. Delete temporary conversation data when the call ends.
15. Automatically expire abandoned sessions.
16. Do not persist audio recordings or conversation transcripts.
17. Persist only explicitly consented minimal preferences.
18. Support a maximum of twenty approved non-sensitive keywords.
19. Support English, Hindi, Hinglish and Tamil where tested.
20. Do not claim support for untested languages.
21. Support real-time user interruptions.
22. Prevent obsolete responses and search results from appearing.
23. Preserve existing requirements when the user changes
    individual constraints.
24. Mid-conversation location changes must invalidate old searches.
25. Business transfers require explicit user confirmation.
26. Conventional telephony is optional if suitable access is unavailable.
27. Wispr Flow Pro must not be assumed to include developer API access.
28. Do not use undocumented or unauthorized APIs.
29. Do not bypass CAPTCHAs or platform restrictions.
30. Every external integration must use modular provider interfaces.
31. Every phase must preserve previously working functionality.
32. Caller ID must not be treated as secure authentication.
33. External provider retention must be documented separately.
34. Never send unnecessary personal information to AI providers.
35. Clearly distinguish real PSTN transfers, WebRTC transfers
    and native dialler handoffs.
