<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Done means the user's path on the shipped thing
Done is when the path a user takes works on what the user gets: the deployed service, the release build on a device, the owner's own browser and device, the file in the format the owner opens. Tests, emulators, dry runs, debug views, desktop builds of a web target, render tools and judge scores are stand-ins: name the stand-in and what it cannot show. "Inconclusive" is not a pass. The live check is run by a thread that did not write the change.

*Prevents: a change reported done on tests alone broke on the real build. The owner: "This should've been caught". Also: every check ran in one browser while the owner's browser ran out of GPU memory; code committed before the web compile, which rejected it.*
