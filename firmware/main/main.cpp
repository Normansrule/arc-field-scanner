// ARC Field Scanner — firmware entry point.
//
// Stage 4 (default build): COMMISSION_CAPTURE_ONLY — display, touch calibration,
//   camera image and orientation. No model is loaded.
// Stage 5: set CONFIG_ARC_COMMISSION_CAPTURE_ONLY=n → aim, then PRESS AND HOLD the side
//   button: a still is captured and object detection runs ON the ESP32-S3 while the scan
//   sound plays. Scanning happens ONLY while the button is held; release stops it (and keeps
//   the last finished result). Tap a box, tap LEARN for a Wikipedia intro (cached, with QR /
//   Google fallbacks). Wi-Fi is used for the article lookup only and is switched off before
//   every detection.
//
// Latency: Espressif lists ~6.2 s for the model alone on an ESP32-S3; the full
// capture → decode → detect → draw path on this device is slower and UNMEASURED.
// This is a still-photo scanner, not live video recognition.

#include <Arduino.h>

#include <algorithm>

#include "audio.h"
#include "camera.h"
#include "coco_labels.h"
#include "detector.h"
#include "display.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "nvs.h"
#include "nvs_flash.h"
#include "scan_button.h"
#include "sdkconfig.h"
#include "ui.h"
#include "wiki.h"

static const char *TAG = "arc22";

static void free_jpeg(uint8_t *&p) {
    if (p) heap_caps_free(p);
    p = nullptr;
}

[[maybe_unused]] static uint32_t now_ms() { return (uint32_t)(esp_timer_get_time() / 1000); }

// sound on/off survives a power cycle
[[maybe_unused]] static bool load_muted() {
    nvs_handle_t h;
    uint8_t v = 0;
    if (nvs_open("arc", NVS_READONLY, &h) == ESP_OK) {
        nvs_get_u8(h, "muted", &v);
        nvs_close(h);
    }
    return v != 0;
}
[[maybe_unused]] static void save_muted(bool m) {
    nvs_handle_t h;
    if (nvs_open("arc", NVS_READWRITE, &h) == ESP_OK) {
        nvs_set_u8(h, "muted", m ? 1 : 0);
        nvs_commit(h);
        nvs_close(h);
    }
}

// --------------------------------------------------------------------------
// Stage 4 — commissioning
// --------------------------------------------------------------------------
#if CONFIG_ARC_COMMISSION_CAPTURE_ONLY
static void page_display() {
    lcd.fillScreen(TFT_BLACK);
    ui::header("1/3 DISPLAY + ORIENTATION");
    const uint16_t bars[] = {TFT_WHITE, TFT_YELLOW, TFT_CYAN, TFT_GREEN, TFT_MAGENTA, TFT_RED, TFT_BLUE, TFT_BLACK};
    for (int i = 0; i < 8; i++) lcd.fillRect(i * 40, 40, 40, 120, bars[i]);
    lcd.fillTriangle(160, 180, 120, 240, 200, 240, 0x2E7F);
    lcd.fillRect(150, 240, 20, 50, 0x2E7F);
    lcd.setFont(&fonts::FreeSans9pt7b);
    lcd.setTextColor(TFT_WHITE, TFT_BLACK);
    lcd.setTextDatum(textdatum_t::middle_center);
    lcd.drawString("Arrow must point to the TOP of the scanner.", 160, 310);
    lcd.drawString("Bars: white yellow cyan green magenta red blue.", 160, 335);
    lcd.drawString("Wrong? change ARC_LCD_ROTATION / invert / rgb_order.", 160, 360);
    ui::buttons("RECAL", "NEXT", nullptr, true, false);
}

static void page_touch() {
    lcd.fillScreen(TFT_BLACK);
    ui::header("2/3 TOUCH - draw anywhere");
    ui::buttons("CLEAR", "NEXT", nullptr, true, false);
}

static void run_commission(const CamStatus &cs) {
    int page = 0, x, y;
    page_display();
    while (page == 0) {
        if (!ui::wait_touch(&x, &y, 60000)) continue;
        int b = ui::hit_button(x, y);
        if (b == 0) {
            display_begin(true);
            page_display();
        } else if (b == 1) {
            page = 1;
        }
    }
    page_touch();
    while (page == 1) {
        int32_t tx, ty;
        if (lcd.getTouch(&tx, &ty)) {
            int b = ui::hit_button(tx, ty);
            if (b == 0) {
                page_touch();
                delay(250);
            } else if (b == 1) {
                page = 2;
            } else if (ty < ui::BTN_Y - 4) {
                lcd.fillCircle(tx, ty, 3, 0x2E7F);
                char s[32];
                snprintf(s, sizeof s, "x=%3ld y=%3ld", (long)tx, (long)ty);
                lcd.setFont(&fonts::Font2);
                lcd.setTextColor(TFT_WHITE, TFT_BLACK);
                lcd.setTextDatum(textdatum_t::top_left);
                lcd.drawString(s, 8, 34);
            }
        }
        delay(5);
    }
    lcd.fillScreen(TFT_BLACK);
    char s[96];
    snprintf(s, sizeof s, "3/3 CAMERA  SPI %s  I2C %s (%02X/%02X)", cs.spi_ok ? "OK" : "FAIL",
             cs.sensor_ok ? "OK" : "FAIL", cs.vid, cs.pid);
    ESP_LOGI(TAG, "%s", s);
    bool frozen = false;
    uint32_t frames = 0, t0 = millis();
    ui::buttons("FREEZE", "RECAL", nullptr, true, false);
    while (true) {
        if (cs.spi_ok && cs.sensor_ok && !frozen) {
            uint8_t *jpg = nullptr;
            size_t len = 0;
            if (camera_capture_jpeg(&jpg, &len)) {
                ui::image(jpg, len);
                frames++;
                char st[80];
                snprintf(st, sizeof st, "JPEG %u B  %.1f fps  PSRAM free %u k", (unsigned)len,
                         frames * 1000.0f / (millis() - t0 + 1), (unsigned)(heap_caps_get_free_size(MALLOC_CAP_SPIRAM) / 1024));
                ui::status(st);
            } else {
                ui::status("capture failed - see serial log", TFT_RED);
            }
            free_jpeg(jpg);
        } else if (!(cs.spi_ok && cs.sensor_ok)) {
            ui::status(s, TFT_RED);
            delay(500);
        }
        lcd.setFont(&fonts::FreeSans9pt7b);
        lcd.setTextColor(TFT_WHITE, TFT_BLACK);
        lcd.setTextDatum(textdatum_t::middle_left);
        lcd.drawString("Image upright? Same way round as the scene?", 6, 290);
        lcd.drawString("If flipped: ARC_CAM_FLIP_180 / ARC_LCD_ROTATION.", 6, 312);
        lcd.drawString("Hold the SIDE button: you hear the scan sound", 6, 334);
        lcd.drawString("and see PRESSED below (button + audio test).", 6, 356);
        lcd.drawString("All good -> ARC_COMMISSION_CAPTURE_ONLY=n (stage 5).", 6, 378);
        {
            scanbtn::State b = scanbtn::poll();
            if (b.pressed) {
                audio::play(audio::Sfx::ScanStart);
                audio::scan_loop(true);
            }
            if (b.released) {
                audio::scan_loop(false);
                audio::play(audio::Sfx::Found);
            }
            lcd.setTextColor(b.held ? TFT_BLACK : 0xBDF7, b.held ? 0x2E7F : TFT_BLACK);
            lcd.drawString(b.held ? "  SCAN BUTTON: PRESSED  " : "  SCAN BUTTON: released ", 6, 400);
        }
        int32_t tx, ty;
        if (lcd.getTouch(&tx, &ty)) {
            int b = ui::hit_button(tx, ty);
            if (b == 0) {
                frozen = !frozen;
                ui::buttons(frozen ? "LIVE" : "FREEZE", "RECAL", nullptr, true, false);
            } else if (b == 1) {
                display_begin(true);
                lcd.fillScreen(TFT_BLACK);
                ui::buttons("FREEZE", "RECAL", nullptr, true, false);
            }
            delay(300);
        }
    }
}
#endif

// --------------------------------------------------------------------------
// Stage 5 — scanner
// --------------------------------------------------------------------------
#if !CONFIG_ARC_COMMISSION_CAPTURE_ONLY
// Hold-to-scan. Detection runs in its own task (core 1) so the UI, the button and the scan sound
// stay live during the several seconds of inference. The main loop is a small state machine:
//
//   AIM      live preview. Button DOWN -> capture a still, start detection, start the scan sound.
//   SCANNING button held. Progress bar + breathing reticle + rising sonar pings. A result that
//            arrives while still held is shown (chime) and the next frame is scanned straight away.
//            Button UP -> stop the sound; keep the last finished result (RESULT) or, if none
//            finished yet, play the power-down sound and go back to AIM (that scan is discarded).
//   RESULT   tap a box or row, LEARN for Wikipedia, AIM to go back. Button DOWN -> scan again.
//
// Nothing is ever scanned while the button is up. An inference already running when the button
// is released cannot be interrupted (esp-dl runs to the end); its result is thrown away.
static bool s_dim = false;

struct Job {
    const uint8_t *jpg;
    size_t len;
    uint32_t id;
};
struct Done {
    DetectResult r;
    uint32_t id;
};
static QueueHandle_t s_jobs = nullptr, s_done = nullptr;

static void detect_worker(void *) {
    const float thr = CONFIG_ARC_SCORE_THRESHOLD_PCT / 100.0f;
    Job j;
    while (true) {
        if (xQueueReceive(s_jobs, &j, portMAX_DELAY) != pdTRUE) continue;
        Done d;
        d.id = j.id;
        d.r = detector_run(j.jpg, j.len, thr, CONFIG_ARC_MAX_DETECTIONS);
        xQueueSend(s_done, &d, portMAX_DELAY);
    }
}

enum class St { Aim, Scanning, Result };

static void aim_screen() {
    lcd.fillScreen(TFT_BLACK);
    ui::hold_hint(audio::muted());
    ui::buttons(audio::muted() ? "SOUND" : "MUTE", nullptr, "DIM", false, display_has_backlight_control());
}

static void result_screen(const uint8_t *still, size_t len, const DetectResult &r, int selected) {
    lcd.fillScreen(TFT_BLACK);
    ui::image(still, len);
    ui::boxes(r, selected);
    ui::result_list(r, selected);
    char st[64];
    if (!r.ok) {
        ui::status("Detection failed - see serial log", TFT_RED);
    } else if (selected >= 0) {
        snprintf(st, sizeof st, "Selected: %s - tap LEARN", coco_label(r.det[selected].category).name);
        ui::status(st, 0x2E7F);
    } else {
        snprintf(st, sizeof st, "%d found  detect %u ms - tap one", r.count, (unsigned)r.infer_ms);
        ui::status(st, 0x2E7F);
    }
    ui::buttons("AIM", "LEARN", "DIM", selected >= 0, display_has_backlight_control());
}

static void show_article_flow(int cat) {
    ui::status("Looking up (Wi-Fi on for this only)...", TFT_YELLOW);
    WikiResult w = wiki_lookup(cat);
    int x, y;
    if (!w.ok) {
        ui::qr(wiki_url(cat), (std::string("Offline: ") + w.error).c_str());
    } else {
        ui::article(w, cat);
    }
    while (true) {
        if (!ui::wait_touch(&x, &y, 120000)) return;
        int b = ui::hit_button(x, y);
        if (b == 0) return;
        if (b == 1) ui::qr(wiki_url(cat), "Wikipedia");
        if (b == 2) ui::qr(google_url(cat), "Google search");
    }
}

static void run_scanner() {
    s_jobs = xQueueCreate(1, sizeof(Job));
    s_done = xQueueCreate(1, sizeof(Done));
    xTaskCreatePinnedToCore(detect_worker, "detect", 16384, nullptr, 2, nullptr, 1);

    St st = St::Aim;
    uint8_t *inflight = nullptr;  // still being detected (owned here, freed when its result returns)
    size_t inflight_len = 0;
    uint32_t next_id = 1, waiting_id = 0;  // waiting_id = the job whose result we still want
    bool busy = false;                     // the worker has a job (possibly an abandoned one)
    uint8_t *shown = nullptr;              // still of the last finished result
    size_t shown_len = 0;
    DetectResult last;
    bool have_result = false;
    int selected = -1;
    uint32_t est_ms = 7000, scan_t0 = 0, last_draw = 0, frame = 0;

    auto start_job = [&]() -> bool {
        uint8_t *jpg = nullptr;
        size_t len = 0;
        if (!camera_capture_jpeg(&jpg, &len)) return false;
        if (!have_result) {
            ui::image(jpg, len);
            ui::reticle(0, true);
        }
        wifi_off();  // never run inference with the radio up
        inflight = jpg;
        inflight_len = len;
        waiting_id = next_id++;
        Job j{jpg, len, waiting_id};
        xQueueSend(s_jobs, &j, portMAX_DELAY);
        busy = true;
        scan_t0 = now_ms();
        return true;
    };

    auto begin_scan = [&]() {
        st = St::Scanning;
        scan_t0 = now_ms();
        have_result = false;
        selected = -1;
        audio::play(audio::Sfx::ScanStart);
        audio::scan_loop(true);
        lcd.fillScreen(TFT_BLACK);
        ui::buttons("HOLD", nullptr, nullptr, false, false);
        ui::status("SCANNING - keep holding", 0x2E7F);
        if (!busy && !start_job()) {
            audio::scan_loop(false);
            audio::play(audio::Sfx::Error);
            ui::status("Capture failed - check camera wiring", TFT_RED);
            st = St::Aim;
        }
    };

    aim_screen();
    while (true) {
        scanbtn::State b = scanbtn::poll();

        // 1) a finished detection?
        Done d;
        if (xQueueReceive(s_done, &d, 0) == pdTRUE) {
            busy = false;
            uint8_t *buf = inflight;
            size_t blen = inflight_len;
            inflight = nullptr;
            if (d.r.ok) est_ms = d.r.decode_ms + d.r.infer_ms + 250;
            if (d.id == waiting_id && st == St::Scanning && b.held) {
                free_jpeg(shown);
                shown = buf;
                shown_len = blen;
                last = d.r;
                have_result = true;
                selected = (last.ok && last.count == 1) ? 0 : -1;
                audio::play(!last.ok ? audio::Sfx::Error : last.count ? audio::Sfx::Found : audio::Sfx::Nothing);
                ui::image(shown, shown_len);
                ui::boxes(last, selected);
                ui::result_list(last, selected);
                ui::buttons("HOLD", nullptr, nullptr, false, false);
                ui::status("Rescanning - release to keep this result", 0x2E7F);
                if (!start_job()) ui::status("Capture failed - release to keep the result", TFT_RED);
            } else {
                free_jpeg(buf);  // abandoned scan: the button was released before it finished
            }
            waiting_id = 0;
        }

        switch (st) {
            case St::Aim: {
                uint8_t *jpg = nullptr;
                size_t len = 0;
                if (!busy && camera_capture_jpeg(&jpg, &len, 1500)) {
                    ui::image(jpg, len);
                    ui::reticle(0, false);
                }
                free_jpeg(jpg);
                b = scanbtn::poll();  // the capture above takes a moment: look again
                if (b.pressed || b.held) {
                    begin_scan();
                    continue;
                }
                break;
            }
            case St::Scanning: {
                if (!busy && !have_result && !start_job()) {
                    audio::scan_loop(false);
                    audio::play(audio::Sfx::Error);
                    ui::status("Capture failed - check camera wiring", TFT_RED);
                    st = St::Aim;
                    break;
                }
                const uint32_t t = now_ms();
                if (t - last_draw > 90) {
                    last_draw = t;
                    const uint32_t el = t - scan_t0;
                    const float p = std::min(0.97f, (float)el / (float)est_ms);
                    audio::scan_progress(p);
                    if (!have_result) ui::reticle(++frame, true);
                    ui::scan_bar(p, el < est_ms ? est_ms - el : 0, have_result);
                }
                if (!b.held) {  // released: stop scanning now
                    audio::scan_loop(false);
                    waiting_id = 0;  // whatever is still running is thrown away
                    if (have_result) {
                        audio::play(audio::Sfx::Tap);
                        st = St::Result;
                        result_screen(shown, shown_len, last, selected);
                    } else {
                        audio::play(audio::Sfx::Abort);
                        st = St::Aim;
                        aim_screen();
                        ui::status("Released early - hold until the chime", TFT_YELLOW);
                    }
                }
                break;
            }
            case St::Result:
                if (b.pressed) {
                    begin_scan();
                    continue;
                }
                break;
        }

        // 2) touch (not while scanning: the hand is on the button)
        int32_t tx, ty;
        if (st == St::Scanning || !lcd.getTouch(&tx, &ty)) {
            delay(5);
            continue;
        }
        int hit = ui::hit_button(tx, ty);
        if (st == St::Aim) {
            if (hit == 0) {
                audio::set_muted(!audio::muted());
                save_muted(audio::muted());
                audio::play(audio::Sfx::Tap);
                aim_screen();
            } else if (hit == 2 && display_has_backlight_control()) {
                s_dim = !s_dim;
                display_set_dim(s_dim);
            }
        } else if (st == St::Result) {
            if (hit == 0) {  // AIM
                audio::play(audio::Sfx::Tap);
                st = St::Aim;
                aim_screen();
            } else if (hit == 1 && selected >= 0) {  // LEARN
                audio::play(audio::Sfx::Tap);
                show_article_flow(last.det[selected].category);
                result_screen(shown, shown_len, last, selected);
            } else if (hit == 2 && display_has_backlight_control()) {
                s_dim = !s_dim;
                display_set_dim(s_dim);
            } else if (ty < ui::BTN_Y) {
                int h = ui::hit_detection(last, tx, ty);
                if (h >= 0) {
                    audio::play(audio::Sfx::Tap);
                    selected = h;
                    result_screen(shown, shown_len, last, selected);
                }
            }
        }
        while (lcd.getTouch(&tx, &ty)) delay(10);  // debounce: wait for release
    }
}
#endif

extern "C" void app_main(void) {
    esp_err_t err = nvs_flash_init();
    if (err == ESP_ERR_NVS_NO_FREE_PAGES || err == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        nvs_flash_erase();
        nvs_flash_init();
    }
    initArduino();
    ESP_LOGI(TAG, "ARC Field Scanner firmware, PSRAM %u KB free",
             (unsigned)(heap_caps_get_free_size(MALLOC_CAP_SPIRAM) / 1024));
    display_begin(false);
    scanbtn::begin();
    audio::begin();
    audio::set_muted(load_muted());
    audio::play(audio::Sfx::Boot);
    CamStatus cs = camera_begin();
#if CONFIG_ARC_COMMISSION_CAPTURE_ONLY
    run_commission(cs);
#else
    if (!(cs.spi_ok && cs.sensor_ok)) {
        ui::status("Camera not found - rebuild in commissioning mode", TFT_RED);
        audio::play(audio::Sfx::Error);
    }
    wifi_off();
    run_scanner();
#endif
}
