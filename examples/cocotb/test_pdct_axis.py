"""Drive the Verilog from Python and compare it with the bit-accurate Python model (cocotb).

    pip install cocotb pytest -e python            # from the root of the repository; needs Icarus Verilog
    pytest -s examples/cocotb                       # or: python examples/cocotb/test_pdct_axis.py

A piece of a photograph goes through the 8 x 8 processor behind its AXI4-Stream ports, with random
pauses on both sides.  Start here for tests of your own design around the core.
"""
import os
import random
import sys
from pathlib import Path

import cocotb
import numpy as np
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))            # the model works without an installation
W, MODE = int(os.environ.get("W", 12)), int(os.environ.get("MODE", 0))


async def send(dut, samples, packet):
    """Samples 0 ... 255 as an AXI4-Stream master; TLAST after every ``packet`` samples."""
    for i, v in enumerate(samples):
        while random.random() < 0.2:
            await FallingEdge(dut.aclk)
        dut.s_axis_tdata.value, dut.s_axis_tvalid.value, dut.s_axis_tlast.value = int(v), 1, int(i % packet == packet - 1)
        while True:
            await RisingEdge(dut.aclk)
            if dut.s_axis_tready.value:
                break
        await FallingEdge(dut.aclk)
        dut.s_axis_tvalid.value = 0


async def receive(dut, count):
    """The next ``count`` beats as (word, place in the block, last)."""
    beats = []
    while len(beats) < count:
        await FallingEdge(dut.aclk)
        dut.m_axis_tready.value = int(random.random() < 0.8)
        await RisingEdge(dut.aclk)
        if dut.m_axis_tvalid.value and dut.m_axis_tready.value:
            beats.append((dut.m_axis_tdata.value.to_signed(), int(dut.m_axis_tuser.value), int(dut.m_axis_tlast.value)))
    return beats


@cocotb.test()
async def photograph(dut):
    """Every coefficient equals the Python model, word for word."""
    from pdct import dct2d, images
    from pdct.reference import to_blocks
    blocks = to_blocks(images.load("camera")[200:248, 200:264].astype(int), 8).reshape(-1, 8, 8)
    model = dct2d.dct2d_fixed(blocks - 128, W, ("paper", "fine")[MODE])
    want = np.swapaxes(model, 1, 2).ravel()                     # the processor sends column by column

    random.seed(1)
    cocotb.start_soon(Clock(dut.aclk, 10, unit="ns").start())
    dut.s_axis_tvalid.value, dut.m_axis_tready.value, dut.aresetn.value = 0, 0, 0
    for _ in range(3):
        await FallingEdge(dut.aclk)
    dut.aresetn.value = 1
    cocotb.start_soon(send(dut, blocks.ravel(), packet=64 * 8))
    beats = await receive(dut, want.size)

    assert [b[0] for b in beats] == want.tolist()
    assert [b[1] for b in beats] == [i % 64 for i in range(want.size)]
    assert [i for i, b in enumerate(beats) if b[2]] == list(range(511, want.size, 512))
    dut._log.info(f"{want.size:,} coefficients equal the model")


def test_pdct_axis():
    """pytest entry: build with Icarus Verilog and run the coroutine above."""
    from cocotb_tools.runner import get_runner
    runner = get_runner(os.environ.get("SIM", "icarus"))
    runner.build(sources=[*sorted((ROOT / "rtl").glob("*.v")), ROOT / "rtl/axis/pdct_axis.v"], hdl_toplevel="pdct_axis",
                 parameters={"TWOD": 1, "W": W, "MODE": MODE, "UNSIGNED": 1}, timescale=("1ns", "1ps"),
                 build_dir=ROOT / "build/cocotb", always=True)
    runner.test(hdl_toplevel="pdct_axis", test_module="test_pdct_axis")


if __name__ == "__main__":
    test_pdct_axis()
