---
icon: lucide/tag
---

# `scele alias`

Save short names for courses.

Once saved, an alias works anywhere a course is expected. A unique fragment of an enrolled
course's shortname or name works too, without saving anything.

## Usage

``` bash
scele alias set <name> <course>
scele alias ls
scele alias rm <name>
```

## Example

``` bash
scele alias set pbp 4234
scele grades pbp
scele grades "berbasis platform"
```

## Output

Returns:

``` text
subcommands: set <name> <course> -> ActionResult & {name, course_id}; ls -> {name, course_id}[]; rm <name> -> ActionResult
```

## Notes

- Alias names start with a letter and are case-insensitive; digits-only names are refused so they cannot clash with ids.
- A fragment that matches several courses is an error that lists the candidates. Use ids in scripts.
- Aliases are stored in `aliases.json` in the config directory.

## See also

[`courses`](../courses/courses.md) · [`schema`](schema.md)
