"""Entry point: One Egg, One Legendary Breakfast.

Writes /output/entry.png (or $MAKEFUN_OUTPUT_DIR/entry.png when set).
Only ever writes to that output directory; nothing else is written.
"""

import os
import sys

sys.dont_write_bytecode = True

# Grader runs `python3 -P -s /bot/main.py` from cwd `/`: with -P the script's
# own directory is NOT on sys.path, so add it before importing our modules.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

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
    # Grader reads /output as a different user: make the file world-readable.
    os.chmod(path, 0o644)
    print("wrote %s (%d bytes, variant %s)" % (path, len(data), variant))
    return 0


if __name__ == "__main__":
    sys.exit(main())
