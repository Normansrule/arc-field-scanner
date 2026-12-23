# Safety

This build combines a lithium-ion cell, a boost converter, hand soldering and a closed plastic case. Read this before Stage 4 of the [build guide](BUILD_GUIDE.md).

## Battery
- Use a **protected** 1S 3.7 V lithium-ion pack (reference: Adafruit #354, 4400 mAh, ~69 × 37 × 18 mm). Keep its factory protection circuit, wrapper and leads. Do not cut into the wrapper or solder to the cells.
- Check the battery plug's polarity against the charger's **+** marking before you plug it in: JST-PH leads are not wired the same way by every maker.
- Never connect the raw cell to the ESP32 **3V3** or **5V** pins. The battery goes to the charger's battery connector only.
- Keep the charger, screw tips, solder points and anything sharp off the battery wrapper. The cradle ribs are foam-lined for this reason.
- Stop and isolate the pack (outdoors, on a non-flammable surface) if it swells, smells, hisses or gets hot.

## Charger (candidate part, not yet validated)
The Adafruit #6106 board (bq25185 charger + TPS61023 5 V boost) is a **candidate** until you have measured it in this build:
- rated 5 V output at 1 A maximum;
- its boost converter **cannot switch on into a high load — it stalls above about 200 mA at start-up**;
- a fixed **6 hour** charge safety timer (a 4400 mAh cell at the default 1 A charge rate is close to that limit);
- EN pulled low disables the 5 V output.

The power simulation ([power_sim.md](validation/power_sim.md), estimates only) puts the switch-on load at about 190 mA typical with the backlight wired to power, above 200 mA in about 1 start in 4. The backlight is the biggest part of it. That is why the default build switches the backlight from GPIO6 (its own driver with a 100 kΩ pull-down, or the BC327 fallback): the firmware keeps it dark through boot and fades it up afterwards, and the estimate drops to about 105 mA. Peak load in use (Wi-Fi burst, bright screen, camera) is estimated at about 510 mA, under the 1 A rating.

Measure start-up, peak current (Wi-Fi + detection + backlight), restart behaviour and board temperature. **A firmware delay is not proof that inrush is solved.** Don't reflexively add a big capacitor (the old 470 µF part is deliberately *not* in this design) and never defeat a protection feature. If the board fails these tests, use a re-engineered replacement and update [BOM.md](BOM.md).

## Charging
- Charge only through the **charger's** USB-C port on the back of the scanner, with any 5 V USB charger. Switch the scanner **off** to charge: the boost is then idle and all the input current goes to the battery.
- From empty at the default 1 A rate, expect roughly 5 hours. The charger stops after **6 hours** whatever happens (a fixed safety timer). If it stops before full, unplug and plug it back in to start a new cycle. Don't cut the 500 mA jumper: at half the rate a 4400 mAh pack can't finish inside the timer.
- The charge chip is linear, so it can give off up to about 2 W while charging a flat pack. **Watch the first full charge with the case open**, and the second with it closed: the back of the arc around the charging port should stay below about 45 °C on the outside (comfortable to hold). If it runs hotter, print the shells in PETG (softens about 20 °C higher than PLA; same two colours) and charge with the scanner standing on its bottom bar in open air.
- Never charge unattended until you have watched a full charge in the closed case.

## Power switch
The 12 mm latching button connects the charger's **EN** to GND through its **normally-closed** contact: **pushed in = output ON, out = output OFF** ([WIRING.md](WIRING.md)). This is the charger enable, not the ESP32 reset/EN pin. It may not isolate every path — for example, power fed back through the ESP32's USB port.

## Scan button and audio amp
- The scan button only pulls GPIO1 to GND. Never wire it to 3V3 or 5 V.
- The amp takes 5 V from the soldered B5V splice, not from the breadboard or the 3V3 pin. Its SD pin is pulled up to that 5 V on the board, so it is never connected to a GPIO.
- The 28 mm speaker is rated 0.25 W. The firmware caps the level at −12 dBFS (about 0.1 W); do not raise the cap without a bigger speaker ([AUDIO.md](AUDIO.md)).

## Breadboard hub
- The breadboard carries **only** 3V3 from the ESP32 regulator, logic signals and one GND reference strip (column 17) for low-current experiments. Never plug 5 V, the battery or a module's main ground into it; those stay on the soldered, heat-shrunk splices. `tools/build_mfg.py` refuses a wire list that breaks this.
- Power off (button out, RUN unplugged) before you re-plug anything on the breadboard.
- Resistor legs and loose jumper ends must not touch the ESP32 or charger boards when you close the case.

## Programming sequence (every time)
1. Turn the scanner **off** with the button.
2. Disconnect the **charging** USB-C cable.
3. Unplug the **RUN** two-pin pigtail (isolates the charger's 5 V from the ESP32).
4. Only then connect the computer's data-capable USB-C cable to the **ESP32**.

Reverse the order afterwards. Charge only through the **charger's** USB-C socket, never the ESP32's.

## Mains and enclosure
- Use a normal 5 V USB charger for charging.
- The case is enclosed, **not waterproof**. It has no Ingress Protection (IP) rating; keep it dry.
- Do not close the case over a pinched wire. Fully wired halves must close by hand before any screw (Stage 3).
- First closed-case runs are **monitored** (Stage 6). Never leave it charging unattended until you have.

## Soldering and tools
Ventilate flux fumes, wear eye protection when clipping leads, unplug everything before soldering near the battery leads, and insulate every splice with heat-shrink.
