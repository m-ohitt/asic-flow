
"""
Functional verification of an 8-bit, full-duplex,
Mode 0 SPI master.

Simulator: Icarus Verilog
Framework: cocotb 2.x

CPOL = 0
CPHA = 0
Bit order = MSB first
"""

import os
import random

import cocotb

from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer


# ==================================================
# 1. TESTBENCH CONFIGURATION
# ==================================================

# 10 MHz system clock, matching info.yaml and test/test.py.
CLK_PERIOD_NS = 100

CLK_DIV = int(os.getenv("SPI_CLK_DIV", "4"))

assert CLK_DIV >= 1

NUM_RANDOM_TESTS = 100
RANDOM_SEED = 42

# Maximum permitted transaction duration
MAX_CYCLES = 17 * CLK_DIV + 10


# ==================================================
# 2. COMMON HELPER FUNCTIONS
# ==================================================

async def tick(dut, cycles=1):
    """Wait for system clock edges and settled outputs."""

    for _ in range(cycles):
        await RisingEdge(dut.clk)
        await Timer(1, unit="ns")


def read(signal):
    """Convert a Verilog signal into a Python integer."""

    return int(signal.value)


def check_reset_outputs(dut):
    """Check all expected reset values."""

    assert read(dut.sclk) == 0, "SCLK must reset LOW"
    assert read(dut.cs_n) == 1, "CS must reset HIGH"
    assert read(dut.mosi) == 0, "MOSI must reset LOW"
    assert read(dut.busy) == 0, "BUSY must reset LOW"
    assert read(dut.done) == 0, "DONE must reset LOW"
    assert read(dut.rx_data) == 0, "RX must reset to zero"


async def reset_dut(dut):
    """Apply reset and return the DUT to its idle state."""

    dut.start.value = 0
    dut.tx_data.value = 0
    dut.miso.value = 0

    dut.reset_n.value = 0

    await tick(dut, 3)

    check_reset_outputs(dut)

    dut.reset_n.value = 1

    await tick(dut)

    check_reset_outputs(dut)


async def setup(dut):
    """Initialize the clock and reset the DUT."""

    dut.reset_n.value = 0
    dut.start.value = 0
    dut.tx_data.value = 0
    dut.miso.value = 0

    clock = Clock(
        dut.clk,
        CLK_PERIOD_NS,
        unit="ns"
    )

    clock.start()

    await reset_dut(dut)


async def check_idle(dut, cycles=5):
    """Verify that no unintended transaction occurs."""

    for _ in range(cycles):

        await tick(dut)

        assert read(dut.busy) == 0
        assert read(dut.done) == 0
        assert read(dut.cs_n) == 1
        assert read(dut.sclk) == 0


async def start_transfer(dut, tx_byte):
    """Act as the host and request one transaction."""

    assert 0 <= tx_byte <= 255
    assert read(dut.busy) == 0

    dut.tx_data.value = tx_byte
    dut.start.value = 1

    # Start must be accepted at a system clock edge
    await tick(dut)

    dut.start.value = 0

    assert read(dut.busy) == 1, \
        "Master did not accept start request"

    assert read(dut.done) == 0


# ==================================================
# 3. SPI SLAVE MODEL + MONITOR + SCOREBOARD
# ==================================================

async def spi_transfer(
    dut,
    tx_byte,
    slave_byte,
    disturb_host=False
):
    """
    Perform one complete full-duplex transaction.

    tx_byte:
        Byte transmitted by the SPI master.

    slave_byte:
        Byte transmitted by the simulated SPI slave.

    disturb_host:
        Change TX data and issue another start pulse
        during the transfer to verify busy handling.
    """

    assert 0 <= tx_byte <= 255
    assert 0 <= slave_byte <= 255

    # Store the previous completed RX result.
    previous_rx = read(dut.rx_data)

    received_mosi = 0

    rising_edges = 0
    falling_edges = 0

    cs_assert_cycle = None
    cs_release_cycle = None

    edge_cycles = []

    disturbed = False

    await start_transfer(dut, tx_byte)

    previous_cs = read(dut.cs_n)
    previous_sclk = read(dut.sclk)
    previous_mosi = read(dut.mosi)

    # Monitor the complete transaction, one
    # system clock cycle at a time.
    for cycle in range(1, MAX_CYCLES + 1):

        await tick(dut)

        cs = read(dut.cs_n)
        sclk = read(dut.sclk)
        mosi = read(dut.mosi)
        busy = read(dut.busy)
        done = read(dut.done)

        # Clear any extra start pulse after one cycle
        dut.start.value = 0

        # ------------------------------------------
        # A. CHIP SELECT ASSERTION
        # ------------------------------------------

        if previous_cs == 1 and cs == 0:

            assert cs_assert_cycle is None, \
                "CS asserted more than once"

            cs_assert_cycle = cycle

            assert sclk == 0, \
                "Mode 0 requires SCLK initially LOW"

            assert busy == 1

            # Check the first outgoing MOSI bit.
            expected_msb = (tx_byte >> 7) & 1

            assert mosi == expected_msb, \
                "First MOSI bit was not preloaded"

            # Prepare the first slave MISO bit.
            dut.miso.value = (slave_byte >> 7) & 1

        # ------------------------------------------
        # B. VERIFY CLOCK EDGE TIMING
        # ------------------------------------------

        if sclk != previous_sclk:

            assert cs == 0, \
                "SCLK toggled while CS was inactive"

            assert cs_assert_cycle is not None

            if len(edge_cycles) == 0:

                setup_cycles = cycle - cs_assert_cycle

                assert setup_cycles == CLK_DIV, \
                    "Incorrect CS setup interval"

            else:

                elapsed = cycle - edge_cycles[-1]

                assert elapsed == CLK_DIV, (
                    f"Incorrect SCLK half-period: "
                    f"expected {CLK_DIV}, got {elapsed}"
                )

            edge_cycles.append(cycle)

        # ------------------------------------------
        # C. RISING SCLK EDGE
        # Slave samples MOSI
        # ------------------------------------------

        if previous_sclk == 0 and sclk == 1:

            rising_edges += 1

            assert rising_edges <= 8, \
                "More than eight sampling edges"

            assert mosi == previous_mosi, \
                "MOSI changed on the sampling edge"

            # Reconstruct the byte transmitted by
            # the SPI master.
            received_mosi = (
                (received_mosi << 1) | mosi
            )

            expected_bit = (
                tx_byte >> (8 - rising_edges)
            ) & 1

            assert mosi == expected_bit, (
                f"MOSI bit mismatch at edge "
                f"{rising_edges}: expected "
                f"{expected_bit}, received {mosi}"
            )

            # Optionally disturb the host interface
            # during an ongoing transfer.
            if disturb_host and not disturbed:

                dut.tx_data.value = tx_byte ^ 0xFF
                dut.start.value = 1

                disturbed = True

        # ------------------------------------------
        # D. FALLING SCLK EDGE
        # Slave prepares the next MISO bit
        # ------------------------------------------

        elif previous_sclk == 1 and sclk == 0:

            falling_edges += 1

            assert falling_edges <= 8, \
                "More than eight falling edges"

            assert falling_edges == rising_edges, \
                "Incorrect SPI edge sequence"

            if rising_edges < 8:

                bit_position = 7 - rising_edges

                next_bit = (
                    slave_byte >> bit_position
                ) & 1

                dut.miso.value = next_bit

        # ------------------------------------------
        # E. MOSI STABILITY
        # ------------------------------------------

        falling_edge = (
            previous_sclk == 1 and sclk == 0
        )

        if previous_cs == 0 and cs == 0:

            if not falling_edge:

                assert mosi == previous_mosi, \
                    "MOSI changed outside falling edge"

        # ------------------------------------------
        # F. CHECK TRANSACTION STATUS
        # ------------------------------------------

        if cs == 0:

            assert busy == 1, \
                "BUSY went LOW during transfer"

            assert done == 0, \
                "DONE asserted before completion"

        if not done:

            assert read(dut.rx_data) == previous_rx, \
                "RX output changed before completion"

            assert busy == 1, \
                "BUSY cleared before DONE"

        # ------------------------------------------
        # G. CHIP SELECT RELEASE
        # ------------------------------------------

        if previous_cs == 0 and cs == 1:

            cs_release_cycle = cycle

            assert rising_edges == 8, \
                "CS released before eight samples"

            assert falling_edges == 8, \
                "CS released before final falling edge"

            assert sclk == 0

            hold_cycles = cycle - edge_cycles[-1]

            assert hold_cycles == CLK_DIV, \
                "Incorrect CS hold interval"

            assert done == 1

        # ------------------------------------------
        # H. TRANSACTION COMPLETION
        # ------------------------------------------

        if done == 1:

            assert busy == 0
            assert cs == 1
            assert sclk == 0

            assert cs_assert_cycle is not None
            assert cs_release_cycle is not None

            assert rising_edges == 8
            assert falling_edges == 8
            assert len(edge_cycles) == 16

            break

        previous_cs = cs
        previous_sclk = sclk
        previous_mosi = mosi

    else:

        raise AssertionError(
            "SPI transaction timed out"
        )

    # ----------------------------------------------
    # I. SCOREBOARD: VERIFY TRANSMITTED DATA
    # ----------------------------------------------

    assert received_mosi == tx_byte, (
        f"TX mismatch: expected 0x{tx_byte:02X}, "
        f"received 0x{received_mosi:02X}"
    )

    # ----------------------------------------------
    # J. SCOREBOARD: VERIFY RECEIVED DATA
    # ----------------------------------------------

    actual_rx = read(dut.rx_data)

    assert actual_rx == slave_byte, (
        f"RX mismatch: expected 0x{slave_byte:02X}, "
        f"received 0x{actual_rx:02X}"
    )

    # ----------------------------------------------
    # K. VERIFY DONE IS A ONE-CLOCK PULSE
    # ----------------------------------------------

    await tick(dut)

    assert read(dut.done) == 0, \
        "DONE remained HIGH for multiple cycles"

    assert read(dut.busy) == 0
    assert read(dut.cs_n) == 1
    assert read(dut.sclk) == 0

    assert read(dut.rx_data) == slave_byte, \
        "RX data did not remain stable"

    dut._log.info(
        f"PASS: TX=0x{tx_byte:02X}, "
        f"RX=0x{actual_rx:02X}, "
        f"Rising={rising_edges}, "
        f"Falling={falling_edges}"
    )

    return actual_rx


# ==================================================
# 4. TEST CASES
# ==================================================


@cocotb.test()
async def test_reset_and_idle(dut):
    """Test 1: Reset and idle behaviour."""

    await setup(dut)

    await check_idle(dut, cycles=20)

    dut._log.info("Reset and idle test passed")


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

    test_vectors = [

        # All zeros
        (0x00, 0x00),

        # All ones
        (0xFF, 0xFF),

        # Opposite values
        (0x00, 0xFF),
        (0xFF, 0x00),

        # Alternating patterns
        (0xAA, 0x55),
        (0x55, 0xAA),

        # MSB and LSB verification
        (0x80, 0x01),
        (0x01, 0x80),

        # Non-symmetric patterns
        (0xD2, 0x37),
        (0x96, 0xE1),
    ]

    for tx, rx in test_vectors:

        await spi_transfer(dut, tx, rx)

    dut._log.info("All data patterns passed")


@cocotb.test()
async def test_consecutive_transfers(dut):
    """Test 4: Repeated transfers without reset."""

    await setup(dut)

    test_vectors = [
        (0x12, 0x34),
        (0x56, 0x78),
        (0x9A, 0xBC),
        (0xDE, 0xF0),
        (0xFF, 0x00),
        (0x00, 0xFF),
    ]

    for tx, rx in test_vectors:

        await spi_transfer(dut, tx, rx)

    await check_idle(dut)

    dut._log.info("Consecutive transfers passed")


@cocotb.test()
async def test_start_while_busy(dut):
    """Test 5: Ignore start and TX changes while busy."""

    await setup(dut)

    await spi_transfer(
        dut,
        tx_byte=0xD3,
        slave_byte=0x69,
        disturb_host=True
    )

    # Ensure no queued or unintended transaction
    # occurs after the original transaction.
    await check_idle(dut, cycles=MAX_CYCLES)

    # Verify that a legitimate new request still works.
    await spi_transfer(dut, 0x27, 0xB4)

    dut._log.info("Busy handling test passed")


@cocotb.test()
async def test_reset_during_transfer(dut):
    """Test 6: Abort an ongoing transfer using reset."""

    await setup(dut)

    # First populate RX with a non-zero result.
    await spi_transfer(dut, 0xA5, 0xFF)

    # Begin a second transaction.
    await start_transfer(dut, 0xD6)

    dut.miso.value = 1

    # Wait until the second rising SCLK edge.
    await tick(dut, 1 + 3 * CLK_DIV)

    assert read(dut.busy) == 1
    assert read(dut.cs_n) == 0
    assert read(dut.sclk) == 1

    # Assert asynchronous reset between clock edges.
    dut.reset_n.value = 0

    # This wait is shorter than a system clock period.
    await Timer(1, unit="ns")

    check_reset_outputs(dut)

    # Hold reset for additional clock cycles.
    await tick(dut, 3)

    dut.reset_n.value = 1
    dut.miso.value = 0

    await tick(dut)

    await check_idle(dut, cycles=10)

    # Check recovery after the aborted transaction.
    await spi_transfer(dut, 0xB7, 0x42)

    dut._log.info("Reset recovery test passed")


@cocotb.test()
async def test_randomized_transfers(dut):
    """Test 7: Randomized full-duplex verification."""

    await setup(dut)

    rng = random.Random(RANDOM_SEED)

    for index in range(NUM_RANDOM_TESTS):

        tx = rng.randrange(256)
        rx = rng.randrange(256)

        await spi_transfer(dut, tx, rx)

    dut._log.info(
        f"All {NUM_RANDOM_TESTS} random transfers passed"
    )
