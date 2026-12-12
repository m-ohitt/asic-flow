
"""
Tiny Tapeout integration verification.

Design: 8-bit full-duplex SPI Master
Mode: 0
Bit order: MSB first
Framework: cocotb 2.x

This testbench accesses only the Tiny Tapeout
top-level interface.
"""

import random

import cocotb

from typing import NamedTuple
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer


# ==================================================
# 1. CONFIGURATION
# ==================================================

# 10 MHz system clock
CLK_PERIOD_NS = 100

# Allow outputs to settle after each clock edge
SETTLE_NS = 10

# Must match CLK_DIV in project.v
CLK_DIV = 4

NUM_RANDOM_TESTS = 100
RANDOM_SEED = 42

MAX_CYCLES = 17 * CLK_DIV + 10

EXPECTED_OE = 0b01111100


# ==================================================
# 2. TINY TAPEOUT PIN INTERFACE
# ==================================================

def read(signal):
    return int(signal.value)


def get_bit(value, position):
    """Extract one bit from an integer."""

    return (value >> position) & 1


def drive_inputs(dut, start=0, miso=0):
    """
    uio_in[0] = START
    uio_in[1] = MISO

    Combine both inputs into one 8-bit value.
    """

    dut.uio_in.value = (
        (miso << 1) | start
    )


class SPIOutputs(NamedTuple):
    mosi: int
    sclk: int
    cs_n: int
    busy: int
    done: int
    rx_data: int


def sample_outputs(dut):
    """Read and decode the Tiny Tapeout outputs."""

    value = read(dut.uio_out)

    # Check the bidirectional pin directions.
    assert read(dut.uio_oe) == EXPECTED_OE, (
        "Incorrect bidirectional output enable"
    )

    # Unused output paths: bits 0, 1 and 7.
    assert (value & 0b10000011) == 0, (
        "Unused output paths must be zero"
    )

    return SPIOutputs(
        mosi=get_bit(value, 2),
        sclk=get_bit(value, 3),
        cs_n=get_bit(value, 4),
        busy=get_bit(value, 5),
        done=get_bit(value, 6),
        rx_data=read(dut.uo_out)
    )


# ==================================================
# 3. CLOCK AND RESET HELPERS
# ==================================================

async def tick(dut, cycles=1):

    for _ in range(cycles):

        await RisingEdge(dut.clk)
        await Timer(SETTLE_NS, unit="ns")


def check_reset_outputs(dut):

    out = sample_outputs(dut)

    assert out.sclk == 0, "SCLK reset error"
    assert out.cs_n == 1, "CS reset error"
    assert out.mosi == 0, "MOSI reset error"
    assert out.busy == 0, "BUSY reset error"
    assert out.done == 0, "DONE reset error"
    assert out.rx_data == 0, "RX reset error"


async def setup(dut):
    """Initialize the complete Tiny Tapeout design."""

    dut.ena.value = 1

    dut.ui_in.value = 0
    dut.uio_in.value = 0

    dut.rst_n.value = 0

    clock = Clock(
        dut.clk,
        CLK_PERIOD_NS,
        unit="ns"
    )

    clock.start()

    await tick(dut, 3)

    check_reset_outputs(dut)

    dut.rst_n.value = 1

    await tick(dut)

    check_reset_outputs(dut)


async def check_idle(dut, cycles=5):

    for _ in range(cycles):

        await tick(dut)

        out = sample_outputs(dut)

        assert out.busy == 0
        assert out.done == 0
        assert out.cs_n == 1
        assert out.sclk == 0


# ==================================================
# 4. HOST DRIVER
# ==================================================

async def start_transfer(dut, tx_byte):

    assert 0 <= tx_byte <= 255

    assert sample_outputs(dut).busy == 0

    # Dedicated input pins carry TX data.
    dut.ui_in.value = tx_byte

    # Assert START on uio_in[0].
    drive_inputs(dut, start=1, miso=0)

    await tick(dut)

    # Deassert START.
    drive_inputs(dut, start=0, miso=0)

    out = sample_outputs(dut)

    assert out.busy == 1, (
        "START request was not accepted"
    )

    assert out.done == 0


# ==================================================
# 5. SPI SLAVE MODEL AND SCOREBOARD
# ==================================================

async def spi_transfer(
    dut,
    tx_byte,
    slave_byte,
    disturb_host=False
):
    """
    Execute one full-duplex transaction.

    tx_byte: expected master transmission.
    slave_byte: expected master reception.
    disturb_host: test START and TX changes
                  during an active transaction.
    """

    assert 0 <= tx_byte <= 255
    assert 0 <= slave_byte <= 255

    previous_rx = sample_outputs(dut).rx_data

    received_mosi = 0

    rising_edges = 0
    falling_edges = 0

    edge_cycles = []

    cs_assert_cycle = None
    cs_release_cycle = None

    miso = 0
    disturbed = False

    await start_transfer(dut, tx_byte)

    prev = sample_outputs(dut)

    # Monitor every system clock cycle.
    for cycle in range(1, MAX_CYCLES + 1):

        await tick(dut)

        out = sample_outputs(dut)

        # START defaults to zero on the next cycle.
        next_start = 0

        rising = (
            prev.sclk == 0 and out.sclk == 1
        )

        falling = (
            prev.sclk == 1 and out.sclk == 0
        )

        # ------------------------------------------
        # A. CS ASSERTION AND FIRST BIT
        # ------------------------------------------

        if prev.cs_n == 1 and out.cs_n == 0:

            assert cs_assert_cycle is None

            cs_assert_cycle = cycle

            assert out.sclk == 0
            assert out.busy == 1

            # First MOSI bit must be ready.
            assert out.mosi == get_bit(tx_byte, 7), (
                "First MOSI bit not preloaded"
            )

            # Prepare first slave bit.
            miso = get_bit(slave_byte, 7)

        # ------------------------------------------
        # B. SPI CLOCK TIMING
        # ------------------------------------------

        if rising or falling:

            assert out.cs_n == 0, (
                "SCLK toggled while CS inactive"
            )

            assert cs_assert_cycle is not None

            if not edge_cycles:

                elapsed = cycle - cs_assert_cycle

                assert elapsed == CLK_DIV, (
                    "Incorrect CS setup interval"
                )

            else:

                elapsed = cycle - edge_cycles[-1]

                assert elapsed == CLK_DIV, (
                    f"Incorrect SCLK half-period: "
                    f"expected {CLK_DIV}, got {elapsed}"
                )

            edge_cycles.append(cycle)

        # ------------------------------------------
        # C. RISING EDGE: SAMPLE MOSI
        # ------------------------------------------

        if rising:

            rising_edges += 1

            assert rising_edges <= 8

            assert rising_edges == falling_edges + 1

            assert out.mosi == prev.mosi, (
                "MOSI changed on rising SCLK edge"
            )

            received_mosi = (
                (received_mosi << 1) | out.mosi
            )

            expected_bit = get_bit(
                tx_byte,
                8 - rising_edges
            )

            assert out.mosi == expected_bit, (
                f"MOSI mismatch at bit "
                f"{rising_edges}"
            )

            # Change host inputs while busy.
            if disturb_host and not disturbed:

                dut.ui_in.value = tx_byte ^ 0xFF

                next_start = 1
                disturbed = True

        # ------------------------------------------
        # D. FALLING EDGE: UPDATE MISO
        # ------------------------------------------

        elif falling:

            falling_edges += 1

            assert falling_edges <= 8

            assert falling_edges == rising_edges

            if rising_edges < 8:

                miso = get_bit(
                    slave_byte,
                    7 - rising_edges
                )

        # ------------------------------------------
        # E. DATA STABILITY
        # ------------------------------------------

        if prev.cs_n == 0 and out.cs_n == 0:

            if not falling:

                assert out.mosi == prev.mosi, (
                    "MOSI changed outside falling edge"
                )

        # ------------------------------------------
        # F. BUSY, DONE AND RX STABILITY
        # ------------------------------------------

        if out.cs_n == 0:

            assert out.busy == 1
            assert out.done == 0

        if not out.done:

            assert out.busy == 1

            assert out.rx_data == previous_rx, (
                "RX changed before completion"
            )

        # ------------------------------------------
        # G. CS RELEASE
        # ------------------------------------------

        if prev.cs_n == 0 and out.cs_n == 1:

            cs_release_cycle = cycle

            assert rising_edges == 8
            assert falling_edges == 8

            assert out.sclk == 0

            hold_cycles = cycle - edge_cycles[-1]

            assert hold_cycles == CLK_DIV, (
                "Incorrect CS hold interval"
            )

            assert out.done == 1

        # Drive START and MISO together.
        # This preserves both bits of uio_in.
        drive_inputs(
            dut,
            start=next_start,
            miso=miso
        )

        # ------------------------------------------
        # H. TRANSACTION COMPLETION
        # ------------------------------------------

        if out.done == 1:

            assert out.busy == 0
            assert out.cs_n == 1
            assert out.sclk == 0

            assert cs_assert_cycle is not None
            assert cs_release_cycle is not None

            assert rising_edges == 8
            assert falling_edges == 8
            assert len(edge_cycles) == 16

            break

        prev = out

    else:

        raise AssertionError(
            "SPI transaction timed out"
        )

    # ----------------------------------------------
    # I. TRANSMIT SCOREBOARD
    # ----------------------------------------------

    assert received_mosi == tx_byte, (
        f"TX expected 0x{tx_byte:02X}, "
        f"got 0x{received_mosi:02X}"
    )

    # ----------------------------------------------
    # J. RECEIVE SCOREBOARD
    # ----------------------------------------------

    assert out.rx_data == slave_byte, (
        f"RX expected 0x{slave_byte:02X}, "
        f"got 0x{out.rx_data:02X}"
    )

    if disturb_host:
        assert disturbed

    # ----------------------------------------------
    # K. DONE MUST LAST EXACTLY ONE CLOCK
    # ----------------------------------------------

    drive_inputs(dut)

    await tick(dut)

    out = sample_outputs(dut)

    assert out.done == 0
    assert out.busy == 0
    assert out.cs_n == 1
    assert out.sclk == 0
    assert out.rx_data == slave_byte

    dut._log.info(
        f"PASS: TX=0x{tx_byte:02X}, "
        f"RX=0x{out.rx_data:02X}, "
        f"Edges={rising_edges + falling_edges}"
    )

    return out.rx_data


# ==================================================
# 6. TEST CASES
# ==================================================


@cocotb.test()
async def test_reset_and_idle(dut):
    """Test 1: Reset, pin directions and idle."""

    await setup(dut)

    await check_idle(dut, cycles=20)


@cocotb.test()
async def test_full_duplex(dut):
    """Test 2: Basic full-duplex transaction."""

    await setup(dut)

    await spi_transfer(
        dut,
        tx_byte=0xA5,
        slave_byte=0x3C
    )


@cocotb.test()
async def test_data_patterns(dut):
    """Test 3: Corner cases and bit ordering."""

    await setup(dut)

    vectors = [

        (0x00, 0x00),
        (0xFF, 0xFF),

        (0x00, 0xFF),
        (0xFF, 0x00),

        (0xAA, 0x55),
        (0x55, 0xAA),

        (0x80, 0x01),
        (0x01, 0x80),

        (0xD2, 0x37),
        (0x96, 0xE1)
    ]

    for tx, rx in vectors:

        await spi_transfer(dut, tx, rx)


@cocotb.test()
async def test_consecutive_transfers(dut):
    """Test 4: Repeated transfers without reset."""

    await setup(dut)

    vectors = [
        (0x12, 0x34),
        (0x56, 0x78),
        (0x9A, 0xBC),
        (0xDE, 0xF0),
        (0xFF, 0x00),
        (0x00, 0xFF)
    ]

    for tx, rx in vectors:

        await spi_transfer(dut, tx, rx)

    await check_idle(dut)


@cocotb.test()
async def test_start_while_busy(dut):
    """Test 5: Ignore requests while busy."""

    await setup(dut)

    await spi_transfer(
        dut,
        tx_byte=0xD3,
        slave_byte=0x69,
        disturb_host=True
    )

    # Ensure there is no unexpected queued transfer.
    await check_idle(dut, cycles=MAX_CYCLES)

    # Verify a normal subsequent transaction.
    await spi_transfer(dut, 0x27, 0xB4)


@cocotb.test()
async def test_reset_during_transfer(dut):
    """Test 6: Abort an active transfer."""

    await setup(dut)

    # Populate RX output with a nonzero value.
    await spi_transfer(dut, 0xA5, 0xFF)

    await start_transfer(dut, 0xD6)

    drive_inputs(dut, start=0, miso=1)

    # Wait until the second rising SCLK edge.
    await tick(dut, 1 + 3 * CLK_DIV)

    out = sample_outputs(dut)

    assert out.busy == 1
    assert out.cs_n == 0
    assert out.sclk == 1

    # Assert asynchronous reset between clock edges.
    dut.rst_n.value = 0

    await Timer(SETTLE_NS, unit="ns")

    check_reset_outputs(dut)

    await tick(dut, 3)

    dut.rst_n.value = 1

    drive_inputs(dut)

    await tick(dut)

    await check_idle(dut, cycles=10)

    # Verify recovery.
    await spi_transfer(dut, 0xB7, 0x42)


@cocotb.test()
async def test_randomized_transfers(dut):
    """Test 7: Reproducible random transactions."""

    await setup(dut)

    rng = random.Random(RANDOM_SEED)

    for _ in range(NUM_RANDOM_TESTS):

        tx = rng.randrange(256)
        rx = rng.randrange(256)

        await spi_transfer(dut, tx, rx)

    dut._log.info(
        f"All {NUM_RANDOM_TESTS} "
        f"random transactions passed"
    )
