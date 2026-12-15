`timescale 1ns/1ps

module verify;

  reg clk, rst, start;
  reg  [15:0] phase;
  wire        done;
  wire signed [15:0] sin_out, cos_out;

  cordic dut (
    .clk(clk), .rst(rst), .start(start), .phase(phase),
    .done(done), .sin_out(sin_out), .cos_out(cos_out)
  );

  integer errors;
  integer i, j;

  task tick;
    begin
      #5 clk = 1'b1;
      #5 clk = 1'b0;
    end
  endtask

  initial begin
    clk = 1'b0; rst = 1'b0; start = 1'b0; phase = 16'd0;
    errors = 0;

    // Synchronous reset high aborts mid-operation
    rst = 1'b1;
    tick;
    if (done !== 1'b0) begin
      $display("ERROR reset: phase=%0d edge=0 done=%b", phase, done);
      errors = errors + 1;
    end
    rst = 1'b0;

    // Launch one transaction then 6 idle ticks then reset
    start = 1'b1; phase = 16'h4000;
    tick;
    start = 1'b0;
    for (j = 0; j < 6; j = j + 1) tick;
    rst = 1'b1;
    tick;
    if (done !== 1'b0) begin
      $display("ERROR abort: phase=%0d edge=7 done=%b", 16'h4000, done);
      errors = errors + 1;
    end
    rst = 1'b0;

    // Check 18 idle ticks done low after reset
    for (j = 0; j < 18; j = j + 1) begin
      tick;
      if (done !== 1'b0) begin
        if (errors < 3) begin
          $display("ERROR idle: phase=%0d edge=%0d done=%b", phase, j, done);
        end
        errors = errors + 1;
      end
    end

    // Sweep i = 0..65535
    for (i = 0; i < 65536; i = i + 1) begin
      start = 1'b1; phase = i[15:0];
      tick; // acceptance edge 0
      if (done !== 1'b0) begin
        if (errors < 3)
          $display("ERROR accept: phase=%0d edge=0 done=%b", i, done);
        errors = errors + 1;
      end
      start = 1'b0;

      for (j = 1; j <= 16; j = j + 1) begin
        // Change phase during processing (ignored)
        phase = phase + 16'd1;

        // Inject ignored busy start at j=4 on every fourth i
        if (j == 4 && (i % 4 == 0)) begin
          start = 1'b1;
        end

        tick;

        // Check done === (j==16) on every tick including early
        if (done !== (j == 16 ? 1'b1 : 1'b0)) begin
          if (errors < 3)
            $display("ERROR sweep: phase=%0d edge=%0d done=%b", i, j, done);
          errors = errors + 1;
        end

        // Clear busy start after one tick
        if (j == 4 && (i % 4 == 0)) begin
          start = 1'b0;
        end

        // Print value after edge 16
        if (j == 16) begin
          $display("VALUE %0d %0d %0d", i, sin_out, cos_out);
        end
      end

      // Next start immediately at edge 17 (next iteration's acceptance edge)
    end

    // After sweep extra idle check done low
    for (j = 0; j < 18; j = j + 1) begin
      tick;
      if (done !== 1'b0) begin
        if (errors < 3)
          $display("ERROR post: phase=%0d edge=%0d done=%b", 65535, j, done);
        errors = errors + 1;
      end
    end

    $display("ERRORS %0d", errors);
    $finish;
  end

endmodule
