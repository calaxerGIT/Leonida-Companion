#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python prepare.py
python -m pip install briefcase
briefcase create iOS --no-input -vv
briefcase build iOS --no-input
proj="$(find build -name Leonida.xcodeproj -print -quit)"
xcodebuild -project "$proj" -scheme Leonida -configuration Debug -sdk iphoneos -destination 'generic/platform=iOS' -derivedDataPath "$PWD/device" CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO CODE_SIGN_IDENTITY=- EXPANDED_CODE_SIGN_IDENTITY=- build
mkdir -p Payload ../artifacts
ditto device/Build/Products/Debug-iphoneos/Leonida.app Payload/Leonida.app
test -n "$(find Payload -name pins.json -print -quit)"
test -n "$(find Payload -name dt_backend.py -print -quit)"
test -n "$(find Payload -path "*cryptography*" -name "*.py" -print -quit)"
plutil -extract NSLocalNetworkUsageDescription raw Payload/Leonida.app/Info.plist
echo "PS5 engine, cryptography and local network permission are inside the app."
ditto -c -k --keepParent Payload ../artifacts/Leonida-unsigned.ipa
unzip -tq ../artifacts/Leonida-unsigned.ipa
