---
icon: lucide/list-checks
---

# `scele quizzes`

List a course's quizzes with open/close times, attempts and best grade.

Read-only: it never starts an attempt.

## Usage

``` bash
scele quizzes <course>
```

## Example

``` bash
scele quizzes pbp
```

## Output

Returns:

``` text
QuizInfo[]
```

**`QuizInfo`**

| Field | Type |
| --- | --- |
| `id` / `cmid` / `course_id` | `string` |
| `name` | `string` |
| `status` | `string` (`open`, `closed`, `not open yet`) |
| `opens` / `closes` / `closes_in` | `string` |
| `time_limit` | `string` |
| `attempts_allowed` | `integer?` (0 = unlimited) |
| `attempts_used` | `integer?` |
| `best_grade` | `string` |

## Notes

- Sorted by closing time.
- Two extra requests per quiz (attempts and best grade).

## See also

[`grade-summary`](grade-summary.md) · [`deadlines`](../planning/deadlines.md)
