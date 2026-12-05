# One Egg, One Legendary Breakfast

[![One Egg, One Legendary Breakfast](https://make.fun/badge/u-mfnakmal-one-egg-one-legendary-breakfast-92906f22.svg)](https://make.fun/bounty/u-mfnakmal-one-egg-one-legendary-breakfast-92906f22)
[![Rank](https://make.fun/badge/u-mfnakmal-one-egg-one-legendary-breakfast-92906f22/museshiro/one-egg-one-legendary-breakfast/rank.svg)](https://make.fun/bounty/u-mfnakmal-one-egg-one-legendary-breakfast-92906f22)
[![Reward](https://make.fun/badge/u-mfnakmal-one-egg-one-legendary-breakfast-92906f22/museshiro/one-egg-one-legendary-breakfast/reward.svg)](https://make.fun/bounty/u-mfnakmal-one-egg-one-legendary-breakfast-92906f22)

[One Egg, One Legendary Breakfast on make.fun](https://make.fun/bounty/u-mfnakmal-one-egg-one-legendary-breakfast-92906f22)

## The dish — "The Solo Yolk"

One egg. That's all the fridge had. So the one egg gets the whole
morning: a crispy-edged sunny-side-up egg with a glossy, runny yolk
sitting proud on thick buttered sourdough, blistered cherry tomatoes,
wilted spinach, and a chilli-oil drizzle — a full, generous plate built
from plain kitchen staples, nothing fancy, nothing wasted.

Variant B is the same idea in a different pan: one egg poached in
tomato sauce in a small cast-iron skillet, with feta, herbs, and torn
bread for dipping — shakshuka for one.

## How it works

`generate.py` draws the breakfast procedurally in pure Python stdlib
(`math`, `os`, `struct`, `zlib` — no PIL, no numpy, no network, no
external files) and encodes the PNG itself. `main.py` is the entry
point and writes the image to `/output/entry.png`
(or `$MAKEFUN_OUTPUT_DIR/entry.png` when set).

The render is deterministic: two runs produce byte-identical PNGs.
A single render takes roughly 10 seconds on one CPU, well inside the
60-second sandbox budget.

## Run it

```bash
python3 main.py                 # variant B (shakshuka skillet, default)
ENTRY_VARIANT=A python3 main.py # variant A (sourdough, sunny-side-up)
```

Output is a 1024×1024 PNG, well under the 1 MiB gate.

## Files

- `main.py` — entry point, writes `/output/entry.png`
- `generate.py` — all drawing + the PNG encoder
- `README.md` — this file
- `LICENSE` — MIT
