# Spec: `scele ui`

Status: implemented on `feat/scele-ui`. Target release: v0.4.0, with `scele ui` labelled **beta**.

## 1. Goal

`scele ui` opens a local web interface for SCELE. It keeps the structure of
`https://scele.cs.ui.ac.id/` with a calmer, faster design built on shadcn/ui and GSAP.

It is for every `scele` user, on macOS, Linux and Windows, through every install method.
Users never need Node.js.

### Out of scope for v1

`watch` and `sync` screens, notification presets, phone-width layout, taking quizzes, LAN or
remote access, translations, and any change to `scele tui`.

## 2. Architecture

```
browser ── http://127.0.0.1:<port> ──> scele UI daemon (Python stdlib)
                                         ├─ static files (Next.js export)
                                         ├─ /api/*  ──> scele.api ──> SCELE web service
                                         └─ /api/file ──> SCELE pluginfile.php
```

- **Frontend:** `web/`, Next.js with `output: "export"`, TypeScript, Tailwind, shadcn/ui,
  GSAP (`@gsap/react`), React Bits components, TanStack Query, DOMPurify. No SSR, no Next API routes.
- **Backend:** `src/scele/ui/`, using `http.server.ThreadingHTTPServer`. It calls `api.py`
  in-process. No new Python runtime dependency.

| Module | Responsibility |
|---|---|
| `ui/command.py` | the `scele ui` click group |
| `ui/server.py` | request handling, security checks, static files, idle timer |
| `ui/routes.py` | `/api` table, parameter validation, JSON shaping |
| `ui/daemon.py` | state file, spawn, reuse, status, stop |
| `ui/assets.py` | locate, download and verify the built frontend |
| `ui/static/` | build output, git-ignored |

Rules:

- Each API request builds its own `SceleSession`. `SceleSession` memoises course contents
  forever and wraps one `requests.Session`, so sharing it would serve stale data across threads.
- No new web-service logic in `ui/`. Anything that talks to SCELE lives in `api.py` or
  `auth.py` and is listed in `ENDPOINTS.md`.
- A static export cannot pre-render unknown IDs, so detail pages take query parameters
  (`/course?id=123`).
- The frontend loads nothing from third-party hosts at runtime; fonts and icons are bundled.

## 3. Command surface

```
scele ui [--port N] [--no-open] [--foreground]
scele ui status
scele ui stop [--all]
```

- `scele ui` is a click group that runs without a subcommand.
- With a healthy daemon of the same version for this profile, it reuses it and reopens the
  browser. A daemon of another version is stopped and replaced.
- Otherwise it starts one on `--port`, or on a free port, waits for the health check, then
  opens the browser. If an explicit `--port` is taken, or differs from the running daemon's
  port, it fails with `request_failed`.
- Each invocation prints one JSON document: `{ok, action, profile, pid, port, url, reused}`.
  `url` carries the launch secret.
- `--foreground` prints that document, then serves until Ctrl+C, logging to stderr.
- `status` reports `running: false` rather than failing when nothing runs.
- `ui` goes in `mcp.NEVER`.
- Help text and docs say **beta**.

## 4. Daemon

- One per profile. `scele --profile x ui` gets its own process and port.
- State: `<config dir>/ui/<profile>.json` with `pid, port, secret, version, started_at`,
  written with `private_write_text`. Log: `<profile>.log`, also owner-only.
- Spawn command depends on the install: a frozen binary runs `[sys.executable, "ui", "_serve"]`;
  otherwise `[sys.executable, "-m", "scele", "ui", "_serve"]`. `watch` uses only the second
  form (`watch.py`, `spawn`), which does not work when frozen.
- Detach: `start_new_session=True` on POSIX; `DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP`
  on Windows.
- Liveness is an authenticated health request, not a PID check, so a reused PID is never
  mistaken for the daemon.
- `stop` calls an authenticated shutdown route, which works the same on every OS. Killing the
  PID is the fallback, only for a process that still answers with our secret after being asked
  to stop. A daemon that answers nothing is treated as stale.
- Idle stop after 2 hours without user activity. The frontend sends a heartbeat on user input
  while the tab is visible. Background refetches and health checks do not count. The daemon
  never stops with a request in flight.
- A stopped daemon removes its state file. Stale files are pruned on the next `ui` command.
- `scele update` stops all UI daemons before replacing files, on every OS.

## 5. Security

The daemon holds the SCELE token and can write to the account.

- Bind `127.0.0.1` only. There is no host option.
- Per-launch random secret. `GET /auth?key=<secret>` sets an `HttpOnly`, `SameSite=Strict`
  cookie named `scele_ui_<port>` and redirects to `/`. Cookies are not port-scoped, so the
  port in the name keeps profiles from overwriting each other.
- Every `/api` request needs the cookie. Compare in constant time.
- Reject any `Host` other than `127.0.0.1:<port>` or `localhost:<port>`.
- Reject a foreign `Origin`, and `Sec-Fetch-Site` values other than `same-origin` or `none`
  on `/api`. State-changing requests also require the header `X-Scele-UI: 1`.
- No CORS headers.
- The token never reaches the browser, a log or an error message (`session.redact`).
- The password is posted to the daemon, forwarded to `/login/token.php`, never stored or logged.
- Request logging omits query strings.
- Headers: `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`,
  `X-Frame-Options: DENY`, and a CSP that allows only same-origin resources. Next's inline
  scripts are allowed by hashes computed from the exported HTML, not by `unsafe-inline`.
- Course HTML is untrusted. It is sanitised with DOMPurify before rendering; scripts, forms,
  event handlers and iframes are removed; external links open in a new tab with
  `rel="noopener noreferrer"`. Images from other hosts show as links, not inline.
- `/api/file` accepts only SCELE-origin URLs (`pluginfile_url`) and follows only same-origin
  redirects. Only raster images are served inline; everything else is an attachment. File
  responses carry `Content-Security-Policy: sandbox`, so an uploaded HTML or SVG file cannot
  run in the UI's origin.

Accepted risk: a browser also sends the cookie to other servers on `127.0.0.1`, because
cookies ignore ports. Such a server is already a process running on the user's machine.

## 6. API

JSON over `/api`. Errors reuse the CLI shape `{ok: false, error, message}` with status 401
(`not_authenticated`), 400/404 (bad input), 502 (`request_failed`).

| Method and path | Backed by |
|---|---|
| `GET /api/health`, `POST /api/heartbeat`, `POST /api/shutdown` | daemon |
| `GET /api/me` | `token_status`, `site_info` |
| `POST /api/login`, `POST /api/logout` | `auth`, `clear_auth` |
| `GET /api/announcements` | `announcements` |
| `GET /api/courses` | `my_courses` |
| `GET /api/courses/{id}` | `course_detail` |
| `GET /api/courses/{id}/{contents,resources,forums,assignments,quizzes,people,updates}` | matching function |
| `GET /api/courses/{id}/grades?target=` | `grades`, `summarize_grades` |
| `GET /api/forums/{id}` , `GET /api/threads/{id}` | `forum`, `thread` |
| `GET /api/assignments/{cmid}` | `assignment_detail`, `assignment` |
| `GET /api/deadlines`, `/api/calendar`, `/api/calendar.ics` | `deadlines`, `calendar`, `ical` |
| `GET /api/today`, `/api/since`, `/api/notifications` | matching function |
| `GET /api/categories`, `/api/categories/{id}/courses`, `/api/search` | matching function |
| `GET/PUT/DELETE /api/aliases` | `aliases` |
| `GET /api/file?url=` or `?cmid=` | download path |
| `POST /api/courses/{id}/enrol` | `enrol` |
| `POST /api/forums/{id}/subscription` | `forum_subscribe` |
| `POST /api/forums/{id}/discussions`, `/api/posts/{id}/replies` | `forum_post`, `forum_reply` |
| `GET /api/assignments/{cmid}/preview`, `POST /api/assignments/{cmid}/submission` | `submit_preview`, `submit_text`, `submit_file` |

### Changes to existing code

- **Login:** `terminal_login` exits the process on failure. Extract a function that mints and
  verifies a token and raises; `terminal_login` wraps it, with unchanged behaviour.
- **False logouts:** `session._REAUTH_CODES` includes `accessexception` and
  `enrolmentrequired`, which a user with a valid token can hit by opening a course they are
  not enrolled in. On `NotAuthenticatedError`, the daemon checks `is_authenticated()`; it
  returns 401 only if that fails, otherwise 502 with the message.
- **Rich HTML:** `api.py` flattens HTML with `clean_html`. Add optional raw-HTML fields to
  the announcement, post, assignment, section, course detail, calendar event, notification and
  grade feedback shapes. `to_dict()` omits them by default, so CLI, `watch` and MCP output
  stay byte-for-byte the same. The UI asks for them explicitly. Truncation limits apply to
  the plain text only.
- **Outgoing text:** forum messages and online-text submissions are sent as HTML. The UI takes
  plain text, escapes it and converts line breaks. There is no rich editor in v1.
- **Uploads:** the browser sends the raw file body with a URL-encoded filename header. The
  daemon keeps the basename, writes it to a private temporary directory, calls `submit_file`
  and deletes it. Limit: 200 MB.

## 7. Screens

| Route | Content |
|---|---|
| `/login` | username and password; explains that SSO-only accounts cannot sign in this way |
| `/` | like SCELE's front page: site announcements and my courses, plus a compact "due soon" strip |
| `/course?id=` | sections and activities (collapsible), tabs for forums, assignments, resources, quizzes, grades, people, info |
| `/forum?id=` | discussions, new discussion, subscribe and unsubscribe |
| `/thread?id=` | nested posts, reply |
| `/assignment?id=` | instructions, attachments, status, dates, submit text or file |
| `/deadlines`, `/calendar` | list and month view, `.ics` download |
| `/grades` | per-course report and target calculator |
| `/notifications` | notifications and "what changed since" |
| `/catalog` | category browser, course info, self-enrol with optional key |
| `/search` | search courses' content; forum search is an opt-in because it is slow |

- Activities without a native view (quizzes, SCORM, video and plugin modules, pages) show a
  type badge and open on SCELE in a new tab, where the user may need to sign in. Quizzes also
  show status, attempts and best grade.
- Subscription state is not available from the current calls, so the forum page offers both
  actions and reports the result.
- **Command palette** (Cmd/Ctrl+K): jump to any enrolled course, page or alias.
- **Aliases:** shown as course nicknames, editable, shared with the CLI.

### Writes

Submit, post, reply, enrol and subscription changes happen only on an explicit click.

- Submit, post, reply and enrol open a confirmation dialog stating what will be sent and where.
- The submit dialog uses `submit_preview`: due state, overdue or past cutoff, and which
  existing files or text will be replaced. "Save draft" and "Submit for grading" are separate.
- Writes are never retried automatically. Buttons disable while in flight.
- Moodle warnings are shown as failures, with the user's input preserved.

## 8. Design and motion

- Calm and focused: dense but quiet, light and dark themes following the system, with a toggle.
- English UI labels. Course content stays as written.
- Desktop first; usable down to 1024px wide.
- Keyboard accessible, visible focus, WCAG AA contrast.
- GSAP only for page and list entrances, expanding sections, and countdown and grade
  transitions; each under about 300 ms; disabled under `prefers-reduced-motion`. Animation
  never delays input or content.
- Every view has loading skeletons, an empty state (some forums legitimately have none) and
  an error state with retry.

### React Bits

`AnimatedContent` (page and list entrances), `BlurText` (greeting and sign-in heading),
`SpotlightCard` (course cards), `CountUp` (grades), `Aurora` (sign-in background only) and
`ShinyText` (beta label). They live in `web/src/components/reactbits/` under MIT with the
Commons Clause: they may ship as part of this app but must not be redistributed as
components. The licence is bundled with the built UI.

## 9. Data freshness

- Cached in browser memory by TanStack Query: show cached data at once, refetch in the
  background on navigation and window focus, plus a refresh button. No polling.
- Nothing from SCELE is written to disk, including by the browser: `/api` responses send
  `Cache-Control: no-store`.
- Slow multi-call views (`today`, `since`, `search`, `quizzes`) load independently and never
  block the page around them.
- Logout and account change clear the cache.

## 10. Build and distribution

The built frontend lives in `scele/ui/static/`.

| Install | How it gets the UI |
|---|---|
| release binary | bundled (`collect_data_files("scele")`) |
| wheel and sdist | bundled; hatch needs `artifacts` for the git-ignored directory |
| npm | included at publish; a `prepack` check fails if it is missing |
| pipx or pip from a git URL | downloaded on first run |
| source checkout | `make ui`, or downloaded if that version is released |

Lookup order: `SCELE_UI_DIR`, packaged `static/`, `<config dir>/ui/assets/<version>/`, download.

Download: fetch `scele-ui-<version>.tar.gz` and `checksums.txt` from the matching GitHub
release, verify SHA-256, reject archive members that escape the target (absolute paths, `..`,
links), and move into place atomically. Progress goes to stderr. If it fails, say how to fix it.

CI changes:

- `ci.yml`: lint, type-check and build `web/`; pytest; Playwright flows against the fake
  server; start/health/stop smoke test of the daemon on Linux, macOS and Windows.
- `release.yml`: build the UI once; give it to the binary and Python builds; publish
  `scele-ui-<version>.tar.gz` and add it to `checksums.txt`; smoke-test `scele ui` in each
  built binary.

## 11. Testing

- `tests/fake_moodle.py`: a stdlib server implementing `/login/token.php`, the web-service
  functions used, `upload.php` and `pluginfile.php`, with invented data only. Select it with
  `SCELE_BASE_URL`, and isolate state with `SCELE_CONFIG_DIR`.
- pytest: every route; each security rejection; file-proxy origin, redirect and disposition
  rules; daemon lifecycle, reuse, version replacement, idle stop and stale state; asset
  verification and unsafe archives; CLI JSON output unchanged by the HTML fields.
- Playwright: login, open a course, read a thread, reply, submit a file, and a hostile-HTML
  case that must not execute.
- Real SCELE is used for manual read-only checks. No automated or exploratory writes to it.

## 12. Documentation

`README.md`, `CLAUDE.md`, `ENDPOINTS.md`, `skills/scele/SKILL.md`, `AGENTS.md.bak`,
`schema.py` (`RETURNS`, `EXAMPLES`), a `website/docs/commands/ui.md` page with its nav and
index entries, `CONTRIBUTING.md` and `RELEASING.md` for the Node build step.

## 13. Delivery

One pull request, with commits in this order so it can be reviewed in stages:

1. Fake Moodle server.
2. Server, security, daemon, `scele ui` command.
3. `web/` shell, login, theming.
4. Read screens, rich HTML and file proxy.
5. Writes.
6. Command palette, aliases, motion.
7. Asset packaging, CI, release workflow.
8. Docs and `scripts/release.sh 0.4.0`.

Merging to `main` publishes v0.4.0, so merge only when every item below holds.

## 14. Done when

- [ ] A fresh binary install on each OS runs `scele ui`, signs in and shows courses, with no
      Node or Python installed.
- [ ] pipx-from-git fetches and verifies the assets on first run.
- [ ] Every screen in section 7 works against the fake server and, for reads, real SCELE.
- [ ] Every security rule in section 5 has a test.
- [ ] Daemon start, reuse, status, stop, idle stop and update work on all three OSes.
- [ ] Existing CLI output is unchanged and the existing tests pass.
