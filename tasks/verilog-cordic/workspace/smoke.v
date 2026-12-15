// iverilog -o smoke cordic.v smoke.v && vvp smoke
`timescale 1ns/1ps
module smoke;
  reg clk = 0, rst = 0, start = 0;
  reg [15:0] phase;
  wire done;
  wire signed [15:0] sin_out, cos_out;

  cordic dut(.clk(clk), .rst(rst), .start(start), .phase(phase),
             .done(done), .sin_out(sin_out), .cos_out(cos_out));

  always #5 clk = ~clk;

  task run_phase;
    input [15:0] p;
    input signed [15:0] exp_sin;
    input signed [15:0] exp_cos;
    integer i;
    begin
      @(posedge clk);
      phase <= p;
      start <= 1;
      @(posedge clk);
      start <= 0;
      for (i = 0; i < 16; i = i + 1)
        @(posedge clk);
      #1;
      $display("phase=%0d sin=%0d(exp %0d) cos=%0d(exp %0d) done=%b",
               p, sin_out, exp_sin, cos_out, exp_cos, done);
    end
  endtask

  initial begin
    @(posedge clk);
    rst <= 1;
    @(posedge clk);
    rst <= 0;
    @(posedge clk);
    run_phase(0, 0, 16384);
    run_phase(16384, 16384, 0);
    run_phase(32768, 0, -16384);
    run_phase(49152, -16384, 0);
    $display("done");
    $finish;
  end
endmodule
