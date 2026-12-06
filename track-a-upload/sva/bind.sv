// sva/bind.sv -- attach the checker inside rv32i_core; .* connects by name,
// so the checker watches internal signals (pc, jump, beq_taken, ...) as well as ports.
bind rv32i_core core_checker u_checker (.*);
