// ARC Field Scanner audio engine. See audio.h for the safety cap and docs/AUDIO.md for the sounds.
//
// One FreeRTOS task renders 16-bit samples at 22.05 kHz into the I2S DMA buffers. Control comes in
// through a queue, so play() and scan_loop() never block the UI or the detector. When nothing has
// sounded for ~1 s the task writes a short silence and disables the channel: with BCLK stopped the
// MAX98357A drops to standby (about 0.34 mA, datasheet), so the amp needs no shutdown wire.

#include "audio.h"

#include <math.h>
#include <string.h>

#include "driver/i2s_std.h"
#include "esp_log.h"
#include "esp_random.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "pins.h"
#include "sdkconfig.h"

namespace audio {

static const char *TAG = "audio";
static constexpr int RATE = 22050;
static constexpr int BLOCK = 256;                // frames per write, ~11.6 ms
static constexpr float AUDIO_CAP = 0.25f;        // -12 dBFS hard cap (speaker safety, audio.h)
static constexpr float TWO_PI = 6.2831853f;
static constexpr int IDLE_STOP_BLOCKS = 90;      // ~1 s of silence, then the clock stops

enum Wave : uint8_t { SINE, TRI, SQUARE, NOISE, REST };
struct Seg {
    float f0, f1;  // start / end frequency (Hz), linear glide
    uint16_t ms;
    uint8_t wave;
    float vol;     // 0..1 of the capped level
};

// ---- the sounds (original; tuned by ear on the bench, adjust freely) -------------------------
static const Seg BOOT[] = {{220, 440, 120, TRI, 0.7f}, {660, 660, 70, SINE, 0.6f}, {990, 990, 150, SINE, 0.6f}};
static const Seg TAP[] = {{1800, 1600, 22, SINE, 0.45f}};
static const Seg SCAN_START[] = {{300, 1200, 220, SINE, 0.8f}, {1200, 1200, 50, TRI, 0.5f}};
static const Seg FOUND[] = {{880, 880, 90, SINE, 0.8f}, {1175, 1175, 90, SINE, 0.8f}, {1568, 1568, 240, SINE, 0.85f}};
static const Seg NOTHING[] = {{440, 440, 110, TRI, 0.7f}, {0, 0, 40, REST, 0}, {330, 330, 170, TRI, 0.7f}};
static const Seg ABORT[] = {{900, 180, 280, SINE, 0.7f}};
static const Seg ERROR_[] = {{160, 160, 120, SQUARE, 0.35f}, {0, 0, 60, REST, 0}, {160, 160, 180, SQUARE, 0.35f}};

struct Seq {
    const Seg *seg;
    uint8_t n;
};
static Seq seq_for(Sfx s) {
    switch (s) {
        case Sfx::Boot: return {BOOT, 3};
        case Sfx::Tap: return {TAP, 1};
        case Sfx::ScanStart: return {SCAN_START, 2};
        case Sfx::Found: return {FOUND, 3};
        case Sfx::Nothing: return {NOTHING, 3};
        case Sfx::Abort: return {ABORT, 1};
        case Sfx::Error: return {ERROR_, 3};
    }
    return {TAP, 1};
}

// ---- control -------------------------------------------------------------------------------
enum Cmd : uint8_t { PLAY, LOOP_ON, LOOP_OFF };
struct Msg {
    Cmd cmd;
    Sfx sfx;
};
static QueueHandle_t s_q = nullptr;
static i2s_chan_handle_t s_tx = nullptr;
static volatile float s_progress = 0.0f;
static volatile bool s_muted = false;
static float s_volume = CONFIG_ARC_AUDIO_VOLUME_PCT / 100.0f;

// ---- synth state (audio task only) -----------------------------------------------------------
struct OneShot {
    Seq seq{nullptr, 0};
    uint8_t idx = 0;
    uint32_t pos = 0;  // sample index in the current segment
    float phase = 0;
} s_one;

struct Loop {
    bool on = false;
    float level = 0;  // 0..1, faded in/out over ~60 ms
    float ph_hum = 0, ph_hum2 = 0, ph_lfo = 0, ph_ping = 0;
    uint32_t t = 0;   // samples since the loop started
} s_loop;

static inline float osc(uint8_t w, float ph) {
    switch (w) {
        case SINE: return sinf(ph);
        case TRI: { float x = ph / TWO_PI; return 4.0f * fabsf(x - floorf(x + 0.5f)) - 1.0f; }
        case SQUARE: return ph < TWO_PI / 2 ? 0.7f : -0.7f;
        case NOISE: return (float)(esp_random() & 0xFFFF) / 32768.0f - 1.0f;
        default: return 0.0f;
    }
}

static float next_oneshot() {
    if (!s_one.seq.seg) return 0.0f;
    const Seg &g = s_one.seq.seg[s_one.idx];
    const uint32_t len = (uint32_t)g.ms * RATE / 1000;
    const float t = (float)s_one.pos / (float)len;
    float v = 0.0f;
    if (g.wave != REST) {
        const float f = g.f0 + (g.f1 - g.f0) * t;
        s_one.phase += TWO_PI * f / RATE;
        if (s_one.phase >= TWO_PI) s_one.phase -= TWO_PI;
        // 4 ms attack, 12 ms release: no clicks at segment edges
        const float a = fminf(1.0f, s_one.pos / (0.004f * RATE));
        const float r = fminf(1.0f, (len - s_one.pos) / (0.012f * RATE));
        v = osc(g.wave, s_one.phase) * g.vol * a * r;
    }
    if (++s_one.pos >= len) {
        s_one.pos = 0;
        if (++s_one.idx >= s_one.seq.n) s_one.seq = {nullptr, 0};
    }
    return v;
}

static float next_loop() {
    const float target = s_loop.on ? 1.0f : 0.0f;
    s_loop.level += (target - s_loop.level) * (1.0f / (0.06f * RATE / 5.0f));  // ~60 ms glide
    if (s_loop.level < 0.0005f && !s_loop.on) {
        s_loop.level = 0;
        return 0.0f;
    }
    // low hum with a slow wobble, plus a sonar ping every 700 ms that rises with progress
    s_loop.ph_lfo += TWO_PI * 5.0f / RATE;
    if (s_loop.ph_lfo >= TWO_PI) s_loop.ph_lfo -= TWO_PI;
    const float wob = 1.0f + 0.03f * sinf(s_loop.ph_lfo);
    s_loop.ph_hum += TWO_PI * 96.0f * wob / RATE;
    if (s_loop.ph_hum >= TWO_PI) s_loop.ph_hum -= TWO_PI;
    s_loop.ph_hum2 += TWO_PI * 192.5f * wob / RATE;
    if (s_loop.ph_hum2 >= TWO_PI) s_loop.ph_hum2 -= TWO_PI;
    float v = 0.22f * osc(TRI, s_loop.ph_hum) + 0.10f * sinf(s_loop.ph_hum2);
    const uint32_t period = RATE * 7 / 10;
    const uint32_t k = s_loop.t % period;
    const float fp = 900.0f + 700.0f * s_progress;
    s_loop.ph_ping += TWO_PI * fp / RATE;
    if (s_loop.ph_ping >= TWO_PI) s_loop.ph_ping -= TWO_PI;
    const float env = expf(-(float)k / (0.07f * RATE)) * fminf(1.0f, k / (0.003f * RATE));
    v += 0.55f * env * sinf(s_loop.ph_ping);
    s_loop.t++;
    return v * s_loop.level;
}

static void handle(const Msg &m) {
    switch (m.cmd) {
        case PLAY:
            s_one.seq = seq_for(m.sfx);
            s_one.idx = 0;
            s_one.pos = 0;
            break;
        case LOOP_ON:
            if (!s_loop.on) s_loop.t = 0;
            s_loop.on = true;
            break;
        case LOOP_OFF:
            s_loop.on = false;
            break;
    }
}

[[maybe_unused]] static void task(void *) {
    static int16_t buf[BLOCK * 2];  // stereo frames, the same sample in both slots
    bool running = false;
    int idle = 0;
    while (true) {
        Msg m;
        if (!running && xQueueReceive(s_q, &m, portMAX_DELAY) == pdTRUE) handle(m);  // sleep while stopped
        while (xQueueReceive(s_q, &m, 0) == pdTRUE) handle(m);
        const bool active = s_one.seq.seg != nullptr || s_loop.on || s_loop.level > 0.0f;
        if (!active) {
            if (++idle > IDLE_STOP_BLOCKS) {
                memset(buf, 0, sizeof buf);
                size_t w = 0;
                i2s_channel_write(s_tx, buf, sizeof buf, &w, pdMS_TO_TICKS(50));
                i2s_channel_disable(s_tx);
                running = false;
                idle = 0;
                continue;
            }
        } else {
            idle = 0;
        }
        if (!running) {
            if (i2s_channel_enable(s_tx) != ESP_OK) {
                vTaskDelay(pdMS_TO_TICKS(100));
                continue;
            }
            running = true;
        }
        const float g = s_muted ? 0.0f : AUDIO_CAP * s_volume * 32767.0f;
        for (int i = 0; i < BLOCK; i++) {
            float v = next_oneshot() + next_loop();
            v = fmaxf(-1.0f, fminf(1.0f, v));  // never beyond the cap
            const int16_t s = (int16_t)(v * g);
            buf[2 * i] = s;
            buf[2 * i + 1] = s;
        }
        size_t written = 0;
        i2s_channel_write(s_tx, buf, sizeof buf, &written, portMAX_DELAY);
    }
}

bool begin() {
#if !CONFIG_ARC_AUDIO_ENABLED
    ESP_LOGI(TAG, "audio disabled in menuconfig");
    return false;
#else
    i2s_chan_config_t chan = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_AUTO, I2S_ROLE_MASTER);
    chan.auto_clear = true;  // underrun sends silence, not the last buffer again
    if (i2s_new_channel(&chan, &s_tx, nullptr) != ESP_OK) {
        ESP_LOGE(TAG, "no free I2S channel");
        return false;
    }
    i2s_std_config_t cfg = {
        .clk_cfg = I2S_STD_CLK_DEFAULT_CONFIG(RATE),
        .slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_STEREO),
        .gpio_cfg =
            {
                .mclk = I2S_GPIO_UNUSED,
                .bclk = (gpio_num_t)PIN_I2S_BCLK,
                .ws = (gpio_num_t)PIN_I2S_LRC,
                .dout = (gpio_num_t)PIN_I2S_DOUT,
                .din = I2S_GPIO_UNUSED,
                .invert_flags = {.mclk_inv = false, .bclk_inv = false, .ws_inv = false},
            },
    };
    if (i2s_channel_init_std_mode(s_tx, &cfg) != ESP_OK) {
        ESP_LOGE(TAG, "I2S init failed");
        i2s_del_channel(s_tx);
        s_tx = nullptr;
        return false;
    }
    s_q = xQueueCreate(16, sizeof(Msg));
    // core 1, above the UI: rendering a block takes well under its 11.6 ms
    xTaskCreatePinnedToCore(task, "audio", 4096, nullptr, 8, nullptr, 1);
    ESP_LOGI(TAG, "I2S audio on BCLK %d LRC %d DIN %d, cap %.0f%% FS, volume %d%%", PIN_I2S_BCLK, PIN_I2S_LRC,
             PIN_I2S_DOUT, AUDIO_CAP * 100, CONFIG_ARC_AUDIO_VOLUME_PCT);
    return true;
#endif
}

static void send(Cmd c, Sfx s = Sfx::Tap) {  // no-op until begin() succeeded
    if (!s_q) return;
    Msg m{c, s};
    xQueueSend(s_q, &m, 0);
}

void play(Sfx s) { send(PLAY, s); }
void scan_loop(bool on) { send(on ? LOOP_ON : LOOP_OFF); }
void scan_progress(float p01) { s_progress = fmaxf(0.0f, fminf(1.0f, p01)); }
void set_muted(bool m) { s_muted = m; }
bool muted() { return s_muted; }

}  // namespace audio
