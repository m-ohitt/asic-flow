![](../../workflows/gds/badge.svg) ![](../../workflows/docs/badge.svg) ![](../../workflows/test/badge.svg) ![](../../workflows/fpga/badge.svg)

# 8-bit Mode 0 SPI master for Tiny Tapeout

This project is an 8-bit, MSB-first, full-duplex SPI master built with the [Tiny Tapeout IHP Verilog template](https://github.com/TinyTapeout/ttihp-verilog-template). SCLK idles low. MOSI and MISO are sampled on rising SCLK edges and outgoing data changes after falling edges.

A host presents the transmit byte on `ui_in[7:0]` and pulses START (`uio_in[0]`) for **one `clk` cycle** while BUSY is low. START must meet `clk` setup and hold timing. There is **no input synchronizer or FIFO**. The transmit byte is captured when START is accepted; START while BUSY is high is ignored, not queued. On completion, the received byte appears on `uo_out[7:0]`, BUSY falls, and DONE pulses for one `clk` cycle. RX remains available until the next completed transfer or reset.

The design's `CLK_DIV` is 4. Each SCLK half-period is four system-clock cycles, giving 1.25 MHz SCLK at the intended 10 MHz system clock.

## Pin map

| Tiny Tapeout pins | Function | Direction |
| --- | --- | --- |
| `ui_in[7:0]` | Transmit byte | Input |
| `uo_out[7:0]` | Received byte | Output |
| `uio[0]` | START | Input |
| `uio[1]` | MISO | Input |
| `uio[2]` | MOSI | Output |
| `uio[3]` | SCLK | Output |
| `uio[4]` | CS_N | Output |
| `uio[5]` | BUSY | Output |
| `uio[6]` | DONE | Output |
| `uio[7]` | Unused | Input |

`uio_oe` is `8'b01111100`, so only bits 2 through 6 drive. YAML `uio` labels describe physical pins; the Verilog `uio_in`, `uio_out`, and `uio_oe` buses implement input, output, and direction. This mapping differs from [Tiny Tapeout's recommended SPI Pmod arrangement](https://tinytapeout.com/specs/pinouts/); external hardware must be wired to this project's map.

## Files and verification

| Path | Purpose |
| --- | --- |
| `src/spi_master.v` | SPI controller RTL |
| `src/project.v` | Tiny Tapeout wrapper and pin mapping |
| `src/config.json` | Physical flow settings; 100 ns clock period |
| `info.yaml` | Project metadata and pin labels |
| `spi_test/` | Standalone cocotb verification |
| `test/` | Top-level cocotb verification |
| `docs/info.md` | Operation and hardware test guide |

Install Icarus Verilog and the Python packages in `test/requirements.txt`, then activate that Python environment. From the project root:

```sh
cd spi_test
make -B
python -m cocotb_tools.check_results results.xml

cd ../test
make -B
python -m cocotb_tools.check_results results.xml
```

Each suite has seven tests: reset/idle, full duplex, data patterns, consecutive transfers, START while busy, reset during transfer, and seeded random transfers. The integration suite also checks pin directions. See [test/README.md](test/README.md) for gate-level simulation after hardening.

## GDS build and submission

The repository's GitHub Actions workflows run RTL tests, build GDS with LibreLane, run Tiny Tapeout precheck and gate-level tests, and publish a viewer. Review results for the exact commit. For a local build, use the [Tiny Tapeout local hardening guide](https://tinytapeout.com/guides/local-hardening/) and match the PDK and LibreLane version from `.github/workflows/gds.yaml`.

The top module is `tt_um_m_ohitt_spi`. Keep that name aligned in `src/project.v`, `info.yaml`, and `test/tb.v`. More usage details are in [docs/info.md](docs/info.md).
