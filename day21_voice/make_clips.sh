#!/usr/bin/env bash
# Make the 5 test clips on a Mac with the built-in `say` voices, as 16 kHz mono WAV.
# Synthetic voices are cleaner than real speech: also record yourself and group-mates
# (Voice Memos -> share as .m4a -> put in data/clips/ and add a line to data/clips.json).
set -euo pipefail
mkdir -p "$(dirname "$0")/data/clips"   # git does not keep empty folders
cd "$(dirname "$0")/data/clips"
mk() { say -v "$1" -o tmp.aiff "$3" && afconvert -f WAVE -d LEI16@16000 -c 1 tmp.aiff "$2" && rm tmp.aiff && echo "made $2"; }
mk Samantha en_ventilator_o2.wav "The ventilator is showing O2 supply fail. What should we do first?"
mk Samantha en_pump_blocked.wav "The drip pump says blocked but the tubing is totally fine."
mk Rishi    en_monitor_flicker.wav "The bedside monitor screen starts flickering after it has been on for a while."
if say -v '?' | grep -qi "ta_IN"; then
  TAMIL_VOICE=$(say -v '?' | grep -i "ta_IN" | head -1 | awk '{print $1}')
  mk "$TAMIL_VOICE" ta_ventilator_battery.wav "வென்டிலேட்டர் புது பேட்டரி எவ்வளவு நேரம் ஓடும்?"
else
  echo "No Tamil voice installed (System Settings > Accessibility > Spoken Content > Manage Voices > Tamil)."
  echo "Or record ta_ventilator_battery.wav yourself."
fi
mk Rishi mix_pump_latch.wav "Pump door latch odanji pochu, use pannalama?"
echo "Tip: the Tanglish clip sounds far more natural if a Tamil speaker records it."
