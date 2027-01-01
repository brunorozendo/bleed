#!/usr/bin/env bash
# Exports a .bleed file's top-level frames as Compose, compiles them against the Compose version in
# lib/build.gradle.kts, draws each on the JVM (Robolectric, no device) and sets it beside Bleed's render.
# usage: ANDROID_HOME=<sdk with platform 36> JAVA17_HOME=<jdk 17> BLEED_CHROME=<chromium> run.sh <file.bleed>
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
: "${ANDROID_HOME:?set ANDROID_HOME to an Android SDK with platform 36}"
: "${JAVA17_HOME:?set JAVA17_HOME to a JDK 17}"
: "${BLEED_CHROME:?set BLEED_CHROME to a Chromium binary: Bleed draws real fonts only through a browser}"
[[ $# -eq 1 ]] || { echo "usage: run.sh <file.bleed>" >&2; exit 2; }
export BLEED_BIN="${BLEED_BIN:-$PWD/../../../target/blood-design}"
export BLEED_DIST="${BLEED_DIST:-$PWD/../../../dist}"   # the web build: scripts/build.sh writes it
printf 'sdk.dir=%s\n' "$ANDROID_HOME" > local.properties
python3 export.py "$1"
./gradlew --no-daemon -q -Dorg.gradle.java.home="$JAVA17_HOME" :lib:testDebugUnitTest
python3 compare.py
