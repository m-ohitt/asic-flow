/*
 * Copyright (c) 2026 Mohit Sharma
 * SPDX-License-Identifier: Apache-2.0
 */

`default_nettype none

module tt_um_m_ohitt_spi (
    input  wire [7:0] ui_in,    // Dedicated inputs
    output wire [7:0] uo_out,   // Dedicated outputs
    input  wire [7:0] uio_in,   // IOs: Input path
    output wire [7:0] uio_out,  // IOs: Output path
    output wire [7:0] uio_oe,   // IOs: Enable path (active high: 0=input, 1=output)
    input  wire       ena,      // always 1 when the design is powered, so you can ignore it
    input  wire       clk,      // clock
    input  wire       rst_n     // reset_n - low to reset
);
  spi_master #(
        .CLK_DIV(4)
    ) spi_module (

        // System interface
        .clk       (clk),
        .reset_n   (rst_n),

        // Host interface
        .start     (uio_in[0]),
        .tx_data   (ui_in),
        .rx_data   (uo_out),
        .busy      (uio_out[5]),
        .done      (uio_out[6]),

        // SPI interface
        .miso      (uio_in[1]),
        .mosi      (uio_out[2]),
        .sclk      (uio_out[3]),
        .cs_n      (uio_out[4])
    );

     // ==========================================
    // 2. BIDIRECTIONAL PIN CONFIGURATION
    // ==========================================

    // 0 = Input
    // 1 = Output
    assign uio_oe = 8'b01111100;


    // ==========================================
    // 3. UNUSED OUTPUT CONNECTIONS
    // ==========================================

    assign uio_out[0] = 1'b0;
    assign uio_out[1] = 1'b0;
    assign uio_out[7] = 1'b0;


    // ==========================================
    // 4. UNUSED INPUT SIGNALS
    // ==========================================

    wire _unused = &{ena, uio_in[7:2], 1'b0}; //Tiny Tapeout convention


endmodule
`default_nettype wire
