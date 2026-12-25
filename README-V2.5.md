# Leonida Companion V2.5 — Direct phone-to-PS5 developer build

**Status: implementation and desktop-hosted integration tests passed. Not an iPhone-installed or hardware-verified release yet.** This archive is source, not a signed IPA. The environment is Linux and has no Xcode, Apple signing identity, iPhone, or PS5. No live account/service data was used.

## What changed

- Existing V2.4 interface, save-reader, progress features, local file imports, desktop fallback, and assets retained.
- A native iOS shell (BeeWare Briefcase/Toga) hosts the same interface in WKWebView and embeds Python plus the independent pinned GarlicTransfer engine at **build time**. The phone opens local UDP/TCP connections itself. The private loopback HTTP interface is in the same phone process and isn't exposed on Wi-Fi. No PC, Python installation, Save Garage, or separate server is needed at runtime.
- Retains device-code GarlicSaves authorization and PPR session-key/decryption jobs. Keeps service credentials and results in app memory; never asks for a PSN password. Download only. Finishing a Data Transfer session may restart the PS5.
- For the initial iOS build, use manual IPv4 discovery (Check IP). Broadcast discovery on iOS requires Apple's separately granted multicast networking entitlement. The native app hides Scan Wi-Fi unless built with the approved entitlement. Desktop scan remains available.
- The native app requires an own-console PSN decimal account ID and GarlicSaves PPR and decryption access. Inner game-save decoding still depends on the format being supported in the existing reader. Do not assume a decrypted PS5 container is a parsed game save.

## One-time build (Mac required)

1. Install Xcode, accept its terms and install command-line tools; add your Apple ID in Xcode. Connect/pair your iPhone (iOS 17+), and enable Developer Mode. Use a current CPython version supported by Briefcase (3.13 recommended) installed on your Mac.
2. Extract this archive and enter its `mobile` folder.
3. Run:

```bash
./build-ios.sh
```

The script installs Briefcase in a private virtual environment, fetches and verifies the exact upstream engine, stages the local assets, creates/updates the Xcode project, builds, and prompts for a physical device and signing identity. If needed, set a unique bundle identifier in `pyproject.toml` for your own Apple signing team. Xcode setup and development signing may require interaction. The build requires Internet access to install build dependencies and iOS-compatible cryptography wheels.

Manual equivalent:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install briefcase
python prepare.py
briefcase create iOS
briefcase build iOS
briefcase run iOS -d
```

For a rebuild after source or requirements changes, use `briefcase update iOS -r` before building. If the wheel resolver reports no matching cryptography iOS wheel, select a compatible Briefcase/Python/wheel version using BeeWare's mobile wheel index; don't disable TLS or replace the cryptography with a mock. If the app fails to start, read Xcode/device logs. The exact final app signing, wheel combination, WKWebView behavior and iOS runtime are not verified here.

Private developer installation can be done using an Apple ID and Xcode. TestFlight or App Store distribution requires Apple's developer program and license/review compliance. A hosted browser cannot install this as a native application simply by opening the existing HTML file.

## Direct transfer on the phone

1. Launch the **installed** Leonida app, with the phone on the same Wi-Fi as your awake, signed-in PS5.
2. Go to Progress → Import → Save Tools → GarlicSaves and connect your own account. Open the official verification link and approve its displayed code, then return to Leonida.
3. Select PS5 Wi-Fi. In the PS5 Settings → Network → Connection Status → View Connection Status, find the console's IPv4 address. Enter it and select **Check IP**. Grant Leonida Local Network access when iOS prompts.
4. Enter your unsigned decimal owner PSN account ID, consent and pair. Follow the console's on-screen prompts.
5. Select a save entry and keep Leonida in the foreground; the initial transfer is read-only and limited to 64 MB per session.
6. Select the encrypted pair, explicitly consent to send it to GarlicSaves, and preview the decoded result. Apply only after reviewing the import preview. Finish or cancel the console transfer as appropriate.
7. Existing browser progress remains in that browser's local storage; export companion progress before moving to the native app and import the JSON in the app. The new app has a separate storage origin.

## Optional automatic discovery

Only after Apple approves `com.apple.developer.networking.multicast` for your app and the provisioning profile includes it, add the following within `[tool.briefcase.app.leonida.iOS.app]` in `mobile/pyproject.toml`:

```toml
entitlement."com.apple.developer.networking.multicast" = true
```

Then rebuild with `./build-ios.sh --broadcast`. Manual IPv4 is available without multicast/broadcast. IPv6 is not enabled in this initial phone build.

## Existing fallback

The `app/` web edition still works as before for local decoded saves. For desktop console transfers, see README-V2.4.md (run its setup and bridge on the computer). The browser edition intentionally does not simulate a direct PS5 connection.

## Verification in this workspace

- Retrieved upstream v0.4.31 using the environment's trusted certificate bundle; verified commit `862ce6740520e319e2414f4bd60d872024d9d35d`. Exact pinned Python modules imported successfully; the Linux cryptography version was 50.0.0.
- `python3 mobile/prepare.py --engine-source <verified-upstream-checkout>` staged the app and independent engine.
- `python3 tests/phone-transfer.test.py`: real upstream download-session orchestration with synthetic lower-level console events/metadata and test files; selected save filtering, ownership authorization, in-process cancellation/cleanup, signed-in service mock, decryption consent, native API token and loopback transport passed. No actual PS5 traffic or service call.
- Prior save reader, runtime logic, desktop bridge and transfer tests passed. Browser rendering and iOS compilation/device behavior were not exercised.
- On-device acceptance: verify iOS app install and local permissions; test actual private IPv4 probe; confirm PS5 model/firmware/owner and actual data transfer; check GarlicSaves device auth and PPR authorization; validate real save layout/decryption/decoded data; verify background/foreground and cancellation, stable localStorage, external links, result export, and whether iOS WebView file input behaves correctly.

## Upstream and licensing

GarlicTransfer v0.4.31, GNU GPL-3.0, is independently fetched at build time. This archive does not bundle its source. `mobile/prepare.py` verifies its commit and original source state, retains the complete license and a modification notice, and defers the unused psutil import in the pinned IPv4-only mobile path. The original upstream version's cryptography upper bound is relaxed for availability of newer iOS wheels; Linux cryptography 50 imported and the adapter tests passed, but a real encrypted session must be verified. This is a private development build; before distributing a binary, review GPL combined-work/source obligations, app asset rights and Apple's distribution terms. No license is asserted for the existing Leonida code or assets.

References:
- https://github.com/earthonion/GarlicTransfer/tree/862ce6740520e319e2414f4bd60d872024d9d35d
- https://garlicsaves.com/api/docs?lang=en
- https://briefcase.beeware.org/en/latest/how-to/code-signing/iOS/
- https://briefcase.beeware.org/en/latest/reference/platforms/iOS/xcode/
- https://developer.apple.com/documentation/technotes/tn3179-understanding-local-network-privacy
- https://developer.apple.com/documentation/technotes/tn3151-choosing-the-right-networking-api
