module AND2 (
    input A1,
    input A2,
    output ZN
);
    assign ZN = A1 & A2;
endmodule

module OR2 (
    input A1,
    input A2,
    output ZN
);
    assign ZN = A1 | A2;
endmodule

module XOR2 (
    input A,
    input B,
    output Z
);
    assign Z = A ^ B;
endmodule