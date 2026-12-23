// Hold-to-scan button: a 12 mm MOMENTARY push button on the left side of the handle top, wired
// GPIO -> button -> GND (internal pull-up + optional 10 kOhm external). Pressed = LOW.
#pragma once
#include <stdint.h>

namespace scanbtn {
void begin();
// Debounced state; call often (every loop pass). Edges are reported once.
struct State {
    bool held;      // currently pressed (debounced)
    bool pressed;   // went down since the last call
    bool released;  // went up since the last call
    uint32_t held_ms;
};
State poll();
}  // namespace scanbtn
