# Clock Bar command stream

The program reads UTF-8 JSON objects, one per line. Empty lines are ignored. A final object can end at EOF. Requests are bounded by 8 MiB including an optional terminal newline. Errors emit one object and processing can resume on the next line. A rejected operation leaves existing records readable.

| Operation | Fields besides `op` and `id` | Response |
| --- | --- | --- |
| `calibrate` | `codes`, `anchors` or `catalog`, optional `probe` | Published `calibrated` ID |
| `read` | None | `code`, `anchors`, `certified` |
| `project` | `tick` | Tick and `time` |
| `project_trace` | `ticks` | Ordered tick/time pairs, projected count, and first and last covered indices |
| `trace_summary` | `ticks` | Contiguous covered runs with first and last projected times |
| `load_catalog` | `anchors` | Catalog ID and number of anchors |
| `remove_catalog` | None | Catalog ID that was removed |
| `export` | None | ID and checkpoint |
| `restore` | `checkpoint` from an exported record | Restored ID |

An anchor is `[tick, min_time, max_time]`. Ticks are positive integers. A calibration includes at most 65,536 distinct anchor ticks. Codes are integers from 1 to 65,536, with both endpoints included. The allowed highest code times the highest requested anchor or probe tick must fit a signed 64-bit integer. Times are nonnegative integers. The workbench session can hold 512 calibrations, 16 catalogs and at most 131,072 catalog anchors. The projection trace limit is 16,384 ticks and repeated ticks keep their original order. A checkpoint records the support count, the certified range, and the source range. Importing a checkpoint sets a record for the supplied ID after schema and range checks.
