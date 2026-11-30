# Wispr Flow in Vaani

## Demonstration

1. Start Docker Compose and open Text chat. Choose **Dictate with Wispr Flow** to focus the multiline message editor.
2. In a signed-in Flow client on a supported host, use your configured dictation shortcut or mobile keyboard. Dictate “What do you remember about me?” Review and correct the draft. In this mode Enter adds a newline. Choose **Send** to submit. This local profile command works without a Groq key.
3. For a live-search demo, configure Groq, confirm a mapped location, dictate “Find a nearby café”, and submit. Follow up with a change of radius. Expect fresh results or a provider availability message. Both turns use the same temporary chat session.
4. Try Hindi or Tamil with the matching language configured in Flow. Check the script and names before sending. Without a supported host client, type or paste instead. **Start a Call** independently captures audio for Groq Whisper.

## Configuration and privacy

The host Flow application handles speech under its own permissions, account allowance and retention settings. Vaani receives editable text. Submitted text follows the normal temporary chat lifecycle. Neither Docker nor judges using standard Vaani features require Flow. To reproduce host dictation itself, a tester needs a supported signed-in client and available dictation allowance. Pro is optional within the free plan limits. [Setup](https://docs.wisprflow.ai/articles/3152211871-setup-guide) · [Supported devices](https://docs.wisprflow.ai/articles/1036674442-Supported-devices-and-system-requirements) · [Pricing](https://wisprflow.ai/pricing) · [Privacy](https://wisprflow.ai/privacy)

WISPR_ENABLED defaults to true. WISPR_INTEGRATION_MODE accepts host_dictation or disabled. Either disable switch hides the guided editor option. STT_PROVIDER accepts groq, the only verified Vaani server recognizer. Unsupported provider names fail configuration validation. WISPR_API_KEY is inapplicable. GET /api/v1/input-options exposes the configured mode and server recognizer. It makes no claim about software installed on the browser device.

## Event evidence, checked 29 November 2026

Scaler describes building by voice using Wispr Flow and restricts entry to eligible participants aged 18 or older. Its public dashboard describes participant Flow sign-in and lists a Docker-template codebase, live deployment, public walkthrough and theme deck. The dashboard also identifies prototype content. Evidence of development by voice, participant verification, the issued problem and template, and the submission artifacts remain separate from runtime compatibility. Hackathon compliance and judge-specific entitlements are unverified. [Event FAQ](https://hackos.scaler.com/wispr/) · [Organizer dashboard](https://hackos.scaler.com/wispr/dashboard.html)

Reviewed official developer material describes host dictation. It does not establish a raw-audio transcription API entitlement for a Pro subscriber. No SDK or credential is required by this integration. [Wispr developer offering](https://wisprflow.ai/developers)
