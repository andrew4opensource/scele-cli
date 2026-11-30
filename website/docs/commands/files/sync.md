---
icon: lucide/refresh-cw
---

# `scele sync`

Mirror course resources into a folder; only new or changed files are fetched.

Files land in `<dir>/<course shortname>/<section>/`. A `.scele-sync.json` manifest in the folder
records each file's size and modification time, so a second run downloads nothing unless the
lecturer replaced a file.

## Usage

``` bash
scele sync [courses...] [-o <dir>] [--dry-run]
```

With no courses it syncs every enrolled course.

## Options

| Flag | Type | Description |
| --- | --- | --- |
| `-o`, `--out-dir` | path | Folder to mirror into (default `scele-files`). |
| `--dry-run` | flag | List what would be downloaded without writing files. |

## Example

``` bash
scele sync -o ~/scele --dry-run
scele sync pbp ddp2 -o ~/scele
```

## Output

Returns:

``` text
ActionResult & {dest, dry_run, courses, new, updated, unchanged, errors, files[]}
```

`files` lists only what changed or failed: `course`, `section`, `file`, `size`, `status`, `path`.

## Notes

- One failed file or course does not stop the run; it is reported with `status: "error"` and `ok: false`, and the manifest is still saved so finished files are not downloaded again.
- Folder resources keep their subfolders: `<section>/<subfolder>/<file>`.
- Deleted-on-SCELE files are never removed locally.
- Files that `sync` itself wrote are replaced when the lecturer updates them. A file already at that path that `sync` did not write is left alone and reported as an error.
- External links (`url` activities) are skipped.

## See also

[`resources`](resources.md) · [`download`](download.md)
