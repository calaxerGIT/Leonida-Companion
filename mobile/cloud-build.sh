#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
cp -R ../app src/leonida/
python -m pip install briefcase
briefcase create iOS --no-input
briefcase build iOS --no-input
proj="$(find build -name Leonida.xcodeproj -print -quit)"
xcodebuild -project "$proj" -scheme Leonida -configuration Debug -sdk iphoneos -destination 'generic/platform=iOS' -derivedDataPath "$PWD/device" CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO CODE_SIGN_IDENTITY=- EXPANDED_CODE_SIGN_IDENTITY=- build
mkdir -p Payload ../artifacts
ditto device/Build/Products/Debug-iphoneos/Leonida.app Payload/Leonida.app
test -n "$(find Payload -name pins.json -print -quit)"
ditto -c -k --keepParent Payload ../artifacts/Leonida-unsigned.ipa
unzip -tq ../artifacts/Leonida-unsigned.ipa
