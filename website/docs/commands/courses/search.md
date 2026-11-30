---
icon: lucide/search
---

# `scele search`

Search activities, assignments (including their instructions) and optionally forums.

Every word must match (case-insensitive). Matching happens locally over data fetched per
course, so results reflect what you can see right now.

## Usage

``` bash
scele search <words...> [--course <course>] [--forums]
```

## Options

| Flag | Type | Description |
| --- | --- | --- |
| `--course` | value | Limit the search to one course (id, alias or name). |
| `--forums` | flag | Also search forum discussion titles (slower: one request per forum). |

## Example

``` bash
scele search rekursi --course pbp --forums
```

## Output

Returns:

``` text
SearchHit[]
```

**`SearchHit`**

| Field | Type |
| --- | --- |
| `kind` | `string` (module type, `assignment` or `discussion`) |
| `course` | `string` |
| `name` | `string` |
| `snippet` | `string` |
| `id` | `string` |
| `url` | `string` |

## Notes

- Without `--course` it visits every enrolled course; add `--course` when you know where to look.
- Forum bodies are not searched, only discussion titles.

## See also

[`course`](course.md) · [`assignments`](../assignments/assignments.md) · [`forums`](../forums/forums.md)
