// Testbench for blinky module
`timescale 1ns/1ps

module blinky_tb;
    // Testbench signals
    reg clk;
    wire led;

    // Instantiate the design under test
    blinky dut (
        .clk(clk),
        .led(led)
    );

    // Clock generation: 10ns period (100MHz)
    initial begin
        clk = 0;
        forever #5 clk = ~clk;
    end

    // Test sequence
    integer i;
    reg led_prev;
    integer toggle_count;

    initial begin
        // Optional: dump waveforms
        $dumpfile("output/sim/blinky.vcd");
        $dumpvars(0, blinky_tb);

        $display("========================================");
        $display("TESTBENCH: blinky_tb");
        $display("========================================");
        $display("Starting simulation...");
        $display("Watching for LED toggle (counter bit 23)");
        $display("");

        toggle_count = 0;
        led_prev = led;

        // Run for enough cycles to see LED toggle
        // Counter bit 23 toggles every 2^23 = 8,388,608 cycles
        // We'll run for 2^24 + some extra to see at least 2 toggles
        for (i = 0; i < 17000000; i = i + 1) begin
            @(posedge clk);

            // Detect LED toggle
            if (led !== led_prev) begin
                toggle_count = toggle_count + 1;
                $display("TOGGLE %0d: LED changed from %0d to %0d at cycle %0d",
                         toggle_count, led_prev, led, i);
                led_prev = led;
            end

            // Progress indicator every 1M cycles
            if (i % 1000000 == 0 && i > 0) begin
                $display("  Progress: %0d M cycles, LED=%0d", i/1000000, led);
            end
        end

        $display("");
        $display("========================================");
        if (toggle_count >= 2) begin
            $display("TEST PASSED: LED toggled %0d times", toggle_count);
            $display("STATUS: PASS");
        end else begin
            $display("TEST FAILED: LED only toggled %0d times (expected >= 2)", toggle_count);
            $display("STATUS: FAIL");
        end
        $display("========================================");

        $finish;
    end

    // Timeout watchdog
    initial begin
        #200000000; // 200ms timeout
        $display("");
        $display("ERROR: Simulation timeout!");
        $display("STATUS: TIMEOUT");
        $finish;
    end

endmodule
