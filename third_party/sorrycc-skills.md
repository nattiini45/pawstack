# sorrycc/skills (MIT)

Source: `github.com/sorrycc/skills`, commit `46dcafce7ec7a8a0ba3524a4647b370661a09465` (2026-12-19). The repository carries one MIT licence and no nested terms or art. Each adapted skill ships the full licence below as `NOTICE.md` beside its `SKILL.md` (Hark's `hark-skills.json` appends it to the skill's content), and every adapted file names the source in a header comment.

| pawstack files | Upstream | Adapted | Not taken |
|---|---|---|---|
| `skills/eval-blind` (SKILL.md, `references/runner-spec.md`, `scripts/eval_score.py`) | `skills/eval-skill` | Preregistered arms (control, change, leave-one-out, no-skill placebo, A/A), dev/held-out split, code graders first, blind judges from at least two model families, paired CI and pass^k, in pawstack wording; `run.sh` rewritten as a host-neutral runner spec; `score.py` modified (explicit UTF-8, exit 2 on missing inputs, no default judge) | `run.sh` itself (host-specific CLI calls and default judge models) |

Not adapted: `ambition`, `go-better` and `create-skill`.

### Licence text

```
MIT License

Copyright (c) 2026 sorrycc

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
