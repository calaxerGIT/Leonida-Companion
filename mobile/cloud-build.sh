#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python prepare.py
python -m pip install briefcase
briefcase create iOS --no-input -vv
# Briefcase names the app <bundle>.<app>; the registered App ID is com.leonidacompanion.app.
BUNDLE_ID="com.leonidacompanion.app"
grep -rl "com.leonidacompanion.leonida" build | while read -r f; do sed -i '' "s/com\.leonidacompanion\.leonida/$BUNDLE_ID/g" "$f"; done
grep -rq "$BUNDLE_ID" build
briefcase build iOS --no-input
proj="$(find build -name Leonida.xcodeproj -print -quit)"
xcodebuild -project "$proj" -scheme Leonida -configuration Debug -sdk iphoneos -destination 'generic/platform=iOS' -derivedDataPath "$PWD/device" CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO CODE_SIGN_IDENTITY=- EXPANDED_CODE_SIGN_IDENTITY=- build
mkdir -p Payload ../artifacts
ditto device/Build/Products/Debug-iphoneos/Leonida.app Payload/Leonida.app
test -n "$(find Payload -name pins.json -print -quit)"
test -n "$(find Payload -name dt_backend.py -print -quit)"
test -n "$(find Payload -path "*cryptography*" -name "*.py" -print -quit)"
plutil -extract NSLocalNetworkUsageDescription raw Payload/Leonida.app/Info.plist
test "$(plutil -extract CFBundleIdentifier raw Payload/Leonida.app/Info.plist)" = "$BUNDLE_ID"
echo "Bundle ID: $BUNDLE_ID"
echo "PS5 engine, cryptography and local network permission are inside the app."
ditto -c -k --keepParent Payload ../artifacts/Leonida-unsigned.ipa
unzip -tq ../artifacts/Leonida-unsigned.ipa
