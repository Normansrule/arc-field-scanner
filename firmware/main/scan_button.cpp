#include "scan_button.h"

#include "driver/gpio.h"
#include "esp_timer.h"
#include "pins.h"

namespace scanbtn {

static constexpr uint32_t DEBOUNCE_MS = 25;
static bool s_stable = false, s_last_raw = false;
static uint32_t s_change_ms = 0, s_down_ms = 0;

static uint32_t now_ms() { return (uint32_t)(esp_timer_get_time() / 1000); }

void begin() {
    gpio_config_t c = {};
    c.pin_bit_mask = 1ULL << PIN_SCAN_BTN;
    c.mode = GPIO_MODE_INPUT;
    c.pull_up_en = GPIO_PULLUP_ENABLE;
    c.pull_down_en = GPIO_PULLDOWN_DISABLE;
    c.intr_type = GPIO_INTR_DISABLE;
    gpio_config(&c);
    s_last_raw = s_stable = gpio_get_level((gpio_num_t)PIN_SCAN_BTN) == 0;
    s_change_ms = now_ms();
}

State poll() {
    const uint32_t t = now_ms();
    const bool raw = gpio_get_level((gpio_num_t)PIN_SCAN_BTN) == 0;
    if (raw != s_last_raw) {
        s_last_raw = raw;
        s_change_ms = t;
    }
    State st{s_stable, false, false, 0};
    if (raw != s_stable && t - s_change_ms >= DEBOUNCE_MS) {
        s_stable = raw;
        st.held = raw;
        st.pressed = raw;
        st.released = !raw;
        if (raw) s_down_ms = t;
    }
    st.held_ms = s_stable ? t - s_down_ms : 0;
    return st;
}

}  // namespace scanbtn
