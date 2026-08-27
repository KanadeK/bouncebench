# BounceBench repair guide

Handled failures always print an error code and one directly executable next
action. BounceBench does not replace an existing output path and validates all
manifest and trace input before creating an analysis directory.

## Case manifest

| Code | Meaning | Repair |
| --- | --- | --- |
| `CASE_READ` | The JSON path is missing, unreadable, or not a file | Correct the path and confirm the file can be read |
| `CASE_JSON` | JSON syntax is invalid | Fix the reported line and column, then run `validate` |
| `CASE_SHAPE`, `CASE_KEYS`, `CASE_VERSION` | The root shape, exact fields, or schema version is wrong | Copy the schema-version-1 object from the README and move values into its exact fields |
| `CASE_NAME` | The display name is empty or not text | Set a non-empty human-readable name |
| `CASE_CSV`, `CASE_CSV_KEYS`, `CASE_COLUMNS`, `CASE_TIME_UNIT` | CSV mapping is malformed | Copy the exact two different headers and choose `s`, `ms`, `us`, or `ns` |
| `CASE_INTERVALS` | Candidates are empty, non-integer, non-positive, duplicated, or unsorted | Use ascending unique positive integer microseconds |
| `CASE_TRACES`, `TRACE_KEYS` | The trace list or one trace object has the wrong shape | Add at least one trace with exactly `id`, `file`, `expected_initial`, and `expected_final` |
| `TRACE_ID`, `TRACE_ID_DUPLICATE` | A trace ID is empty or repeated | Give each trace a stable unique ID |
| `TRACE_PATH`, `TRACE_PATH_OUTSIDE` | A CSV is missing or its path is absolute/escapes the case directory | Move the CSV under the case directory and use a correct relative path |
| `TRACE_STATES` | Initial and final expectations are not different integer `0` and `1` values | Set the observed direction explicitly, such as initial `1` and final `0` |

## Trace CSV

| Code | Meaning | Repair |
| --- | --- | --- |
| `TRACE_READ` | The CSV is unreadable, invalid UTF-8, or structurally malformed | Re-export as readable UTF-8 CSV and try again |
| `TRACE_COLUMNS` | A declared column is missing or duplicated | Copy exact header text into the manifest and re-export duplicate headers |
| `TRACE_ROW` | A required cell is missing | Fill both required columns on every data row or remove the incomplete row |
| `TRACE_TIME` | A time is empty, non-decimal, negative, NaN, or infinite | Export finite non-negative decimal times in the declared unit |
| `TRACE_TIME_ORDER` | Converted nanosecond times repeat or go backward | Export more precision and strictly increasing timestamps |
| `TRACE_SIGNAL` | A signal cell is not exactly `0` or `1` | Export or threshold the channel to digital 0/1 before analysis |
| `TRACE_EMPTY` | The file has a header but no samples | Export a capture containing the whole actuation |
| `TRACE_INITIAL_STATE`, `TRACE_FINAL_STATE` | Boundary samples disagree with the declared states | Extend the capture or correct the expected direction |
| `TRACE_NO_TRANSITION` | No state change was observed | Capture one complete actuation rather than a steady signal |

## Output and CLI

| Code | Meaning | Repair |
| --- | --- | --- |
| `CLI_USAGE` | A command or required argument is wrong | Run `bouncebench --help` and copy one documented form |
| `OUTPUT_EXISTS` | The selected output entry already exists, including a symlink | Choose a new path or move the existing entry aside |
| `OUTPUT_PARENT` | The direct parent directory does not exist | Create the parent and rerun the command |
| `OUTPUT_WRITE`, `DEMO_WRITE` | The parent is not writable or storage failed | Check permissions and available space, then use a new path |

## Valid but inconclusive

Exit `1` means parsing and analysis succeeded. Reports are intentionally
written so the missing evidence remains inspectable.

- `INSUFFICIENT_FINAL_DWELL`: extend every capture so its final stable state is
  observed for at least the largest candidate interval.
- `EXTRA_TRANSITIONS`: inspect the emitted transitions, then add larger
  candidate intervals or investigate electrical noise.
- `WRONG_FINAL_STATE`: inspect the policy transitions and confirm the declared
  initial/final direction.

Do not treat `inconclusive` as a passing recommendation or suppress the exit
code in automation.
