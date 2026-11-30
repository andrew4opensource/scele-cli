---
icon: lucide/calculator
---

# `scele grade-summary`

Weighted running grade for a course, and what you still need to hit a target.

It reads the same items as [`grades`](grades.md), weights them by the weights SCELE publishes, and
reports your current percentage over graded work. With `--target` it also tells you the average
you need on everything not yet graded.

## Usage

``` bash
scele grade-summary <course> [--target <percent>]
```

## Options

| Flag | Type | Description |
| --- | --- | --- |
| `--target` | value (0-100) | Final percentage you want. |

## Example

``` bash
scele grade-summary pbp --target 80
```

## Output

Returns:

``` text
GradeSummary
```

**`GradeSummary`**

| Field | Type |
| --- | --- |
| `course_id` | `string` |
| `items_graded` / `items_total` | `integer` |
| `weight_graded` / `weight_total` | `number` |
| `current_percent` | `number?` |
| `max_possible_percent` | `number?` |
| `target` | `number?` |
| `needed_percent_on_remaining` | `number?` |
| `achievable` | `boolean?` |
| `note` | `string` |

## Notes

- Course and category totals are skipped; only leaf items count. SCELE publishes a leaf's weight relative to its own category, so each leaf is scaled by the weights of the categories above it. If a category has no published weight it is treated as 100% and `note` says so.
- If some items have no published weight, the leftover weight is split equally between them and `note` says so. Treat the result as an estimate then.
- `achievable: false` means the needed average is above 100%.
- Instructor-side rules (drop lowest, extra credit) are not modelled.

## See also

[`grades`](grades.md) · [`quizzes`](quizzes.md)
