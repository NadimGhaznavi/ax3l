# Development guidance

Read and follow [Coding Guidelines](pages/coding-guidelines.md) before making
development changes in this repository. That document is the canonical guide
for Ax3l's development style, code organization, interfaces, data access,
prompt and conversation preservation, configuration validation, refactoring
practices, and changelog updates.

Apply these guidelines to new and modified code. Keep changes focused on the
requested task; existing code that predates the guidelines is not a reason to
expand the scope into an unrelated refactor.

## Project-local engineering

Follow [DevLog](.agents/skills/bmforge-dl/SKILL.md) automatically. Run
`dl start` from this checkout before every new or resumed task, including
discussion, read-only review and skill installation. Wait for success.
Use `/opt/prod/devlog/bin/dl` if `dl` is absent from `PATH`. Use DevLog
for authorized commits, merges and releases. Finish work without a commit
or merge with `dl close "$description"`.

Follow the [project scenarios](docs/up/README.md) and the pinned
[Unified Process](.agents/skills/bmforge-up-docs/SKILL.md) and
[project contract](.agents/skills/bmforge-project/SKILL.md).
Use [BMOps](.agents/skills/bmops/SKILL.md) for IT requests and
[checkpoint](.agents/skills/bmforge-checkpoint/SKILL.md) before release.
Use [GitHub Pages](.agents/skills/bmforge-github-pages/SKILL.md) for the
documentation site and [graphics](.agents/skills/bmforge-graphics/SKILL.md)
for static diagrams and artwork.
Verify offline with `python3 -B .agents/bmforge/manage.py verify --project .`.
The BMOps receipt is verified separately. BMForge stays development-only.
