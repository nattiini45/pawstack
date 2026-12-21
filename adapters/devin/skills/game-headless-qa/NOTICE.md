# Licence notice

Parts of `references/godot.md` (marked "Adapted from godogen" and "gai" in its header) are adapted from two projects and used under the MIT licences below:

- adapted from godogen, github.com/htdt/godogen at commit 07eaa1d11e82dc15bfdee1fcda994ec09cb6d965, file skills/engine-guide/godot-gdscript.md: the build gate order, the scene-builder traps and the timeout rule.
- adapted from gai, github.com/godot-fun/gai at commit 757f927dce53f4abe0a5cd9ef48da9505b691234, file .agents/skills/godot-warning-fix/SKILL.md: the leak-hunt procedure.

Both are rewritten in pawstack's words; no code is copied. `scripts/godot_gate.py` is pawstack's own code.

### godogen (MIT)

```
The MIT License

Copyright 2026 Alex Ermolov

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the “Software”), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED “AS IS”, WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```

### gai (MIT)

```
MIT License

Copyright (c) 2026 godot-fun

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Facts credited, nothing copied

These projects are named for facts about their own behaviour, read from their documentation and linked at the commit read on 2026-12-21; no text or code from them is copied:

- gdUnit4 (exit 103 when v6 runs headless): github.com/godot-gdunit-labs/gdUnit4 at 0cd4eb79228fb36f61200905fa4c02afc8cfee10 and github.com/godot-gdunit-labs/gdUnit4-action at 8e8dca499a36b1df25752efd0ae4134b0e419d2e (README; `version: latest` default; `wget` install with no checksum).
- godot_doctor (CLI run ends at `--quit-after` when the plugin never starts): github.com/codevogel/godot_doctor at 6ded179ae47098fe6bf0f31e83f05aeb94e93584 (addons/godot_doctor/README.md).
- gdstyle (rules set to error reported as warnings with exit 0, issue 29): github.com/atelico/gdstyle at e4cd50636ef59eb4a1053ef14cb23e94c1ad6880 (tests/fixtures/issue29/README.md).
- GDScript-formatter (the alternative linter): github.com/GDQuest/GDScript-formatter at fe9cfe47bcc0c1bfdad2b1695c67491b11340e2c.
