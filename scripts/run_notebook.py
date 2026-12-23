#!/usr/bin/env python3
"""Runs every cell of a notebook and fails if one raises; the file is left alone.

    python3 scripts/run_notebook.py notebooks/quick_tour.ipynb        # needs nbclient, ipykernel
"""
import sys
from pathlib import Path

try:
    import nbformat
    from nbclient import NotebookClient
except ImportError:
    print("skipped: pip install nbclient nbformat ipykernel")
    sys.exit(77)

for name in sys.argv[1:]:
    p = Path(name)
    nb = nbformat.read(p, as_version=4)
    NotebookClient(nb, timeout=600, kernel_name="python3", resources={"metadata": {"path": str(p.parent)}}).execute()
    text = "".join(o.get("text", "") for c in nb.cells for o in c.get("outputs", []))
    if "ALL PASS" not in text and "Icarus Verilog is not installed" not in text:
        sys.exit(f"{name}: the Verilog cell did not pass")
    print(f"{name}: {sum(c.cell_type == 'code' for c in nb.cells)} cells ran")
