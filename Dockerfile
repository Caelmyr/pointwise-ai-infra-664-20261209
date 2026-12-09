FROM gcc:12 AS native
WORKDIR /clockbench
COPY Makefile ./
COPY clockbar/clock/kernel.c clockbar/clock/kernel.c
RUN make

FROM python:3.11-slim
WORKDIR /clockbench
COPY clockbar clockbar
COPY --from=native /clockbench/clockbar/clock/kernel.so clockbar/clock/kernel.so
COPY cli.py clock.jsonl ./
COPY tests tests
CMD ["python3", "-B", "cli.py"]
