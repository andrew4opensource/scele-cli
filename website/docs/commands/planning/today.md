---
icon: lucide/sun
---

# `scele today`

One-screen briefing: deadlines, unsubmitted assignments, unread notifications.

`today` replaces running `deadlines`, `assignment` and `notifications` one after another. It lists
what is due in the next few days, checks each assignment deadline against your submission
status, and shows only the notifications you have not read.

## Usage

``` bash
scele today [--days <days>] [--limit <limit>]
```

## Options

| Flag | Type | Description |
| --- | --- | --- |
| `--days` | value | Look-ahead window in days (default 3). |
| `--limit` | value | Max deadlines to consider (default 25). |

## Example

``` bash
scele today --days 3
scele -f md today     # Markdown, ready to paste into notes
```

## Output

Returns:

``` text
Digest
```

**`Digest`**

| Field | Type |
| --- | --- |
| `window_days` | `integer` |
| `deadlines` | `Deadline[]` |
| `pending` | `object[]` (`name`, `course`, `when`, `due_in`, `cmid`, `status`) |
| `unread_notifications` | `Notification[]` |

## Notes

- `pending` only contains assignment deadlines whose submission status is not `SUBMITTED`.
- It makes one status request per assignment deadline, so a long window with many deadlines is slower.
- Put it under `watch` for a push when anything changes: `scele watch today -d --notify desktop`.

## See also

[`deadlines`](deadlines.md) · [`since`](since.md) · [`notifications`](notifications.md) · [watch](../tools/watch.md)
