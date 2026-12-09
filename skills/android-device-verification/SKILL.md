---
name: android-device-verification
description: "Load before Android builds, emulator/device QA, release verification, performance work or native crash triage."
---

# Android device verification

1. Name the stand-in: emulator, debug build, physical device or release build. Done requires the user's real path on the shipped artifact; tests and emulators alone cannot prove it.
2. Record source SHA, version name/code, package id, ABI list, signature fingerprint, artifact hash and dev/release status. Prove the installed artifact is the intended one; never film a dev launcher and call it the app. Check store/runtime compatibility warnings such as 16 KB page alignment where relevant.
3. Use a dedicated AVD and record its name and serial. Device selectors often want the AVD name, not `emulator-<port>`. Never reuse or kill another task's emulator without approval.
4. Record device/API, permissions, install result and the exact user action tested. Run fresh-install, upgrade, restore/import, primary flow, offline/airplane mode and data-preservation checks; separate install-only from launch/smoke. Keep logcat and, for native crashes, the tombstone/crash dump.
5. Reproduce a native crash before changing code. Isolate the screen/library and compare a known-good build; do not dismiss a repeatable SIGABRT as an emulator quirk without evidence.
6. Measure performance before and after on the same device/build. Less RAM, more RAM or a newer emulator is not automatically faster; keep the change only when the user path improves.
7. For capture, record display size/density, locale, animation scale, touch setting and clock mode. Normalize variable-frame-rate recordings to constant frame rate before timing, and restore owner settings afterwards.
8. Always shut the emulator down after use. Read `adb devices` back so no idle VM is left owning RAM or the adb port.
9. Re-test after any rebuild; a prior device verdict expires when the artifact changes.

**Prevents:** idle emulators, wrong-device selectors, release/debug mismatches, unproven performance claims and native crashes shipped as "emulator issues".

**Reply:** artifact/device, actions tested, logs/crash evidence, performance delta, emulator shutdown read-back, unverified user paths.
