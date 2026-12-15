module tb;

reg clk;
reg rst;
reg start;
reg [15:0] phase;
wire done;
wire signed [15:0] sin_out;
wire signed [15:0] cos_out;

cordic dut (
    .clk   (clk),
    .rst   (rst),
    .start (start),
    .phase (phase),
    .done  (done),
    .sin_out(sin_out),
    .cos_out(cos_out)
);

reg [15:0] phases [0:511];

integer i, j;
integer reset_ok;
integer ok;

reg signed [15:0] saved_sin;
reg signed [15:0] saved_cos;

task tick;
    begin
        #5 clk = 1;
        #5 clk = 0;
    end
endtask

initial begin
    clk = 0;
    rst = 1;
    start = 0;
    phase = 0;

    reset_ok = 1;
    rst = 1;
    tick;
    if (done !== 0) reset_ok = 0;
    rst = 0;
    start = 1;
    tick;
    start = 0;
    tick;
    tick;
    tick;
    tick;
    rst = 1;
    tick;
    if (done !== 0) reset_ok = 0;
    rst = 0;
    for (i = 0; i < 18; i = i + 1) begin
        tick;
        if (done !== 0)
            reset_ok = 0;
    end

    $display("RESET %0d", reset_ok);

    $readmemh("phase.hex", phases);

    for (i = 0; i < 512; i = i + 1) begin
        ok = 1;
        start = 1;
        phase = phases[i];
        tick;
        if (done !== 0)
            ok = 0;
        for (j = 1; j <= 16; j = j + 1) begin
            phase = phase + 1;
            start = (j == 5 && i % 4 == 0);
            tick;
            if (done !== (j == 16))
                ok = 0;
        end

        // Preserve sampled signed outputs before idle
        saved_sin = sin_out;
        saved_cos = cos_out;

        // After every 7th vector (i%7==6) insert 3 idle ticks
        if (i % 7 == 6) begin
            for (j = 0; j < 3; j = j + 1) begin
                start = 0;
                tick;
                if (done !== 0)
                    ok = 0;
            end
        end

        $display("RESULT %0d %0d %0d %0d", i, ok, saved_sin, saved_cos);
    end

    $finish;
end

endmodule
