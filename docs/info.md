# 8-bit full-duplex SPI master

## How it works

This is an 8-bit, MSB-first SPI master operating in Mode 0 (CPOL=0, CPHA=0). SCLK is low when idle. The master presents each MOSI bit before a rising SCLK edge and samples MISO on that edge. CS_N is low for the transfer. Eight rising and eight falling SCLK edges exchange one byte in each direction.

The intended system clock is 10 MHz. With `CLK_DIV=4`, each SCLK half-period lasts four system-clock cycles, so SCLK is nominally 1.25 MHz. The clock period in `src/config.json`, `clock_hz` in `info.yaml`, and both cocotb clocks represent this 10 MHz target.

The host places the TX byte on `ui_in[7:0]`, then drives START (`uio_in[0]`) high for **exactly one system-clock cycle** while BUSY is low. The byte is latched when START is accepted. START must be synchronous to `clk` and meet setup and hold requirements. There is no synchronizer or FIFO. A START pulse while BUSY is high is ignored and is not queued.

When the transfer completes, CS_N returns high, BUSY falls, and DONE (`uio_out[6]`) pulses high for one system-clock cycle. The received byte appears on `uo_out[7:0]` and remains stable until another completed transfer or reset. Active-low `rst_n` asynchronously aborts a transfer and restores idle outputs.

## Pin mapping

| Pin | Meaning | Direction |
| --- | --- | --- |
| `ui_in[7:0]` | TX data | Input |
| `uo_out[7:0]` | RX data | Output |
| `uio[0]` | START | Input |
| `uio[1]` | MISO | Input |
| `uio[2]` | MOSI | Output |
| `uio[3]` | SCLK | Output |
| `uio[4]` | CS_N | Output |
| `uio[5]` | BUSY | Output |
| `uio[6]` | DONE | Output |
| `uio[7]` | Unused | Input |

`uio_oe = 8'b01111100`: only bits 2 through 6 drive. `uio_out[0]`, `[1]`, and `[7]` are tied low, but their output drivers are disabled. `info.yaml` provides labels; `src/project.v` contains the wiring. This map differs from Tiny Tapeout's [common SPI Pmod pinout](https://tinytapeout.com/specs/pinouts/).

## Simulation

Activate the project's Python environment. Run the core tests, then top-level integration tests:

```sh
cd spi_test
make -B
python -m cocotb_tools.check_results results.xml

cd ../test
make -B
python -m cocotb_tools.check_results results.xml
```

The suites cover reset/idle, a known full-duplex exchange, data patterns, repeated transfers, ignored START while busy, reset during a transfer, and 100 repeatable random transfers. Integration tests also check `uio_oe` and unused output paths. Passing RTL tests does not by itself prove physical timing or silicon operation.

## External hardware

On a Tiny Tapeout board, select and enable this project, apply the intended system clock, and wire a Mode 0 SPI peripheral to the pins above. Keep TX data stable around the accepting clock edge, pulse START for one system-clock cycle while BUSY is low, and observe CS_N, SCLK, MOSI, MISO, DONE, and RX. A host producing START asynchronously must synchronize it before this design's input; that circuit is not included here.

The top module is `tt_um_m_ohitt_spi`. Keep it aligned across the RTL, `info.yaml`, and simulation wrapper. Check the current shuttle instructions and GitHub Actions GDS, precheck, and gate-level results for the submitted commit.
