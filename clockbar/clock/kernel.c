#include <stdint.h>
#include <stdlib.h>
#include <stddef.h>

struct anchor {
    uint64_t tick;
    uint64_t min_time;
    uint64_t max_time;
};

/*
 * A code c accepts an anchor exactly when the integer product tick*c lies
 * inside the closed interval [min_time, max_time].  Dividing instead of
 * multiplying keeps the test exact for the full signed 64-bit domain.
 * Returns 1 and the inclusive code interval when any candidate accepts.
 */
static int code_interval(const struct anchor *anchor, uint32_t min_code, uint32_t max_code,
                         uint32_t *first, uint32_t *last) {
    const uint64_t tick = anchor->tick;
    const uint64_t low = anchor->min_time / tick + (anchor->min_time % tick != 0);
    const uint64_t high = anchor->max_time / tick;
    if (high < min_code || low > max_code || low > high) {
        return 0;
    }
    *first = (uint32_t)(low < min_code ? min_code : low);
    *last = (uint32_t)(high > max_code ? max_code : high);
    return 1;
}

static int by_tick(const void *left, const void *right) {
    const struct anchor *a = left;
    const struct anchor *b = right;
    if (a->tick < b->tick) return -1;
    if (a->tick > b->tick) return 1;
    return 0;
}

/* Iterate unassigned code positions, compressing the disjoint-set path. */
static uint32_t next_open(uint32_t *parent, uint32_t position) {
    while (parent[position] != position) {
        parent[position] = parent[parent[position]];
        position = parent[position];
    }
    return position;
}

/*
 * For every candidate code, record the smallest and largest accepted anchor
 * tick.  Anchors are visited in tick order, so each code position is claimed
 * once by the first (or last) interval that covers it.
 */
static void observe_lows(const struct anchor *sorted, size_t size, uint32_t base,
                         uint32_t width, uint32_t *parent, uint64_t *low_tick) {
    for (uint32_t i = 0; i <= width; i++) {
        parent[i] = i;
    }
    for (size_t step = 0; step < size; step++) {
        const struct anchor *anchor = &sorted[step];
        uint32_t first, last;
        if (!code_interval(anchor, base, base + width - 1, &first, &last)) {
            continue;
        }
        uint32_t position = next_open(parent, first - base);
        while (position <= last - base) {
            low_tick[position] = anchor->tick;
            parent[position] = next_open(parent, position + 1);
            position = parent[position];
        }
    }
}

static void observe_highs(const struct anchor *sorted, size_t size, uint32_t base,
                          uint32_t width, uint32_t *parent, uint64_t *high_tick) {
    for (uint32_t i = 0; i <= width; i++) {
        parent[i] = i;
    }
    for (size_t step = size; step > 0; step--) {
        const struct anchor *anchor = &sorted[step - 1];
        uint32_t first, last;
        if (!code_interval(anchor, base, base + width - 1, &first, &last)) {
            continue;
        }
        uint32_t position = next_open(parent, first - base);
        while (position <= last - base) {
            high_tick[position] = anchor->tick;
            parent[position] = next_open(parent, position + 1);
            position = parent[position];
        }
    }
}

int clock_choose(const struct anchor *anchors, size_t size, uint32_t min_code, uint32_t max_code,
                 uint64_t probe, uint32_t *winner) {
    const uint32_t width = max_code - min_code + 1;
    uint32_t *counts = calloc((size_t)width, sizeof(uint32_t));
    uint32_t *steps = calloc((size_t)width + 1, sizeof(uint32_t));
    uint32_t *parent = malloc(((size_t)width + 1) * sizeof(uint32_t));
    uint64_t *low_tick = malloc((size_t)width * sizeof(uint64_t));
    uint64_t *high_tick = malloc((size_t)width * sizeof(uint64_t));
    struct anchor *sorted = malloc((size ? size : 1) * sizeof(struct anchor));
    if (!counts || !steps || !parent || !low_tick || !high_tick || !sorted) {
        free(counts); free(steps); free(parent); free(low_tick); free(high_tick); free(sorted);
        return -1;
    }

    for (size_t i = 0; i < size; i++) {
        sorted[i] = anchors[i];
        uint32_t first, last;
        if (!code_interval(&anchors[i], min_code, max_code, &first, &last)) {
            continue;
        }
        const uint32_t offset = first - min_code;
        steps[offset]++;
        steps[last - min_code + 1]--;
    }
    uint32_t running = 0;
    uint32_t best_support = 0;
    for (uint32_t index = 0; index < width; index++) {
        running += steps[index];
        counts[index] = running;
        if (running > best_support) {
            best_support = running;
        }
    }

    *winner = min_code;
    if (probe == 0 || best_support == 0) {
        for (uint32_t index = 0; index < width; index++) {
            if (counts[index] == best_support) {
                *winner = min_code + index;
                break;
            }
        }
    } else {
        qsort(sorted, size, sizeof(struct anchor), by_tick);
        observe_lows(sorted, size, min_code, width, parent, low_tick);
        observe_highs(sorted, size, min_code, width, parent, high_tick);
        int found = 0;
        for (uint32_t index = 0; index < width; index++) {
            if (counts[index] == best_support &&
                low_tick[index] <= probe && probe <= high_tick[index]) {
                *winner = min_code + index;
                found = 1;
                break;
            }
        }
        if (!found) {
            for (uint32_t index = 0; index < width; index++) {
                if (counts[index] == best_support) {
                    *winner = min_code + index;
                    break;
                }
            }
        }
    }

    free(counts); free(steps); free(parent); free(low_tick); free(high_tick); free(sorted);
    return (int)best_support;
}
