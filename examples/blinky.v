// Simple LED blinker module for testing
module blinky(
    input clk,
    output reg led
);
    reg [23:0] counter = 0;  // Initialize for simulation

    initial begin
        led = 0;
    end

    always @(posedge clk) begin
        counter <= counter + 1;
        led <= counter[23];
    end
endmodule
