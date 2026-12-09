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

An anchor is `[tick, min_time, max_time]`. Ticks are positive integers. A calibration includes at most 65,536 distinct anchor ticks. Codes are integers from 1 to 65,536, with both endpoints included. An anchor supports a candidate code exactly when the integer product `tick * code` lies in the closed interval `[min_time, max_time]`. The calibration publishes one code from the allowed range that supports as many anchors as possible. If several codes support the same maximum, one that also gives a time for the optional `probe` tick is preferred; the lowest such code wins. Without a distinguishing probe the lowest code wins. `read` returns the number of anchors the published code actually supported and the range from the earliest to the latest supported tick, or no range when nothing was supported. Times are nonnegative integers. The workbench session can hold 512 calibrations, 16 catalogs and at most 131,072 catalog anchors. The projection trace limit is 16,384 ticks and repeated ticks keep their original order. A projection gives `time = tick * code` only when the tick lies inside the published range, both endpoints included; one supported reference exposes only its own tick and no supported reference exposes no tick. A checkpoint records the support count, the certified range, and the source range, so a restored calibration reads back and projects the same covered range. Importing a checkpoint sets a record for the supplied ID after schema and range checks.
