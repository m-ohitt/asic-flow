
# Makefile
# Tiny Tapeout SPI integration verification

# ==========================================
# 1. DEFAULT CONFIGURATION
# ==========================================

SIM ?= icarus
FST ?= -fst
TOPLEVEL_LANG ?= verilog

SRC_DIR = $(abspath $(CURDIR)/../src)

PROJECT_SOURCES = project.v spi_master.v


# ==========================================
# 2. RTL / GATE-LEVEL SIMULATION SELECTION
# ==========================================

ifneq ($(GATES),yes)

# RTL simulation

SIM_BUILD = sim_build/rtl

VERILOG_SOURCES += $(addprefix $(SRC_DIR)/,$(PROJECT_SOURCES))

else

# Gate-level simulation

SIM_BUILD = sim_build/gl

COMPILE_ARGS += -DGL_TEST
COMPILE_ARGS += -DFUNCTIONAL
COMPILE_ARGS += -DSIM

# IHP Process Design Kit

PDK ?= ihp-sg13cmos5l

PDK_CELL_PREFIX = $(patsubst ihp-%,%,$(PDK))

PDK_LIBS_REF = $(PDK_ROOT)/$(PDK)/libs.ref

# IO cell models

VERILOG_SOURCES += $(PDK_LIBS_REF)/$(PDK_CELL_PREFIX)_io/verilog/$(PDK_CELL_PREFIX)_io.v

# UDP models, if present

VERILOG_SOURCES += $(wildcard $(PDK_LIBS_REF)/$(PDK_CELL_PREFIX)_stdcell/verilog/$(PDK_CELL_PREFIX)_udp.v)

# Standard cell models

VERILOG_SOURCES += $(PDK_LIBS_REF)/$(PDK_CELL_PREFIX)_stdcell/verilog/$(PDK_CELL_PREFIX)_stdcell.v

# Generated gate-level netlist

VERILOG_SOURCES += $(CURDIR)/gate_level_netlist.v

endif


# ==========================================
# 3. COMPILER CONFIGURATION
# ==========================================

COMPILE_ARGS += -I$(SRC_DIR)


# ==========================================
# 4. SIMULATION TESTBENCH
# ==========================================

VERILOG_SOURCES += $(CURDIR)/tb.v

COCOTB_TOPLEVEL = tb

COCOTB_TEST_MODULES = test


# ==========================================
# 5. INCLUDE COCOTB BUILD RULES
# ==========================================

include $(shell cocotb-config --makefiles)/Makefile.sim
