# Windows telephone acceptance guide

## Phase 13C

Use the [current operator guide](PHASE_13C.md) for the installed tunnel path, PIN tests, persistent phone preferences and controlled transfers. The original diagnostic workflow follows.

Run PowerShell 7 in C:\Projects\vaaniai. Start with the trial's recording setting off and note the starting balance. Stop at the first failed check. Keep PINs, numbers, credentials, audio and complete call logs out of reports.

1. **Offline startup.** Run the following. The web stack needs no external credentials to start.

   ~~~powershell
   docker compose up -d --build --wait
   pwsh -NoProfile -File ./scripts/smoke-test.ps1
   ~~~

2. **Local diagnostic.** Keep the following PowerShell window open. These process environment variables override any matching .env entries. Generate a demo-only secret and keep its value private. The container obtains it via Compose. All unlisted settings may retain their defaults.

   ~~~powershell
   $env:TELEPHONY_PROVIDER = 'exotel'
   $env:EXOTEL_MODE = 'diagnostic'
   $env:EXOTEL_WS_SECRET = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
   docker compose --profile telephone up -d --build --wait
   Get-Content -Raw scripts/simulate-exotel.py | docker compose exec -T telephone python -
   ~~~

   Expect a synthetic greeting sample count and no carrier traffic. To exercise a simulated response to speech, select EXOTEL_MODE=mock and recreate telephone. The automated WebSocket suite injects recognition, chat and synthesis fixtures. Restore diagnostic mode before the handset test.

3. **Temporary public WSS.** In a second terminal, install cloudflared if needed and run:

   ~~~powershell
   winget install --id Cloudflare.cloudflared --exact
   cloudflared tunnel --url http://127.0.0.1:8013
   ~~~

   Copy the generated hostname from its HTTPS trycloudflare.com URL into the first terminal. Only port 8013 serves the isolated ingress. Do not point the tunnel at ports 3000 or 8000. In the first terminal run:

   ~~~powershell
   $tunnelHost = Read-Host 'Generated hostname only, without https://'
   Get-Content -Raw scripts/simulate-exotel.py | docker compose exec -T telephone python - $tunnelHost
   ~~~

   Expect the same greeting check through WSS. A GET to /docs or /api/v1/profile on the tunnel should return 404. The hostname can change on restart. Protocol compatibility is documented; only an actual applet handshake verifies the carrier path. [Cloudflare Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/) · [WebSocket support](https://developers.cloudflare.com/network/websockets/)

4. **Configure the call flow.** In the first terminal build the URL locally and copy it directly to your clipboard:

   ~~~powershell
   Set-Clipboard -Value ("wss://vaani:" + $env:EXOTEL_WS_SECRET + "@" + $tunnelHost + "/ws/telephony/exotel?sample-rate=16000")
   ~~~

   In the Exotel flow editor add **Voicebot**, paste the static WSS URL, leave custom parameters empty, turn **Record** off and route both completion and failure to **Hangup**. Save the flow and assign it to the authorized trial number. Clear the clipboard after pasting. Do not add Connect, Transfer, an outbound REST step or a second recording applet. If the dashboard prompts for activation, a purchase or a plan change, stop and check the account entitlement and tariff first.

5. **One controlled incoming call.** With consent, dial the trial number from a regular telephone and enter the trial PIN only if prompted by Exotel. In another terminal run `docker compose logs -f telephone`. Expect generic session-start and audio-received events. On rejection record the exact Exotel error code/message after redacting identifiers. Check host, path, Basic header setup, entitlement and applet selection. Stop this test on rejection.
6. **Audible diagnostic gate.** Confirm the caller hears Vaani identify itself as an AI assistant delivering a test. Hang up. Verify the session-ended event, Exotel completion and balance. Only proceed to the following tests after this succeeds.
7. **Enable AI.** Set GROQ_API_KEY privately in the ignored project .env. In the first terminal set `$env:EXOTEL_MODE='ai'` and run `docker compose --profile telephone up -d --force-recreate telephone`. No Exotel REST credentials are required. EXOTEL_ACCOUNT_SID is optional for matching start events. TELEPHONY_NUMBER and EXOTEL_REGION are unused in this inbound path. TELEPHONY_TTS_PROVIDER defaults to espeak-ng.
8. **Recognition.** Call again and ask a short question. Check that a pause ends the utterance. A recognition failure should prompt another attempt.
9. **Generation.** Ask a question with a distinctive subject and check that the response addresses it.
10. **Playback.** Listen for an intelligible answer on the same cellular handset. Record observations and timing only.
11. **Context.** Ask a follow-up referring to the last subject. Verify context is retained only within this call.
12. **Languages.** Exercise English, Hindi, Tamil and Hinglish with a consenting speaker. Try “switch to Hindi”. Note script, pronunciation and response-language failures separately.
13. **Interruption.** Speak during a long answer. Time actual speech onset to audible stop and check that obsolete audio never resumes. Report observed network, phone and timing.
14. **Discovery.** Configure a permitted NOMINATIM_URL, identifying OSM_USER_AGENT and reachable OVERPASS_URL in .env, then recreate telephone. Ask for Nothing Phone 2a repairs near Kelambakkam under ₹5,000. Confirm the spoken place. Expect sourced options or an explicit limitation.
15. **Changes.** Interrupt, switch to Velachery and reduce the budget to ₹3,000. Confirm the new place. Check preservation of the device and service and rejection of old recommendations.
16. **Termination.** Hang up, check the end event and balance, and verify a fresh call starts without prior history. Stop the tunnel using Ctrl+C and stop the ingress with `docker compose stop telephone`. Remove the temporary flow assignment or replace its expired secret.
17. **Transfer.** Unavailable for this build. A controlled destination, confirmed entitlement, tariffs and explicit authorization for the second leg are outstanding. Skip a live transfer.
