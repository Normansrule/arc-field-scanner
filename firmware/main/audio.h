// ARC Field Scanner audio: a tiny synthesiser on an I2S class-D amp (MAX98357A) and a 28 mm speaker.
// Every sound is generated in code (no sample files), so the flash cost is a few kB.
//
// Speaker safety: the 28 mm speaker is rated 0.25 W (0.5 W max). The amp at 5 V and its default
// 9 dB gain can put about 1.7 W into it at full scale, so every sample is capped at -12 dBFS
// (about 0.1 W worst case). Do not raise AUDIO_CAP in audio.cpp without a bigger speaker.
#pragma once
#include <stdint.h>

namespace audio {

enum class Sfx : uint8_t {
    Boot,       // power-on chirp
    Tap,        // touch click
    ScanStart,  // button pressed: rising power-up sweep (then the scan loop starts)
    Found,      // result with at least one object: rising three-note chime
    Nothing,    // result with no object above the threshold: two falling blips
    Abort,      // button released before a result: power-down slide
    Error,      // camera or detector failure: low double buzz
};

bool begin();                   // starts the I2S channel and the audio task; false = silent (logged)
void play(Sfx s);               // one-shot, non-blocking (queued)
void scan_loop(bool on);        // the scanning hum + sonar pings, while the button is held
void scan_progress(float p01);  // 0..1: the pings rise in pitch as the estimate fills
void set_muted(bool m);         // SOUND button; stored by the caller
bool muted();

}  // namespace audio
