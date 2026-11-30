---
icon: lucide/users
---

# `scele profiles`

List stored accounts (profiles) and which one is active.

Each profile has its own token under `~/.config/scele/profiles/<name>/token.json`. The
un-named account is called `default`.

## Usage

``` bash
scele [--profile <name>] profiles
```

## Example

``` bash
scele --profile alt login
scele --profile alt courses
scele profiles
```

Set `SCELE_PROFILE=alt` to avoid repeating the flag.

## Output

Returns:

``` text
{name: string, active: bool, username: string}[]
```

## Notes

- Profile names use letters, digits, `.`, `_` and `-`.
- A watch remembers the profile it was started under and keeps using it.
- `logout` only removes the active profile's token.

## See also

[`login`](login.md) · [`whoami`](whoami.md) · [`logout`](logout.md)
