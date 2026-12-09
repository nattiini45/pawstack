<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Done means the user's path on the shipped thing
Done is when the path a user takes works on what the user gets: the deployed service, the release build on a device, the real browser, the file in the format the owner opens. Tests, emulators, dry runs, debug views and judge scores are stand-ins: name the stand-in and what it cannot show. "Inconclusive" is not a pass. The live check is run by a thread that did not write the change.

Before calling it done, the author has looked too: new code has a caller outside its own tests; a screen was captured from the shipped surface and opened; a video, cutscene or document was played or opened end to end. A host that cannot see says so and hands the owner the build, never "looks right".

*Prevents: a change reported done on tests alone broke on the real build. The owner: "This should've been caught". Also: "The cutscene is just a bunch of static images", "I'd just wish you'd take screenshots and evaluate your work yourself more", and a fully tested module that nothing imported.*
