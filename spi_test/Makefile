
# Simulator selection
SIM ?= icarus

# Hardware language
TOPLEVEL_LANG = verilog

# RTL source files
VERILOG_SOURCES = $(abspath ../src/spi_master.v)

# Top-level Verilog module
COCOTB_TOPLEVEL = spi_master

# Python testbench module
COCOTB_TEST_MODULES = test_spi

# Configurable clock divider
SPI_CLK_DIV ?= 4
export SPI_CLK_DIV

# Compiler options
COMPILE_ARGS += -g2012
COMPILE_ARGS += -Wall

# Override the Verilog parameter
COMPILE_ARGS += -Pspi_master.CLK_DIV=$(SPI_CLK_DIV)

# Simulation timescale
COCOTB_HDL_TIMEUNIT = 1ns
COCOTB_HDL_TIMEPRECISION = 1ps

# Enable waveform generation
WAVES ?= 1

# Import cocotb build rules
include $(shell cocotb-config --makefiles)/Makefile.sim
