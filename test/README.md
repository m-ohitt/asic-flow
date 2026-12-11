# SPI Tiny Tapeout integration testbench

This testbench uses [cocotb](https://docs.cocotb.org/en/stable/) to drive the Tiny Tapeout top level and check the SPI master through its mapped pins. The standalone core tests are in `../spi_test/`. Both suites use a 10 MHz system clock. The integration suite checks all eight bidirectional pin directions as well as SPI behavior.

## Setting up

1. Activate the Python environment and install `requirements.txt`.
2. Keep `PROJECT_SOURCES` in [Makefile](Makefile) aligned with `info.yaml`.
3. If the top module is renamed, update [tb.v](tb.v), `../src/project.v`, and `../info.yaml` together.

## How to run

To run the RTL simulation:

```sh
make -B
python -m cocotb_tools.check_results results.xml
```

To run gate-level simulation, first harden with the PDK and LibreLane version selected by this repository's `.github/workflows/gds.yaml`. The current [Tiny Tapeout local hardening guide](https://tinytapeout.com/guides/local-hardening/) uses the IHP unpowered netlist at `../runs/wokwi/final/nl/{top_module}.nl.v`. Confirm that path in your actual run, then copy it to `gate_level_netlist.v`.

Then run:

```sh
make -B GATES=yes
python -m cocotb_tools.check_results results.xml
```

The gate-level run also needs `PDK_ROOT` and the selected IHP PDK cell models. An RTL pass and a gate-level pass are separate checks; read the test summary and warnings for both.

If you wish to save the waveform in VCD format instead of FST format, edit tb.v to use `$dumpfile("tb.vcd");` and then run:

```sh
make -B FST=
```

This will generate `tb.vcd` instead of `tb.fst`.

## How to view the waveform file

Using GTKWave

```sh
gtkwave tb.fst tb.gtkw
```

Using Surfer

```sh
surfer tb.fst
```
