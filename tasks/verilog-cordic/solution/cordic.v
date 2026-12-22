module cordic(
    input  wire              clk,
    input  wire              rst,
    input  wire              start,
    input  wire [15:0]       phase,
    output reg               done,
    output reg signed [15:0] sin_out,
    output reg signed [15:0] cos_out
);

    reg signed [19:0] x_r, y_r, z_r;
    reg [3:0]         cnt;
    reg               busy;

    reg signed [19:0] atan_val;
    reg signed [19:0] tmp_x, tmp_y;
    reg               d;
    reg signed [19:0] phase_ext;
    reg               neg_x;

    // Combinational atan lookup
    always @(*) begin
        case (cnt)
            4'd0:  atan_val = 20'sd8192;
            4'd1:  atan_val = 20'sd4836;
            4'd2:  atan_val = 20'sd2555;
            4'd3:  atan_val = 20'sd1297;
            4'd4:  atan_val = 20'sd651;
            4'd5:  atan_val = 20'sd326;
            4'd6:  atan_val = 20'sd163;
            4'd7:  atan_val = 20'sd81;
            4'd8:  atan_val = 20'sd41;
            4'd9:  atan_val = 20'sd20;
            4'd10: atan_val = 20'sd10;
            4'd11: atan_val = 20'sd5;
            4'd12: atan_val = 20'sd3;
            4'd13: atan_val = 20'sd1;
            4'd14: atan_val = 20'sd1;
            default: atan_val = 20'sd0;
        endcase
    end

    // Sign-extend phase[14:0] to 20 bits (always from bit 14, all quadrants)
    always @(*) begin
        phase_ext = {{5{phase[14]}}, phase[14:0]};
    end

    // Negate x for middle half of circle (quadrants 1 and 2)
    always @(*) begin
        neg_x = phase[15] ^ phase[14];
    end

    always @(posedge clk) begin
        if (rst) begin
            busy    <= 1'b0;
            done    <= 1'b0;
            cnt     <= 4'd0;
            x_r     <= 20'sd0;
            y_r     <= 20'sd0;
            z_r     <= 20'sd0;
            sin_out <= 16'sd0;
            cos_out <= 16'sd0;
        end else begin
            done <= 1'b0;

            if (!busy && start) begin
                busy <= 1'b1;
                cnt  <= 4'd0;
                if (neg_x)
                    x_r <= -20'sd159188;
                else
                    x_r <= 20'sd159188;
                y_r <= 20'sd0;
                z_r <= phase_ext;
            end else if (busy) begin
                if (cnt < 4'd15) begin
                    d = z_r[19];
                    if (d) begin
                        tmp_x = x_r + (y_r >>> cnt[3:0]);
                        tmp_y = y_r - (x_r >>> cnt[3:0]);
                        z_r   <= z_r + atan_val;
                    end else begin
                        tmp_x = x_r - (y_r >>> cnt[3:0]);
                        tmp_y = y_r + (x_r >>> cnt[3:0]);
                        z_r   <= z_r - atan_val;
                    end
                    x_r <= tmp_x;
                    y_r <= tmp_y;
                    cnt <= cnt + 4'd1;
                end else begin
                    // Round: add 8 before arithmetic right shift by 4
                    sin_out <= (y_r + 20'sd8) >>> 4;
                    cos_out <= (x_r + 20'sd8) >>> 4;
                    done    <= 1'b1;
                    busy    <= 1'b0;
                end
            end
        end
    end

endmodule
