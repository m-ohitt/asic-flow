## How it works

This baseline project exercises the Tiny Tapeout ASIC flow using the original combinational 8-bit adder. It is not yet an SPI controller.

The circuit adds the unsigned inputs ui_in[7:0] and uio_in[7:0]. The output uo_out[7:0] contains the low eight bits of the sum, so addition wraps modulo 256. All bidirectional pins are configured as inputs. The adder does not use the clock or reset.

## How to test

For simulation, activate the project Python environment, change into the test directory, and run make -B. Then run python -m cocotb_tools.check_results results.xml.

The supplied cocotb test enables the design, applies reset, drives ui_in to 20 and uio_in to 30, and checks that uo_out equals 50. Other useful checks are 0 + 0 = 0 and 255 + 1 = 0 because the output is eight bits wide.

On hardware, select the design, drive the two input bytes, and observe the output byte. There is no clock-frequency requirement for this combinational baseline.

## External hardware

No external hardware is required for simulation. Hardware testing requires the Tiny Tapeout demo board and a way to drive and observe the digital pins.
