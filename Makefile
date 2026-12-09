CFLAGS ?= -O3 -std=c11 -Wall -Wextra -Werror -ffp-contract=off

clockbar/clock/kernel.so: clockbar/clock/kernel.c
	$(CC) $(CFLAGS) -fPIC -shared -o $@ $<

.PHONY: test

test: clockbar/clock/kernel.so
	python3 -B -m unittest discover -s tests -v
