# /theme2exsel-page-design — source of truth

`SKILL.md` and `BACKGROUND.md` in this folder are the versioned copies. The skill is
*installed* by placing them where Claude Code looks for skills:

    C:\Users\PC\.claude\skills\theme2exsel-page-design\

which is outside this repository and therefore not covered by its history. Copy both
files there after changing them, or the installed skill drifts from the committed one:

```powershell
$dst = "$env:USERPROFILE\.claude\skills\theme2exsel-page-design"
New-Item -ItemType Directory -Force $dst | Out-Null
Copy-Item SKILL.md, BACKGROUND.md $dst -Force
```

On another machine the same two files are all that is needed; everything they reference
(`theme2exsel_page.py`, `media360_internal.py`, `build_pdp_v2.py`, the allowlist, the
negative control) lives in the parent directory and comes with the repository.

`BACKGROUND.md` is the rev-5 run report kept verbatim — how the content gate reached its
current shape, including the four QA rounds a phrasing blocklist survived before it was
replaced. Read it before widening any gate.
