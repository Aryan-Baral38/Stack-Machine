# stack_machine.py
import operator
import sys
from lexer_and_parser import lexer, Parser, get_filename, Instruction
from collections.abc import Callable
from typing import Any, NoReturn


class STACK_MACHINE:
    def __init__(self, size):
        self.SP: int = 0
        # print("SIZE:" ,size)
        self.stack_size: int = size
        self.address: list[Any] = ["NaN" for x in range(self.stack_size)]
        self.call_stack: list[Any] = [0] * 10
        self.call_SP: int = 0
        self.no_of_var: int = 10
        self.variables: list[Any] = ["NaN"] * self.no_of_var
        self.labels: dict[str, int] = {}  # map of the position of each label
        self.PC: int = 0

    def inrSP(self) -> None:
        if self.SP < self.stack_size:
            self.SP += 1
        else:
            self.error(
                "Stack overflow, Stack pointer exceeds stack size", "stack_overflow"
            )

    def dcrSP(self) -> None:
        if self.SP > 0:
            self.SP -= 1
        else:
            self.error("Stack underflow, Negative SP")

    def JMP(self, arg_label: str) -> None:
        if not arg_label in self.labels:
            self.error(f"<{arg_label}> Label doesnt exist")

        self.PC = self.labels[arg_label] + 1

    def JNZ(self, arg_label: str) -> None:
        if not arg_label in self.labels:
            self.error(f"<{arg_label}> Label doesnt exist")
        a = self.POP()
        if a != 0:
            self.PC = self.labels[arg_label] + 1
            self.PC = self.labels[arg_label] + 1

    def JZ(self, arg_label):
        if not arg_label in self.labels:
            self.error(f"<{arg_label}> Label doesnt exist")

        a = self.POP()
        if a == 0:
            self.PC = self.labels[arg_label] + 1

    def PUSH(self, value: int | str) -> None:
        if isinstance(value, str) and value.startswith("@A"):
            value = self.read_variable(value)
        if self.SP >= self.stack_size:
            self.error("Stack overflow, pushing outside stack", "stack_overflow")
        self.address[self.SP] = value
        self.inrSP()

    def POP(self) -> int:
        if self.SP <= 0:
            self.error("Stack underflow", "stack_underflow")
        val = self.address[self.SP - 1]
        self.address[self.SP - 1] = "NaN"
        self.dcrSP()
        return val

    def DUP(self) -> None:
        if self.SP < 1:
            self.error("Stack underflow, nothing to duplicate")
        self.PUSH(self.address[self.SP - 1])

    def SWAP(self) -> None:
        if self.SP < 2:
            self.error("Nothing to swap, Stack underflow")
        a = self.address[self.SP - 2]
        self.address[self.SP - 2] = self.address[self.SP - 1]
        self.address[self.SP - 1] = a

    def OVER(self) -> None:
        if self.SP < 2:
            self.error("Stack underflow", "stack_overflow")
        self.PUSH(self.address[self.SP - 2])

    # sub-routines
    def CALL(self, arg_label: str) -> None:
        # print("Inside CALL")
        if arg_label not in self.labels:
            self.error(f"<{arg_label}> Label doesnt exist")
        if self.call_SP >= len(self.call_stack):
            self.error("Call Stack Overflow", "call_stack_overflow")

        # Dont be confused:
        # By the time this function is called, the SP already points to the next token (return adress)
        self.call_stack[self.call_SP] = self.PC
        self.call_SP += 1
        self.PC = self.labels[arg_label] + 1

    def RET(self) -> None:
        # print("call_stack", self.call_stack)
        # print("call_SP", self.call_SP)
        if self.call_SP == 0:
            self.error("Call stack underflow", "call_stack_underflow")
        self.call_SP -= 1
        self.PC = self.call_stack[self.call_SP]

    # Arithmetic and Logical operations
    def binary_op(self, op_func) -> None:
        b = self.POP()
        a = self.POP()
        self.PUSH(op_func(a, b))

    def ADD(self) -> None:
        self.binary_op(operator.add)

    def SUB(self) -> None:
        self.binary_op(operator.sub)

    def MUL(self) -> None:
        self.binary_op(operator.mul)

    def DIV(self) -> None:
        self.binary_op(operator.floordiv)

    def MOD(self) -> None:
        self.binary_op(operator.mod)

    def AND(self) -> None:
        self.binary_op(operator.and_)

    def OR(self) -> None:
        self.binary_op(operator.or_)

    def XOR(self) -> None:
        self.binary_op(operator.xor)

    def read_variable(self, name: str) -> int:
        _, index = self.is_valid_address(name)
        if not name.startswith("@A"):
            self.error("Integer or Variable expected")
        if self.variables[index] == "NaN":
            self.error(f"Variable '{name}' in uninitialized")
        return self.variables[index]

    def check_shift(self, val: int) -> int:
        if val < 0:
            self.error("Shift count cannot be negative")
        return val

    def SHR(self, val: int | str) -> None:
        if isinstance(val, str):
            val = self.read_variable(val)
        self.PUSH(self.POP() >> self.check_shift(val))

    def SHL(self, val=int | str) -> None:
        if isinstance(val, str):
            val = self.read_variable(val)
        self.PUSH(self.POP() >> self.check_shift(val))

    def EQ(self) -> None:
        self.binary_op(operator.eq)

    def LT(self) -> None:
        self.binary_op(operator.lt)

    def GT(self) -> None:
        self.binary_op(operator.gt)

    def GE(self) -> None:
        self.binary_op(operator.ge)

    def LE(self) -> None:
        self.binary_op(operator.le)

    def NOT(self) -> None:
        a = self.POP()
        self.PUSH(operator.invert(a))

    def INR(self) -> None:
        a = self.POP()
        self.PUSH(a + 1)

    def DCR(self) -> None:
        a = self.POP()
        self.PUSH(a - 1)

    def check_label(self, val: str) -> None:
        if val not in self.labels:
            self.error("Label Error")

    # Memory Access
    def LOAD(self, address):
        address_type, address = self.is_valid_address(address)
        if address_type == "variable":
            self.PUSH(self.variables[address])
            return
        elif address_type == "memory":
            self.PUSH(self.address[address])

    def STORE(self, address):
        a = self.POP()
        address_type, address = self.is_valid_address(address)
        if address_type == "variable":
            self.variables[address] = a
            return
        if address_type == "memory":
            self.address[address] = a

    def is_valid_address(self, val: str) -> tuple[str, int]:

        if val.startswith("@A"):
            raw_index = val.removeprefix("@A")
            try:
                var_address = int(raw_index)
            except ValueError:
                self.error(f"Invalid variable address format: '{val}'")
            if var_address >= self.no_of_var:
                self.error("Stack overflow", "stack_overflow")
            if var_address < 0:
                self.error("Stacl underflow")
            return ("variable", var_address)

        # Memory Address: *<index>
        if val.startswith("*"):
            raw_index = val.removeprefix("*")
            try:
                mem_address = int(raw_index)
            except ValueError:
                self.error(f"Invalid memory address format: '{val}'")

            if mem_address >= self.stack_size:
                self.error("Stack overflow", "stack_overflow")
            if mem_address < 0:
                self.error("Stack underflow")
            return ("memory", mem_address)

        self.error("Invalid memory or variable address")

    def HALT(self) -> None:
        self.quit()

    def quit(self) -> None:
        print("Evaluated value: ", self.address[self.SP - 1], "at address", self.SP - 1)
        print("Stack")
        show = 0
        if self.stack_size < 10:
            show = self.stack_size
        else:
            show = 10
        for i in range(show):
            if i == self.SP - 1:
                print(f"[{i}]: --> {self.address[i]}")
            else:
                print(f"[{i}]: {self.address[i]}")
        if self.SP > 9:
            print(".\n.\n.")
            print(f"[{self.SP}]: -> {self.address[self.SP]}")

        # print("output buffer: ", self.output_buffer)
        no_var_used = True
        print("variables:")
        for i in range(len(self.variables)):
            if self.variables[i] != "NaN":
                no_var_used = False
                print(f"@a{i} = {self.variables[i]}")
        if no_var_used:
            print("No variables used")
        sys.exit()

    def error(self, error_msg: str, code: str | None = None) -> NoReturn:
        disp = ""
        match code:
            case "stack_overflow":
                disp = f"Stack upto address {self.stack_size - 1} but accessing address {self.SP}"
            case "call_stack_overflow":
                ...
            case "call_stack_underflow":
                disp = "RET executed on an empty call stack"

        print(
            "Exec Error:",
            error_msg,
            f":{disp}:",
            "line",
            self.parsed_instructions[self.PC - 1][0],
        )
        sys.exit()

    # lexing and executing


class Execution(STACK_MACHINE):
    def __init__(self, parsed_instructions, size):
        super().__init__(size)
        self.parsed_instructions = parsed_instructions
        self.no_of_instructions = len(self.parsed_instructions)
        self.map_labels()
        self.execute()

    @property
    def line_no(self) -> int:
        return self.parsed_instructions[self.PC][0]

    # map labels to their location in the list of instruction
    def map_labels(self) -> None:
        pos = 0
        while pos < self.no_of_instructions:
            instruction = self.parsed_instructions[pos]
            opcode = instruction[1]
            operand = instruction[2]
            if opcode == "label":
                if operand in self.labels:
                    self.error("Label already used")
                self.labels[operand] = pos
            pos += 1

    def execute(self) -> None:
        # print("parsed_instructions: " ,self.parsed_instructions)
        while self.PC < self.no_of_instructions:
            instruction = self.parsed_instructions[self.PC]

            opcode = instruction[1]
            operand = instruction[2]
            self.PC += 1
            match opcode:
                # stack size is already initialized
                case "label":
                    pass
                    # self.check_label(operand)
                case "DUP":
                    self.DUP()
                case "JMP":
                    self.JMP(operand)
                case "JNZ":
                    self.JNZ(operand)
                case "JZ":
                    self.JZ(operand)
                case "CALL":
                    self.CALL(operand)
                case "RET":
                    self.RET()

                case "OVER":
                    self.OVER()

                case "STACK_SIZE":
                    pass

                case "SWAP":
                    self.SWAP()

                case "POP":
                    self.POP()

                case "PUSH":
                    self.PUSH(operand)
                # Arithmetic and logcal operations
                case "ADD":
                    self.ADD()
                case "SUB":
                    self.SUB()

                case "MUL":
                    self.MUL()

                case "DIV":
                    self.DIV()

                case "MOD":
                    self.MOD()

                case "AND":
                    self.AND()

                case "OR":
                    self.OR()

                case "XOR":
                    self.XOR()

                case "SHL":
                    self.SHL(operand)
                case "SHR":
                    self.SHR(operand)
                case "EQ":
                    self.EQ()

                case "LT":
                    self.LT()

                case "GT":
                    self.GT()

                case "GE":
                    self.GE()
                case "LE":
                    self.LE()

                case "NOT":
                    self.NOT()

                case "INR":
                    self.INR()

                case "DCR":
                    self.DCR()

                # mem Access
                case "LOAD":
                    self.LOAD(operand)

                case "STORE":
                    self.STORE(operand)

                case "HALT":
                    self.HALT()

                case _:
                    sys.exit(f"Invalid opcode: '{opcode}' found during execution")


if __name__ == "__main__":
    filename = get_filename(debugging=False)
    tokens = lexer(filename)
    parser_obj = Parser(tokens)
    instructions_list = parser_obj.parse()
    size = instructions_list[0][2]
    m = Execution(instructions_list, size)
