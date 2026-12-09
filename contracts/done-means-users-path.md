<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Done means the user's path on the shipped thing
Done is when the path a user takes works on what the user gets: the deployed service, the release build on a device, the real browser, the file in the format the owner opens. Tests, emulators, dry runs, debug views and judge scores are stand-ins: name the stand-in and what it cannot show. "Inconclusive" is not a pass. Run at least one unmocked end-to-end slice using real CLI/runtime defaults (real relative paths, real encoding/locale, real config — never only mocked paths or forced test flags) before calling a feature or pipeline wired. The live check is run by a thread that did not write the change.

*Prevents: a change reported done on tests alone broke on the real build. The owner: "This should've been caught".*
