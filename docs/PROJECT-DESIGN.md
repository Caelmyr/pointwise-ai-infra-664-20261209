# Clock Bar project design

Each instrument run provides its own known reference intervals and selects one common clock code. Projection takes the published calibration from the book. Export and restore transport the published values between sessions with no dependence on the original catalog.

## 功能模块

| Module | Responsibility | Public contract | Core | Tests |
| --- | --- | --- | --- | --- |
| M1 Clock | Reference bounds, catalog ownership, exact native candidate evaluation, probe-aware tie breaking, and observed support | CalibrationRequest, ClockFit, AnchorCatalog | `clockbar/clock/contracts.py` `clockbar/clock/kernel.c` `clockbar/clock/fit.py` `clockbar/clock/catalog.py` | `tests/test_clock.py` |
| M2 Certification | Physical projection for a certified instrument run | Span, Certificate, TraceTicks | `clockbar/certification/contracts.py` `clockbar/certification/batch.py` | `tests/test_certificate.py` |
| M3 Book | Archive ownership, portable checkpoint and readback consistency audit | ClockBook, Checkpoint, Transcript | `clockbar/book/repository.py` `clockbar/book/checkpoint.py` `clockbar/book/audit.py` | `tests/test_book.py` |
| M4 Wire | Bounded decoding, stateful request dispatch, and composed client entry | ClockClient, Workbench | `clockbar/wire/contracts.py` `clockbar/wire/service.py` `clockbar/wire/client.py` | `tests/test_wire.py` |

## Boundary coverage

| Case | Condition | Handling | Test |
| --- | --- | --- | --- |
| TRAP-38 | Anchor time exactly equals a closed endpoint | `clockbar/clock/fit.py` | `tests/test_clock.py::TestClock::test_equal_time_is_supported` |
| TRAP-12 | Repeated clock tick in the same future trace | `clockbar/certification/batch.py` | `tests/test_certificate.py::TestCertificate::test_trace_preserves_repeated_ticks` |
| TRAP-54 | Invalid checkpoint interval reaches restore | `clockbar/book/checkpoint.py` | `tests/test_book.py::TestBook::test_reverse_checkpoint_span_is_rejected` |
| TRAP-47 | Oversized request before a normal record | `clockbar/wire/contracts.py` | `tests/test_wire.py::TestWire::test_oversize_frame_recovers` |
