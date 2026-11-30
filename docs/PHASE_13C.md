# Phase 13C operator guide · VaaniV

Vaani AI · One voice. Endless possibilities. The cellular demonstration is designed for callers with an ordinary handset, including people without smartphone internet access. Internet connectivity is required at the server. Start with [the website rehearsal](DEMO_MANUAL.md).

## Local rehearsal in PowerShell 7

Run these commands from C:\Projects\vaaniai. Keep the existing .env. The documented procedure uses process-only overrides and never displays the shared secret. Keep the first shell open.

~~~powershell
docker compose up -d --build --wait
pwsh -NoProfile -File ./scripts/smoke-test.ps1
Invoke-RestMethod http://localhost:8000/api/v1/readiness
$env:TELEPHONY_PROVIDER='exotel'
$env:EXOTEL_MODE='diagnostic'
$env:EXOTEL_WS_SECRET=[Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
docker compose --profile telephone up -d --build --wait
docker compose --profile telephone ps telephone
Get-Content -Raw scripts/simulate-exotel.py | docker compose exec -T telephone python -
~~~

Expect a healthy listener bound to 127.0.0.1:8013 and nonzero audio sample count. This validates local framing, authentication and greeting generation. Start the installed tunnel in a second PowerShell window only when ready for public testing:

~~~powershell
& 'C:\Program Files (x86)\cloudflared\cloudflared.exe' tunnel --url http://127.0.0.1:8013
~~~

In the first window enter the generated hostname without a scheme. Verify public WSS with the synthetic client before involving the carrier:

~~~powershell
$tunnelHost=Read-Host 'Generated hostname only'
Get-Content -Raw scripts/simulate-exotel.py | docker compose exec -T telephone python - $tunnelHost
Set-Clipboard ("wss://vaani:"+$env:EXOTEL_WS_SECRET+"@"+$tunnelHost+"/ws/telephony/exotel?sample-rate=16000")
~~~

## Exotel dashboard and live gates

1. Open App Bazaar, create or edit the test flow and add **Voicebot**. Select the static WebSocket URL, paste the clipboard contents, leave custom parameters empty and disable recording. Connect both completion and failure exits to **Hangup**. Clear the clipboard with `Set-Clipboard ''`.
2. Save the flow. Under ExoPhones / Virtual Numbers select the authorized trial ExoPhone and assign the flow as its incoming voice app. Check starting balance, tariff and streaming entitlement. Keep the tunnel on the isolated telephone service.
3. With authorized credit use, call from a registered account user's phone. Listen for the diagnostic greeting and hang up. Repeat from a consenting unregistered tester's handset and enter the trial PIN privately if prompted. Record which route, PIN behavior and termination actually occurred. Exotel documents a shared trial number and different PIN behavior for these callers. Check the number and PIN in your own dashboard. [Trial number guide](https://support.exotel.com/support/solutions/articles/134536-working-with-your-trial-number)
4. With the diagnostic verified, set `$env:EXOTEL_MODE='ai'` and run `docker compose --profile telephone up -d --force-recreate --wait telephone`. Ask a short question, interrupt a reply and switch to Hindi or Tamil. Check actual audibility on the handset. Test microphone denial, captions and a typed follow-up separately on localhost. Verify the configured Azure resource is F0 before using neural synthesis. For CPU-only speech set `$env:TELEPHONY_TTS_PROVIDER='espeak-ng'` before recreation.
5. Ask for Nothing Phone 2a screen repair in Kelambakkam below ₹5,000. Confirm the location. Ask for Velachery, confirm the new place, then change only the budget to ₹3,000. Check that service and device survive both edits and that “the second shop” uses the latest list. Check displayed sources, prices, distance, and unknown fields. Missing evidence is a valid result. Try current weather and a current web question separately. Demonstrate host Wispr in the website editor.
6. For telephone memory, configure a stable `PHONE_PROFILE_SECRET` privately in .env. Generate 32 random bytes as above and copy the hex value via Set-Clipboard directly into the file. Keep this value across restarts. Say “open my profile”, then enter eight private digits on the keypad. Press star to abandon entry. Say “remember my name is …”, “save Chennai as my preferred locality”, “remember my preferred language is Hindi”, or “save keyword Books”, then confirm each proposed update. Say “what do you remember about me”, “remove keyword Books”, “disable personalization” or “delete my profile”. Verify a wrong PIN and a second handset cannot retrieve the first profile. Hang up and call again; only approved fields survive. The trial routing PIN is separate. Missing stable secret or caller metadata leaves the caller in guest mode.
7. **Optional controlled transfer.** Obtain operator authorization for the chargeable second leg, approved KYC, dynamic URL access, a duration limit and a consenting destination. Include only controlled mobile numbers with verified public listings in `EXOTEL_TRANSFER_ALLOWLIST` (comma-separated E.164). Keep it empty otherwise. Recreate the telephone service. In App Bazaar edit the **successful** Voicebot exit to **Connect**. Under **Dial Whom** select **Dial phone number (or phone number returned by this URL)**. Use the plain-text number URL option. The full programmable Connect JSON configuration uses a different contract. Set the URL via the command below. Exotel must send HTTP Basic authorization and CallSid. Disable recording on Connect, disable retries, configure an account-supported short maximum leg duration, and route failure, busy/unanswered, empty destination and completion to Hangup or an explanatory greeting followed by Hangup. Keep Voicebot failure attached to Hangup. If authentication, KYC, leg limits or flow-transition support is unavailable, leave both Voicebot exits on Hangup. [Dynamic destination](https://support.exotel.com/support/solutions/articles/48286-dial-using-number-from-a-url) · [AgentStream flow](https://developer.exotel.com/docs/agentstream/connect-voice-ai-flow)
8. Ask “call the first shop”. Listen for the business name and last four digits. Decline first, then repeat and say yes. A confirmed match issues one short-lived route and closes the bot stream. Only Exotel and the receiving handset can establish whether anyone answered. Check the carrier's actual disposition, duration and balance. Test unavailable numbers and a stale list locally. Avoid repeated live attempts.
9. End each call, confirm the carrier leg has ended, start a fresh guest session and check it has no previous transcript. Stop the tunnel with Ctrl+C, run `docker compose stop telephone`, clear the clipboard and remove or disable the temporary applet assignment.

~~~powershell
Set-Clipboard ("https://vaani:"+$env:EXOTEL_WS_SECRET+"@"+$tunnelHost+"/telephony/exotel/destination")
~~~

If the receiver or public tunnel fails, check `docker compose logs --tail 20 telephone`, the current hostname, recording toggles, Basic authentication and authorized account SID. A successful local greeting cannot establish trial entitlement. Preserve the website demonstration as the fallback.

## Submission checks

Capture redacted evidence of the actual browser, Flow dictation, selected languages, handset call and receiver answer where available. Record time, failure branch, caller type and provider disposition. Omit URLs containing secrets, phone numbers, PINs and transcripts. Verify organizer submission rules separately. Review the [development status](DEVELOPMENT_STATUS.md) before making live claims.
