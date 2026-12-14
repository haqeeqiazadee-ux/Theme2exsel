# Donut access for YouSell operations

Agent: codex â€” 29 October 2026.

Donut extension management is free: https://donutbrowser.com/docs/extensions/ . Its page-control API returned HTTP 402 and requires a paid plan; do not bypass that restriction.

The official ChatGPT extension (Chrome Web Store ID hehggadaopoacecdllhhajmbjkdcmajg), version 1.26.1020.11845, was added through Donutâ€™s From link preview. The user explicitly approved enabling it in both profiles. Group `ChatGPT connection` contains that extension and is assigned to `US` and `UK & EU`; assignment success was verified in the UI. No cloud sync was enabled.

Activation is not yet verified. The US profile was stopped for a clean restart, and Donut requested its profile password. The user must enter the password directly. UK & EU remained running with its prior extension set; restart it only after US connection is proven. Preserve existing VPN/proxy settings and extensions.

The public Wayfern loader currently adds managed extensions using --load-extension; it does not add --disable-extensions-except. An existing Browsec VPN warning appeared for US. No VPN/proxy settings or warning preferences were changed.

After unlock and restart, inspect the browser inventory for each new connection. Verify Hostinger and admin@yousell.online webmail are accessible before claiming success. Email SPF/DKIM/DMARC correction and actual inbox/spam delivery checks remain pending. Never export cookies or log tokens, passwords or message authentication credentials.

## Imported extension identity

Donut strips the CRX container when importing a Web Store link. This extensionâ€™s original manifest lacks a key, so Donut generates a different per-profile identity. That is incompatible with native messaging hosts that authorise the official extension ID.

A compatibility archive was prepared from Googleâ€™s official CRX: the CRX3 proof whose public-key hash matches hehggadaopoacecdllhhajmbjkdcmajg was cryptographically verified over its signed header and ZIP payload. Its verified public key was added as the standard manifest key. All other manifest values (including permissions) and every other file were compared to the original and remained unchanged. No native-host allowlist or security setting was changed.

Donutâ€™s Edit extension â†’ Choose file accepted ChatGPT-Donut-official-identity.zip and confirmed Extension updated successfully, still associated with both profiles. Donut stores its own copy. Verification and SHA256 evidence: qa/yousell-donut-20261029/extension-identity-verification.json.

The first US restart restored its Hostinger and WordPress tabs. That first import did not connect. Loading the corrected identity requires another restart; US now awaits a direct user unlock again. UK & EU has not yet been restarted. Do not call the connection working until the browser inventory exposes and reads the intended profile tabs.

## Verified free Windows control

Agent: codex. US unlocked and restarted with the corrected official extension identity. The connection lists the saved Hostinger/WordPress tabs. Browser page-control still returns Donut’s paid automation restriction; do not use or bypass that API.

Ordinary native Windows input works for both US and UK & EU. The controller labels Wayfern windows as Chrome, causing ownership validation failures. Resolve the exact window owner executable using read-only OS process metadata, get the native window with its `process:<absolute executable>` identity, and preserve that identity on subsequent native calls. At verification the owner was `C:/Users/PC/AppData/Local/DonutBrowser/binaries/wayfern/155.0.8059.79/chrome.exe`; resolve it again after a version update. Activate the target immediately before screenshots and inspect the visible page before input. No cookies, browser storage, paid automation endpoint or native-host allowlist changes are needed.

US Hostinger DNS additions and duplicate-DMARC repair were completed using native Windows input. UK & EU remains assigned the extension but its running session has not reloaded it. Native control works there already. Its GoDaddy tab is awaiting verification for a different mailbox; admin@yousell.online Inbox placement remains unverified.

## Mailbox verification complete — agent: codex

User completed webmail sign-in. Native Windows control in UK & EU accessed admin@yousell.online Inbox and Spam. New authenticated report arrived directly in Inbox; original message shows DKIM/DMARC pass and exact attachment hash match. Previous login/Inbox blockers above are resolved. Evidence: qa/yousell-email-20261029/inbox-verification.json and inbox-report.jpg.
