#!/usr/bin/env python3
"""Transform-domain figures of merit of the processor and of published eight-point transforms.

    python3 experiments/transforms.py            # -> results/transforms.json
"""
from __future__ import annotations

import sys

from common import args, write


def main() -> int:
    a = args(__doc__)
    from pdct_apps import approx
    rows = []
    for name, t in approx.matrices().items():
        m = approx.merit(t)
        rows.append({"transform": name, **{k: float(f"{v:.6g}") for k, v in m.items()}})
        print(f"{name:18s} error energy {m['epsilon']:8.4f}   MSE {m['mse']:.2e}   coding gain {m['cg']:.4f} dB   "
              f"efficiency {m['eta']:.2f} %   delta {m['delta']:.4f}")
    write(a, "transforms", {"source_model": "first-order Markov, correlation 0.95", "rows": rows}, rtl_dependent=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
