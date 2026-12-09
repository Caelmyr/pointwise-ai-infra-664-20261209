# Clock Bar

Clock Bar calibrates a scientific instrument from raw reference readings, publishes one calibration per instrument run, and relates a later instrument tick to laboratory time.

```sh
make
python3 -B cli.py < clock.jsonl
make test
```

The native component is built with a C11 compiler. The workbench uses Python 3.11 and its standard library. The same example can run in the standalone container.

```sh
docker compose build
docker compose run -T --rm clockbar < clock.jsonl
```

A calibration starts with a pair of allowed integer codes and a list of calibration references. Each reference has a tick and inclusive lower and upper limits in laboratory time. `calibrate` registers the work. `read` returns its code, retained reference count, and certified range. `project` asks the published work for a time. `project_trace` requests several ticks using the same calibration. The workbench can load reusable reference catalogs or export a checkpoint to restore a prior calibration in a new session.

The complete input shapes and limits are in [docs/PROTOCOL.md](docs/PROTOCOL.md). This run generates a repeatable load and checks the saved workbench transcript.

```sh
python3 -B -m clockbar.workload sweep.jsonl
python3 -B cli.py < sweep.jsonl > receipt.jsonl
python3 -B -m clockbar.book.audit receipt.jsonl
```
