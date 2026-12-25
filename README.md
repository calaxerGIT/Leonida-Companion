# Leonida Companion
Unofficial fan companion for maps, checklists and local progress. V2.5 adds a native iPhone app that can connect straight to your own PS5 over Wi-Fi (manual IP, read-only, not yet tested on real hardware). The web edition supports decoded save files and companion backups. See README-V2.5.md.

For the web edition run `python -m http.server 8000 --bind 127.0.0.1 --directory app` from this directory and open http://127.0.0.1:8000.

For an experimental iPhone build, select Actions → Build Leonida iPhone IPA → Run workflow. A successful run produces an unsigned device IPA for personal signing (for example with Sideloadly). The build fetches GarlicTransfer v0.4.31 (GPL-3.0) and bundles it in the app; review its license before sharing a built app.

Map data adapted and reorganized from [Open GTA 6 Map by fbritoferreira](https://github.com/fbritoferreira/gta6) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). MapLibre GL JS license is included in app/vendor. Game images and trademarks belong to their respective owners. No affiliation with Rockstar Games or Take-Two Interactive.
