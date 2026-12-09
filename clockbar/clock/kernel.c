#include <stdint.h>
#include <stdlib.h>
#include <stddef.h>

struct anchor {
    uint64_t tick;
    uint64_t min_time;
    uint64_t max_time;
};

static int accepts(const struct anchor *anchor, uint32_t code) {
    const double projected = (double)anchor->tick * code;
    return (double)anchor->min_time <= projected && projected <= (double)anchor->max_time;
}

int clock_choose(const struct anchor *anchors, size_t size, uint32_t min_code, uint32_t max_code,
                 uint32_t *winner) {
    int best_support = 0;
    *winner = min_code;
    for (uint32_t code = min_code; code <= max_code; code++) {
        int count = 0;
        for (size_t i = 0; i < size; i++) {
            count += accepts(&anchors[i], code);
        }
        if (count > best_support) {
            best_support = count;
            *winner = code;
        }
    }
    return best_support;
}
