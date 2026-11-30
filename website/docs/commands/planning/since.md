---
icon: lucide/history
---

# `scele since`

Everything that changed in the last SPAN (e.g. 90m, 12h, 2d, 1w) across all courses.

`since` is the catch-up command after a few days away. It asks every enrolled course what was
created or updated in the window and adds the notifications that arrived in it.

## Usage

``` bash
scele since [SPAN]
```

`SPAN` is a number plus `m`, `h`, `d` or `w`. It defaults to `1d`.

## Example

``` bash
scele since 2d
```

## Output

Returns:

``` text
Change[]
```

**`Change`**

| Field | Type |
| --- | --- |
| `kind` | `string` (`update` or `notification`) |
| `course` | `string` |
| `name` | `string` |
| `detail` | `string` |
| `url` | `string` |

## Notes

- One request per enrolled course, so it takes a few seconds.
- For a single course use [`course-updates`](../courses/course-updates.md).

## See also

[`today`](today.md) · [`course-updates`](../courses/course-updates.md) · [`notifications`](notifications.md)
