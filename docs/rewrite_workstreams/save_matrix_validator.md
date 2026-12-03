# Save-field matrix validator

`tools/verify_save_field_matrix.py` performs a read-only consistency check of
`save_field_matrix.csv`. It does not decode `.o` files, start FluffOS, connect
to a service, read account/character data, or write a report/file.

## Usage

From `.`:

```text
py -3 -B tools\verify_save_field_matrix.py --check
py -3 -B tools\verify_save_field_matrix.py --check --json
```

`--check` is required. Without path options, the CLI accepts only the fixed
repository root and `docs/rewrite_workstreams/save_field_matrix.csv`.
Explicit paths are rejected unless both paths are supplied with
`--fixture-mode`:

```text
py -3 -B tools\verify_save_field_matrix.py --check --fixture-mode `
  --project-root C:\path\under\TEMP\fixture `
  --csv C:\path\under\TEMP\fixture\matrix.csv --json
```

Fixture mode requires both paths to be below the system temporary directory,
rejects reserved save/data directory components, and rejects symlinks,
junctions, and Windows reparse points. It exists only for isolated synthetic
tests. Human output is deterministic and `--json` emits one machine-readable
report on stdout; untrusted paths and cell contents are represented by short
`ref#...` identifiers rather than echoed.

## Checks

- exact nine-column CSV schema;
- strict CSV quoting and a 256 KiB maximum field size;
- non-empty field, source, conversion/risk and read-only-check columns;
- `scope` limited to `account` or `character`;
- `status` limited to `static_proven`, `needs_isolated` or `unknown`;
- duplicate `(domain, field_or_key, scope)` keys;
- source path existence and line/range bounds;
- strict GB18030 decoding and line counting for referenced LPC/C-header files;
- rejection of absolute, UNC, drive-relative, drive-absolute, traversal,
  reparse-point, and runtime/save-directory source paths;
- regex heuristic scanning of all nine columns for sensitive-value patterns;
- no writes or automatic repairs.

The validator only opens the CSV and the source files explicitly referenced by
`source_path_lines`. It does not walk `TANGMEN/data`, `backup`, `dump`,
`temp`, or other save directories. Source references are checked for project
root containment and reparse points before they are opened. Sensitive scanning
is a regex heuristic only; zero hits are not proof that no secret exists.

## Evidence boundary

A passing report proves static matrix consistency only. It does not prove that
an `.o` save can be decoded, that a role can enter the world, that autoload or
cross-object references restore, or that a real migration is complete. Those
claims still require an isolated driver run, migration comparison, failure
injection, and a tested rollback without modifying the original archive.
