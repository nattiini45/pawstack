<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Done means the user's path on the shipped thing
Done is when the path a user takes works on what the user gets: the deployed service, the release build on a device, the real browser, the file in the format the owner opens. Match the user's device and form factor (a tablet emulator is not a phone). Tests, emulators, dry runs, debug views and judge scores are stand-ins: name the stand-in and what it cannot show. "Inconclusive" is not a pass. The live check is run by a thread that did not write the change.

*Prevents: a change reported done on tests alone broke on the real build (the owner: "This should've been caught"), and mobile UI defects slipped past a tablet-only emulator check (the owner: "And why did you check on a tablet emulator and not a phone?").*
