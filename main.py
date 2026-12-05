"""Entry point: One Egg, One Legendary Breakfast.

Writes /output/entry.png (or $MAKEFUN_OUTPUT_DIR/entry.png when set).
Only ever writes to that output directory; nothing else is written.
"""

import os
import sys

sys.dont_write_bytecode = True

from generate import render


def main():
    variant = os.environ.get("ENTRY_VARIANT", "B").strip().upper() or "B"
    if variant not in ("A", "B"):
        variant = "A"
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    data = render(variant)
    with open(path, "wb") as f:
        f.write(data)
    print("wrote %s (%d bytes, variant %s)" % (path, len(data), variant))
    return 0


if __name__ == "__main__":
    sys.exit(main())
