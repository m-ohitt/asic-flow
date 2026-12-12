/*
 * Copyright (c) 2026 Mohit Sharma
 * SPDX-License-Identifier: Apache-2.0
 */

`default_nettype none

module spi_master #(parameter CLK_DIV = 4)(
  // System Interface
  input wire clk,
  input wire reset_n,
  // Host Interface
  input wire start,
  input wire [7:0] tx_data,
  output reg [7:0] rx_data,
  output reg busy,
  output reg done,
  //SPI Interface
  input wire miso,
  output reg mosi,
  output reg sclk,
  output reg cs_n
);
//Clock Divider Logic
localparam DIV_WIDTH = (CLK_DIV <= 1) ? 1 : $clog2(CLK_DIV) ;
reg [DIV_WIDTH-1 : 0] clk_count;

reg [7:0] tx_shift;
reg [7:0] rx_shift;

reg [3:0] bit_count;

//FSM States
localparam IDLE = 3'd0;
localparam LOAD = 3'd1;
localparam SAMPLE = 3'd2;
localparam SHIFT = 3'd3;
localparam FINISH = 3'd4;

reg [2:0] state;

//Combinational Clock enable signal;
localparam DIV_MAX = CLK_DIV - 1;
wire half_period_done;
assign half_period_done = (clk_count == DIV_MAX[DIV_WIDTH-1:0]);

always @(posedge clk or negedge reset_n) begin
    if(!reset_n) begin 
        state <= IDLE;
        tx_shift <= 8'b0;
        rx_shift <= 8'b0;
        rx_data <= 8'b0;

        bit_count <= 4'b0;
        clk_count <= 0;

        sclk <= 1'b0;
        mosi <= 1'b0;
        cs_n <= 1'b1;
        
        busy <= 1'b0;
        done <= 1'b0;

    end else begin
        done <= 1'b0;
        case (state) 
            IDLE: begin
                sclk <= 1'b0;
                cs_n      <= 1'b1;
                busy      <= 1'b0;
                clk_count <= 0;
                bit_count <= 0;

                if(start) begin 
                    tx_shift <= tx_data;
                    rx_shift <= 8'b0;
                    busy <= 1'b1;
                    state <= LOAD;
                end
            end
            LOAD : begin 
                cs_n <= 1'b0;
                sclk <= 1'b0;
                mosi <= tx_shift[7];
                clk_count <= 0;
                bit_count <= 0;
                state <= SAMPLE;
            end
            SAMPLE : begin 
                if(half_period_done) begin 
                    clk_count <= 0;
                    sclk <= 1'b1;
                    rx_shift <= {rx_shift[6:0],miso};
                    bit_count <= bit_count + 1'b1;
                    state <= SHIFT;
                end else begin 
                    clk_count <= clk_count + 1'b1;
                end
            end
            SHIFT: begin 
                if(half_period_done) begin 
                    clk_count <= 0;
                    sclk <= 1'b0;
                    if (bit_count == 4'd8) begin
                        state <= FINISH;
                    end else begin
                        tx_shift <= {tx_shift[6:0], 1'b0};
                        mosi <= tx_shift[6];
                        state <= SAMPLE;
                    end
                end else begin
                    clk_count <= clk_count + 1'b1;
                end
            end
            FINISH: begin
                if (half_period_done) begin
                    clk_count <= 0;
                    cs_n <= 1'b1;
                    rx_data <= rx_shift;
                    busy <= 1'b0;
                    done <= 1'b1;
                    state <= IDLE;
                end else begin
                    clk_count <= clk_count + 1'b1;
                end
            end
            default: begin

                    state     <= IDLE;
                    sclk      <= 1'b0;
                    cs_n      <= 1'b1;
                    busy      <= 1'b0;
                    mosi      <= 1'b0;
                    clk_count <= 0;
                    bit_count <= 0;
            end
        endcase
    end
end
endmodule

`default_nettype wire
