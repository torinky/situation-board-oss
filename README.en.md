# SituationBoard

[日本語](README.md) | English

[![CI](https://github.com/torinky/situation-board-oss/actions/workflows/ci.yml/badge.svg)](https://github.com/torinky/situation-board-oss/actions/workflows/ci.yml)
[![OpenSSF Scorecard](https://api.securityscorecards.dev/projects/github.com/torinky/situation-board-oss/badge)](https://securityscorecards.dev/viewer/?uri=github.com/torinky/situation-board-oss)

Quality and security checks are described in [docs/reference/assurance.md](docs/reference/assurance.md).

A personal situation dashboard for air-gapped Windows clients.
It indexes mail locally and uses AI for classification, splitting, and summaries.
The work list brings together Outlook To Do, Redmine and GitLab. You can also use it for personal tasks without a ticket service.
External systems remain the source of truth for tickets; SituationBoard stays a personal entry point and workbench.

- [Version 0.1.93](docs/releases/v0.1.93.md). If the board fails to reopen after an update or you are upgrading from 0.1.85 or earlier, close the board and run `setup.cmd` from the new ZIP once.
- Target: air-gapped Windows clients (standard user, Office Classic, no Copilot).
- Primary user: a technical project manager who reviews several projects in five minutes each morning. The trial covers P1 to P3.
- Non-goals include a general AI agent, a chat UI, local ticket numbers and a resident service.

## Mockup

[![Sorting mail and opening a new ticket screen](assets/mock/ticket-integration.png)](https://torinky.github.io/situation-board-oss/mock/index.html)

Open the [live mockup](https://torinky.github.io/situation-board-oss/mock/index.html) to try sorting mail and opening the new-ticket screen for Redmine or GitLab with anonymous sample data.

## Status

| Area | Items |
|---|---|
| Implemented | Anonymous fixtures; Outlook COM in a separate process; three-way classification; daily and weekly summaries; split candidates; full-text search with sorting; free time against estimated effort; one-screen UI; settings; folder-scope selection; archive search outside the display window; logs; startup token; CI on Linux, macOS, and Windows; public-scope checks; distribution and manual update |
| Work and integrations | Outlook flags, multiple Redmine and GitLab projects, reviewed comments from email replies and user-initiated updates |
| Design only | SQLite migration and semantic search |
| Unverified | COM body reading and Object Model Guard on a Windows machine; JSON stability with a real AI model; a real MCP server; shared folders; completion time for full-folder archiving; folder list loading with many folders |

Development tests use anonymous examples. Follow the [verification guide](docs/guides/airgap-verification.md) for checks on an air-gapped device.
Anything that can only be checked on a Windows machine is listed as unverified.

## Why

Air-gapped offices do not have Copilot.
Mail, Redmine, and GitLab sit in separate windows, and the user has to work out what changed since last time.
SituationBoard takes over that comparison and sorting with AI.

The MVP does not build the whole workflow.
It reads mail and the calendar and shows the following on one screen.

1. Three-way mail classification and counterpart type. Filter from the bars at the top.
2. Today's three moves, project bundles, and a three-line weekly report. Rules still produce them when AI is unavailable.
3. Mark each mail card as done, partner, or spam. The screen changes on the spot.
4. Cards show the latest direction as `TO` / `FROM`; project names appear only in the detail view.
5. Done is per mail. Other mail in the same project remains.
6. Done projects and spam are hidden with their related threads and can be restored from a collapsible tray.
7. Spam is excluded from AI, split candidates, counts, and summaries.
8. Spammers are learned, and the UI shows the new spam count and a way to restore them.
9. Individual senders can be marked as partners. Several companies can be registered initially.
10. A daily summary and a weekly summary of seven days. AI summaries remain when the display range changes.
11. A 30-day mail cache.
12. Split candidates for chain mail. Action items are shown as text; topics and excerpts are collapsed.
13. Mark the whole thread of a split candidate as done.
14. Sources, AI progress, and environment status.
15. Search across mail, summaries, split candidates, calendar, and the done / hidden tray. Sort by relevance, newest, or due date.

The implementation was built through an anonymous mock-up and a zero-development trial.

It shows how AI sees the user's work first. From there the project moves on to ticket links, reply drafts, and tracking.
Schedule comparison is implemented through free time against estimated effort.

## Getting started

On a Linux development machine, it runs with anonymous data.

```bash
PYTHONPATH=src python3 -m situation_board doctor
PYTHONPATH=src python3 -m situation_board serve --no-browser
PYTHONPATH=src python3 -m situation_board logs --bundle
```

Two distribution zips exist: a standalone build that bundles Python, and a client-setup build that uses the shared Python.
Build them on a Windows machine outside the air gap, and carry only the finished zips inside.
Both are installed from `setup.cmd` in the extracted folder. Administrator rights are not required.

On a Windows build machine, use `scripts\build.cmd`.
With no arguments it builds both the client-setup and standalone zips, and finds the runtime Python in this order: `EDGEAI_HOME`, `%LOCALAPPDATA%\EdgeAI`, then the build machine's Python.
When it uses the build machine's Python, it copies that tree into `build\runtime-src` and installs pywin32 only there.
Add `-Profile standalone` or `-Profile client-setup` when only one is needed.

```bat
scripts\build.cmd
scripts\build.cmd -ClientSetupZip C:\path\to\client-setup.zip
scripts\build.cmd -Profile standalone
```

On Linux / macOS, tests run, but the runtime needs the client-setup zip.

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
python3 scripts/build_runtime.py \
  --client-setup-zip /path/to/client-setup.zip \
  --out build/runtime
python3 scripts/package.py --version <version> --profile all
```

```bat
setup.cmd
%LOCALAPPDATA%\SituationBoard\launcher.cmd
```

Use the `client-setup` build when the shared client-setup is installed, and the `standalone` build when it is not.
Both share the Python under `%LOCALAPPDATA%\EdgeAI\bin\python`.
Installing standalone first and client-setup later does not duplicate Python.
The screen and operation are the same after setup.

For trial setup, read [docs/guides/trial-setup.md](docs/guides/trial-setup.md) first.
For a short feature tour, read [docs/guides/features.md](docs/guides/features.md).

The implemented scope, environment checks, MCP / COM, and unverified items are in [docs/reference/implementation.md](docs/reference/implementation.md).
Distribution is documented in [docs/guides/release.md](docs/guides/release.md).
Carrying the package into an air-gapped site and accepting it there is documented in [docs/guides/airgap-deploy.md](docs/guides/airgap-deploy.md).

On first start, it creates a take-home log zip under `%LOCALAPPDATA%\SituationBoard\logs\bundles\` and prints the path on screen.
When started with a console, it also prints the path there.
The zip contains only results, environment checks, usage counts, and failure reasons. It does not contain mail subjects, bodies, recipients, or `view.json`.
See [docs/guides/logging.md](docs/guides/logging.md) for details.

## Invariants

1. Integrations are read-only by default. With explicit permissions, users can sync Outlook flags and post a reviewed comment on an existing issue.
2. The work layer is local and writable. It holds only classifications, summaries, work items, and drafts.
3. Ticket numbers come from external systems only. No local numbers such as `SB-` are issued.
4. AI only classifies, proposes splits, summarizes, annotates, and drafts. Fetching, saving, ranking, sending, and external updates are done by deterministic code and people.
5. The original location can be opened directly. Mail opens the matching Outlook item; tickets open the external URL.
6. Missing values are `—`. Stale values carry `as of`. Nothing is filled in by guesswork.
7. Company-specific values do not go into the core. Settings are isolated under `site`.
8. There is no automatic sending, automatic external ticket creation, or automatic calendar change.

## Documentation

The documentation entry point is [docs/README.md](docs/README.md).
It holds the latest specifications, operations, user-facing descriptions, and the summary of design decisions.
Detailed decision history, plans, retrospectives, and research are kept private.

| Folder / document | Content |
|---|---|
| [docs/overview.md](docs/overview.md) | What is built, for whom, and why |
| [docs/design-decisions.md](docs/design-decisions.md) | Summary of design decisions |
| [docs/architecture.md](docs/architecture.md) | v0.1 structure, processes, and data flow |
| [docs/workflow.md](docs/workflow.md) | Flow from mail to external tickets, tracking, and schedule |
| [docs/reference/](docs/reference/) | Constraints, data model, display contract, settings, CLI, logs, external specifications |
| [docs/guides/](docs/guides/) | Setup, distribution, AI settings, logs, troubleshooting |

The documentation is currently written in Japanese.

## Reading order

1. Read [docs/overview.md](docs/overview.md) for what is built and what is not.
2. Read [docs/guides/getting-started.md](docs/guides/getting-started.md) for startup and the screen.
3. Read [docs/reference/constraints.md](docs/reference/constraints.md) for real-machine assumptions.
4. Read [docs/reference/ai.md](docs/reference/ai.md) and [docs/reference/sources/email.md](docs/reference/sources/email.md) for the first demo material.
5. Read [docs/workflow.md](docs/workflow.md) for the workflow after the demo.
6. Decide whether to continue or cut based on the trial. Record the summary in [docs/design-decisions.md](docs/design-decisions.md).
7. Read [docs/reference/implementation.md](docs/reference/implementation.md) for what works now and what must be checked on a real machine.
8. Read [docs/guides/logging.md](docs/guides/logging.md) for take-home logs and [docs/guides/ai-setup.md](docs/guides/ai-setup.md) for AI settings.
9. Reproduce distribution and installation with [docs/guides/airgap-deploy.md](docs/guides/airgap-deploy.md) and [docs/guides/release.md](docs/guides/release.md).
10. The summary of design decisions is in [docs/design-decisions.md](docs/design-decisions.md). Open questions are tracked in GitHub issues.

## AI harness

The AI harness is public so the code can be extended under the same rules.

- Start with [AGENTS.md](AGENTS.md) and [CLAUDE.md](CLAUDE.md).
- Settings, commands, skills, and subagents live in `.opencode/`, `.claude/`, and `.agents/`.
- External skills are pinned by source and commit in `skills-lock.json`.
- The harness is self-contained in the repository and does not depend on global settings.
- Company-specific values, secrets, and real data do not go into the harness either.

## Name

`SituationBoard` is a working name.
When deploying to a company, put the company name and settings under `site` and keep the core name unchanged.

## Contributing

- The change process and rules are in [CONTRIBUTING.md](CONTRIBUTING.md).
- Report vulnerabilities privately according to [SECURITY.md](SECURITY.md), not in a public issue.
- Participants follow [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
- Changes are recorded in [CHANGELOG.md](CHANGELOG.md).
- Third-party sources and licenses are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## License

Choose either Apache-2.0 or MIT ([LICENSE-APACHE](LICENSE-APACHE), [LICENSE-MIT](LICENSE-MIT)).
