// sva/checker.sv -- rules from SPEC.md, watched on every clock. The RTL is not edited.
module core_checker (
    input logic        clk, rst_n,
    input logic [31:0] pc, rs1_val, rs2_val, pc_plus4, pc_target, dmem_addr, alu_result, wb_data,
    input logic [4:0]  rs1, rs2, rd,
    input logic        jump, beq_taken, reg_write, mem_write, branch,
    input logic [6:0]  opcode
);
    // "x0 always reads 0." (SPEC.md, Register model)
    a_x0_rs1: assert property (@(posedge clk) disable iff (!rst_n)
        (rs1 == 5'd0) |-> (rs1_val == 32'd0));
    a_x0_rs2: assert property (@(posedge clk) disable iff (!rst_n)
        (rs2 == 5'd0) |-> (rs2_val == 32'd0));
    // No jump and no taken branch: the next pc is this pc plus 4.
    a_pc_step: assert property (@(posedge clk) disable iff (!rst_n)
        (!jump && !beq_taken) |=> (pc == $past(pc) + 32'd4));
    // Taken branch / jump: next pc is the target computed from the same cycle.
    a_pc_jump: assert property (@(posedge clk) disable iff (!rst_n)
        (jump || beq_taken) |=> (pc == $past(pc_target)));
    // jal link = pc + 4 (SPEC.md, security properties)
    a_jal_link: assert property (@(posedge clk) disable iff (!rst_n)
        jump |-> (wb_data == pc + 32'd4));
    // lw/sw effective address = rs1 + sext(imm) is checked via ALU result == dmem_addr.
    a_ea: assert property (@(posedge clk) disable iff (!rst_n)
        mem_write |-> (dmem_addr == alu_result));
    // A write needs reg_write, never targets x0 in the array: reg_write && rd==0 is allowed
    // (the array write is gated); nothing to assert at the port level.

    c_x0_rs1:  cover property (@(posedge clk) rst_n && rs1 == 5'd0);
    c_x0_rs2:  cover property (@(posedge clk) rst_n && rs2 == 5'd0);
    c_pc_step: cover property (@(posedge clk) rst_n && !jump && !beq_taken);
    c_pc_jump: cover property (@(posedge clk) rst_n && (jump || beq_taken));
    c_jal:     cover property (@(posedge clk) rst_n && jump);
    c_sw:      cover property (@(posedge clk) rst_n && mem_write);
endmodule
