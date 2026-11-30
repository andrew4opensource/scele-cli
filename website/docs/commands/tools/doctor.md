---
icon: lucide/stethoscope
---

# `scele doctor`

Check install, config, network reachability and the stored token.

## Usage

``` bash
scele doctor
```

## Output

Returns:

``` text
{ok: bool, checks: {name, ok, detail, required}[]}
```

Checks: version, install method, profile, config directory, SCELE reachable, token stored,
token valid, token age, agent skill installed, watches running.

## Notes

- `ok` is false only when a required check fails (reachability, token stored, token valid). The rest are informational.
- The command still exits 0 so you can read the report; check `ok` in scripts.
- If `SCELE reachable` fails, check your network or VPN before suspecting the token.

## See also

[`whoami`](../account/whoami.md) · [`login`](../account/login.md)
