"""One-shot pipeline: verify -> export (STEP/STL/DXF/BOM/manifest) -> viewer -> drawings."""

import json
import time
from pathlib import Path

import build as export
import drawings
import verify
import viewer

OUT = Path(__file__).resolve().parent.parent / "output"

if __name__ == "__main__":
    t = time.time()
    OUT.mkdir(exist_ok=True)
    ver = verify.run()
    (OUT / "verification.json").write_text(json.dumps(ver, indent=1, default=str))
    print("verify done", round(time.time() - t, 1), "s")
    parts, d = export.build(OUT, ver)
    viewer.build(OUT, json.loads((OUT / "verification.json").read_text()), parts, d)
    drawings.build(ver, parts, d)
    print("all done", round(time.time() - t, 1), "s")
