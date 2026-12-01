<div align="center">

# scele-cli

**Check your deadlines before they check you.**

`scele` is a command-line client for [SCELE](https://scele.cs.ui.ac.id), the Moodle of Fakultas Ilmu Komputer, Universitas Indonesia.
Courses, forums, grades and assignments, from your terminal, your browser or your AI agent.
Official web-service API. No scraping, no stored password, JSON everywhere.

[![License: MIT](https://img.shields.io/badge/license-MIT-6ee7b7.svg)](LICENSE.md)
[![Latest release](https://img.shields.io/github/v/release/andrew4opensource/scele-cli?color=f2b705)](https://github.com/andrew4opensource/scele-cli/releases)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab.svg)
![macOS | Linux | Windows](https://img.shields.io/badge/platform-macOS%20%7C%20Linux%20%7C%20Windows-lightgrey.svg)

[Documentation](https://scele.andrewaryo.com) · [Releases](https://github.com/andrew4opensource/scele-cli/releases) · [Agent Skill](SKILLS.md)

![scele web UI home](docs/screenshots/home.jpg)

<sub>Screenshots show the web UI (beta) with made-up demo data.</sub>

</div>

## Why

Deadlines, announcements, slides and grades are spread across every course page on SCELE. Seeing what is due this week means opening them one by one, and nothing there is easy to script.

`scele` asks SCELE for all of it through the same web-service API the Moodle mobile app uses. One command gives you today's briefing, another mirrors every course file to a folder, and every answer is JSON that a script or an AI agent can read.

## Features

- **Daily briefing**: `scele today` lists deadlines, unsubmitted work and unread notifications. `scele since 2d` lists what changed.
- **All your courses**: outlines, people, quizzes, search, and a weighted running grade with the score you still need for a target.
- **Forums**: browse, read nested threads, post and reply.
- **Assignments**: instructions, attachments, submission status, and submitting text or files with a dry run first.
- **Files**: download one resource, or `scele sync` every course and fetch only what is new or changed.
- **Calendar export**: write an `.ics` file for Google or Apple Calendar.
- **Watch for changes**: re-run any command on an interval, get a diff, and push it to Discord, Telegram, ntfy, your desktop or a webhook.
- **Web UI (beta, coming in v0.4.0)**: `scele ui` opens a local interface in your browser.
- **Made for agents**: a built-in MCP server, an Agent Skill, and a `scele schema` manifest.
- **Comfortable to type**: course aliases, name matching, multiple accounts, shell completion, and a TUI.
- **Scriptable output**: a table in the terminal, JSON when piped, plus YAML and Markdown.

| Course page | Deadlines |
|---|---|
| ![Course page](docs/screenshots/course.jpg) | ![Deadlines](docs/screenshots/deadlines.jpg) |

## How it works

```
┌──────────────────────────┐              ┌──────────────┐              ┌───────────────────┐
│ you · scripts · watches  │ ───────────► │              │              │                   │
│ AI agents (MCP / skill)  │ ───────────► │  scele CLI   │ ◄──────────► │ scele.cs.ui.ac.id │
│ web UI on 127.0.0.1      │ ───────────► │   (Python)   │  Moodle WS   │                   │
└──────────────────────────┘              └──────────────┘     API      └───────────────────┘
                                                 ▼
                                    ~/.config/scele/token.json
```

`scele login` sends your username and password to SCELE's `/login/token.php`, checks the token it gets back, and saves **only that token**. Every command after that calls `/webservice/rest/server.php`. The functions behind each command are listed in [ENDPOINTS.md](ENDPOINTS.md).

## Install

**Prebuilt binary, no Python needed (recommended).**

Linux and macOS:

```bash
curl -fsSL https://raw.githubusercontent.com/Andrew4Coding/scele-cli/main/install-bin.sh | sh
```

Windows, in PowerShell:

```powershell
irm https://raw.githubusercontent.com/Andrew4Coding/scele-cli/main/install-bin.ps1 | iex
```

The installer downloads the latest release for your OS and architecture, verifies its SHA-256, unpacks it to `~/.local/lib/scele-app`, and puts `scele` on your `PATH`. Pin a version with `SCELE_VERSION=v0.3.0`, or change locations with `SCELE_BIN_DIR` and `SCELE_APP_DIR`. You can also unpack an archive from the [Releases page](https://github.com/andrew4opensource/scele-cli/releases) and run `scele/scele`.

**With pipx** (Python 3.10+):

```bash
pipx install git+https://github.com/Andrew4Coding/scele-cli.git
```

**With npm:**

```bash
npm install -g scele-cli     # or run without installing: npx scele-cli courses
```

**From a checkout.** The scripts set up pip and pipx for you:

```bash
git clone https://github.com/Andrew4Coding/scele-cli.git
cd scele-cli
./install.sh                 # --editable, --from, --uninstall
```

On Windows, run `.\install.ps1` instead.

**As an Agent Skill** (see [SKILLS.md](SKILLS.md)):

```bash
scele skill                                # if scele is installed
npx skills add Andrew4Coding/scele-cli     # via vercel-labs/skills
npx scele-cli skill                        # on demand
```

## Quick start

Open a new terminal, then:

```bash
scele login                  # SCELE username and password (hidden)
scele today                  # what needs your attention
scele courses                # your courses and their ids
scele alias set pbp 4234     # name one
scele assignments pbp        # and use the name anywhere
```

Something off? `scele doctor` checks the install method, config directory, connection and token.

## CLI

```bash
# account
scele login
scele whoami
scele logout                           # delete the stored token
scele profiles                         # list stored accounts

# today
scele today                            # deadlines, unsubmitted work, unread notifications
scele since 2d                         # changes in the last 2 days (m/h/d/w)
scele deadlines --days 14              # upcoming deadlines across all courses
scele calendar --days-ahead 30         # classes and custom events
scele calendar --ical scele.ics        # ...as an .ics file
scele notifications
scele announcements

# courses
scele courses                          # courses you are enrolled in
scele course-detail 4234               # category, dates, teachers, summary
scele course 4234                      # section and activity outline
scele people 4234                      # enrolled people and roles
scele grades 4234                      # your grade items
scele grade-summary 4234 --target 80   # running grade and score still needed
scele quizzes 4234                     # windows, attempts used, best grade
scele course-updates 4234              # what changed recently
scele search rekursi --forums          # activities, assignment text, forum titles

# catalog
scele categories [--id 31]
scele category 31                      # courses in a category
scele enrol 4128 [--key SECRET]        # self-enrol

# forums
scele forums 4234
scele forum 222560                     # discussions (cmid or instance id)
scele thread 62493                     # posts, with parent and depth
scele post 17474 --subject "..." --message "..." --yes
scele reply 553756 --message "..." --yes
scele subscribe 17474 [--off]

# assignments
scele assignments 4234                 # due dates and grade info
scele assignment 222043                # your submission status
scele assignment-detail 222043         # instructions and attachments
scele submit 55010 --file ./hw.pdf --dry-run
scele submit 55010 --file ./hw.pdf --yes
scele submit 55010 --text "wip" --draft --yes

# files
scele resources 4234                   # downloadable files
scele download 222038 -o ./dl          # by resource cmid; --force to overwrite
scele download "<pluginfile-url>" -o ./dl
scele sync -o ~/scele                  # mirror every course
scele sync pbp --dry-run               # preview one course

# tools
scele ui                               # local web interface (beta)
scele tui                              # terminal interface
scele mcp                              # MCP server over stdio
scele watch deadlines -d               # background watch
scele schema                           # machine-readable manifest of commands
scele completion zsh                   # or: bash, fish
scele doctor
scele update --check                   # compare installed and latest version
scele update                           # update scele and an installed skill
```

| Global flag | Default | Description |
|---|---|---|
| `-f, --format` | table in a terminal, JSON when piped | `table`, `json`, `yaml` or `md` |
| `-c, --compact` | off | Single-line JSON |
| `--profile` | default account | Use a named account (or `SCELE_PROFILE`) |

Errors go to stderr as `{"ok": false, "error": <code>, "message": ...}` and exit with status 1. The full reference is on the [documentation site](https://scele.andrewaryo.com).

<details>
<summary><b>Course aliases and name matching</b></summary>

Anywhere a course id is expected, you can pass a saved alias or part of a course name:

```bash
scele alias set pbp 4234          # then: scele grades pbp
scele alias ls
scele alias rm pbp
scele grades "berbasis platform"  # matches an enrolled course; errors if ambiguous
```

</details>

<details>
<summary><b>Multiple accounts</b></summary>

```bash
scele --profile alt login         # a separate token per profile
scele --profile alt courses
scele profiles                    # marks the active one
```

</details>

<details>
<summary><b>Shell completion and TUI</b></summary>

```bash
echo 'eval "$(scele completion zsh)"' >> ~/.zshrc
```

`scele tui` needs the `tui` extra: `pipx inject scele-cli textual`.

</details>

## Submitting safely

Commands that speak for you ask first.

- `submit`, `post` and `reply` need a confirmation at the prompt, or `--yes`.
- `scele submit ... --dry-run` shows the deadline state and what would be replaced, and writes nothing.
- `--draft` saves a submission without finalising it.
- `scele download` refuses to replace an existing file unless you add `--force`.

## Web UI

> Beta. It ships with v0.4.0; until then, run it from a checkout after `make ui` (needs Node.js).

```bash
scele ui                  # start in the background and open your browser
scele ui status
scele ui stop             # --all stops every profile
```

The server listens on your computer only, and stops after two idle hours. Use `--port`, `--no-open` or `--foreground` to change how it starts.

## AI agents

```bash
scele mcp                    # every read-only command becomes a tool
scele mcp --allow-writes     # also post, reply, submit, enrol, subscribe, sync, download
```

Client config:

```json
{ "mcpServers": { "scele": { "command": "scele", "args": ["mcp"] } } }
```

Tools are generated from the CLI, so they stay in step with it. Run `scele login` first. For skill-based agents, run `scele skill`.

## Watching for changes

```bash
scele watch deadlines --interval 600 -d       # check every 10 minutes
scele watch deadlines -d --notify ntfy:my-scele --notify desktop
scele watch today -d --notify discord:https://discord.com/api/webhooks/ID/TOKEN
scele watch assignment 222043 --webhook https://hooks.example/x --webhook-header "X-Token: abc"

scele watch ls                                # running watches
scele watch run algo-hw                       # check once, print the diff
scele watch logs algo-hw
scele watch rename algo-hw algorithms
scele watch rm algorithms                     # stop and delete
scele watch clear
```

Each check compares the command's JSON output, records a git-style diff of what changed, and posts it to your targets: `discord:<webhook-url>`, `telegram:<bot-token>:<chat-id>`, `ntfy:<topic-or-url>` or `desktop` (macOS and Linux). Without `-d`, a watch runs in the foreground and streams one JSON event per line.

Background watches work on macOS and Linux only and do not survive a reboot. A watch is deleted once it stops.

## Configuration

| Variable | Description |
|---|---|
| `SCELE_CONFIG_DIR` | Config directory. Default `$XDG_CONFIG_HOME/scele` or `~/.config/scele`; `%APPDATA%\scele` on Windows |
| `SCELE_PROFILE` | Same as `--profile` |
| `SCELE_USERNAME`, `SCELE_PASSWORD` | Non-interactive `scele login` |
| `SCELE_BASE_URL` | Point at a different Moodle |
| `SCELE_WS_SERVICE` | Web-service short name. Default `moodle_mobile_app` |

Named profiles live in `profiles/<name>/token.json`, and course aliases in `aliases.json`.

## Privacy

- Your password is sent to SCELE to get a token and is **never written to disk**.
- A failed login leaves your existing token untouched. `scele logout` deletes it.
- Notification targets you add with `--notify` are saved in that watch's config. The event log never records the URL or token.
- Watches send data only to the webhooks and notification targets you choose.

## Disclaimer

`scele-cli` is an independent open-source project and is **not an official product of Universitas Indonesia or Moodle**. It acts with your own account, so use it responsibly and check anything important, such as a submission, on SCELE itself. Accounts that sign in only through an external SSO page cannot get a token this way.

## Contributing

Issues and PRs are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) for setup, layout, the output contract and how to add a command. Releases are covered in [RELEASING.md](RELEASING.md), and programmatic use in [AGENTS.md.bak](AGENTS.md.bak).

## License

[MIT](LICENSE.md) © 2026 Andrew Devito Aryo
