#!/usr/bin/env python3
"""A small two-pass 6502 assembler.

Supported features:
- Labels: `start:`
- Directives: `.org`, `.byte`, `.word`
- Number formats: decimal (42), hex ($2A / 0x2A), binary (%101010), char ('A')
- Comments: `; comment`
- Addressing modes:
  implied, accumulator, immediate, zero page, zero page,X, zero page,Y,
  absolute, absolute,X, absolute,Y, indirect, (indirect,X), (indirect),Y,
  relative (for branch instructions)
"""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple


class AssemblerError(Exception):
    pass


@dataclass
class ParsedLine:
    line_no: int
    label: str | None
    op: str | None
    args: str | None
    raw: str


BRANCH_MNEMONICS = {"BCC", "BCS", "BEQ", "BMI", "BNE", "BPL", "BVC", "BVS"}

# Official 6502 opcodes.
OPCODES: Dict[Tuple[str, str], int] = {
    ("ADC", "imm"): 0x69,
    ("ADC", "zp"): 0x65,
    ("ADC", "zpx"): 0x75,
    ("ADC", "abs"): 0x6D,
    ("ADC", "absx"): 0x7D,
    ("ADC", "absy"): 0x79,
    ("ADC", "indx"): 0x61,
    ("ADC", "indy"): 0x71,
    ("AND", "imm"): 0x29,
    ("AND", "zp"): 0x25,
    ("AND", "zpx"): 0x35,
    ("AND", "abs"): 0x2D,
    ("AND", "absx"): 0x3D,
    ("AND", "absy"): 0x39,
    ("AND", "indx"): 0x21,
    ("AND", "indy"): 0x31,
    ("ASL", "acc"): 0x0A,
    ("ASL", "zp"): 0x06,
    ("ASL", "zpx"): 0x16,
    ("ASL", "abs"): 0x0E,
    ("ASL", "absx"): 0x1E,
    ("BCC", "rel"): 0x90,
    ("BCS", "rel"): 0xB0,
    ("BEQ", "rel"): 0xF0,
    ("BIT", "zp"): 0x24,
    ("BIT", "abs"): 0x2C,
    ("BMI", "rel"): 0x30,
    ("BNE", "rel"): 0xD0,
    ("BPL", "rel"): 0x10,
    ("BRK", "impl"): 0x00,
    ("BVC", "rel"): 0x50,
    ("BVS", "rel"): 0x70,
    ("CLC", "impl"): 0x18,
    ("CLD", "impl"): 0xD8,
    ("CLI", "impl"): 0x58,
    ("CLV", "impl"): 0xB8,
    ("CMP", "imm"): 0xC9,
    ("CMP", "zp"): 0xC5,
    ("CMP", "zpx"): 0xD5,
    ("CMP", "abs"): 0xCD,
    ("CMP", "absx"): 0xDD,
    ("CMP", "absy"): 0xD9,
    ("CMP", "indx"): 0xC1,
    ("CMP", "indy"): 0xD1,
    ("CPX", "imm"): 0xE0,
    ("CPX", "zp"): 0xE4,
    ("CPX", "abs"): 0xEC,
    ("CPY", "imm"): 0xC0,
    ("CPY", "zp"): 0xC4,
    ("CPY", "abs"): 0xCC,
    ("DEC", "zp"): 0xC6,
    ("DEC", "zpx"): 0xD6,
    ("DEC", "abs"): 0xCE,
    ("DEC", "absx"): 0xDE,
    ("DEX", "impl"): 0xCA,
    ("DEY", "impl"): 0x88,
    ("EOR", "imm"): 0x49,
    ("EOR", "zp"): 0x45,
    ("EOR", "zpx"): 0x55,
    ("EOR", "abs"): 0x4D,
    ("EOR", "absx"): 0x5D,
    ("EOR", "absy"): 0x59,
    ("EOR", "indx"): 0x41,
    ("EOR", "indy"): 0x51,
    ("INC", "zp"): 0xE6,
    ("INC", "zpx"): 0xF6,
    ("INC", "abs"): 0xEE,
    ("INC", "absx"): 0xFE,
    ("INX", "impl"): 0xE8,
    ("INY", "impl"): 0xC8,
    ("JMP", "abs"): 0x4C,
    ("JMP", "ind"): 0x6C,
    ("JSR", "abs"): 0x20,
    ("LDA", "imm"): 0xA9,
    ("LDA", "zp"): 0xA5,
    ("LDA", "zpx"): 0xB5,
    ("LDA", "abs"): 0xAD,
    ("LDA", "absx"): 0xBD,
    ("LDA", "absy"): 0xB9,
    ("LDA", "indx"): 0xA1,
    ("LDA", "indy"): 0xB1,
    ("LDX", "imm"): 0xA2,
    ("LDX", "zp"): 0xA6,
    ("LDX", "zpy"): 0xB6,
    ("LDX", "abs"): 0xAE,
    ("LDX", "absy"): 0xBE,
    ("LDY", "imm"): 0xA0,
    ("LDY", "zp"): 0xA4,
    ("LDY", "zpx"): 0xB4,
    ("LDY", "abs"): 0xAC,
    ("LDY", "absx"): 0xBC,
    ("LSR", "acc"): 0x4A,
    ("LSR", "zp"): 0x46,
    ("LSR", "zpx"): 0x56,
    ("LSR", "abs"): 0x4E,
    ("LSR", "absx"): 0x5E,
    ("NOP", "impl"): 0xEA,
    ("ORA", "imm"): 0x09,
    ("ORA", "zp"): 0x05,
    ("ORA", "zpx"): 0x15,
    ("ORA", "abs"): 0x0D,
    ("ORA", "absx"): 0x1D,
    ("ORA", "absy"): 0x19,
    ("ORA", "indx"): 0x01,
    ("ORA", "indy"): 0x11,
    ("PHA", "impl"): 0x48,
    ("PHP", "impl"): 0x08,
    ("PLA", "impl"): 0x68,
    ("PLP", "impl"): 0x28,
    ("ROL", "acc"): 0x2A,
    ("ROL", "zp"): 0x26,
    ("ROL", "zpx"): 0x36,
    ("ROL", "abs"): 0x2E,
    ("ROL", "absx"): 0x3E,
    ("ROR", "acc"): 0x6A,
    ("ROR", "zp"): 0x66,
    ("ROR", "zpx"): 0x76,
    ("ROR", "abs"): 0x6E,
    ("ROR", "absx"): 0x7E,
    ("RTI", "impl"): 0x40,
    ("RTS", "impl"): 0x60,
    ("SBC", "imm"): 0xE9,
    ("SBC", "zp"): 0xE5,
    ("SBC", "zpx"): 0xF5,
    ("SBC", "abs"): 0xED,
    ("SBC", "absx"): 0xFD,
    ("SBC", "absy"): 0xF9,
    ("SBC", "indx"): 0xE1,
    ("SBC", "indy"): 0xF1,
    ("SEC", "impl"): 0x38,
    ("SED", "impl"): 0xF8,
    ("SEI", "impl"): 0x78,
    ("STA", "zp"): 0x85,
    ("STA", "zpx"): 0x95,
    ("STA", "abs"): 0x8D,
    ("STA", "absx"): 0x9D,
    ("STA", "absy"): 0x99,
    ("STA", "indx"): 0x81,
    ("STA", "indy"): 0x91,
    ("STX", "zp"): 0x86,
    ("STX", "zpy"): 0x96,
    ("STX", "abs"): 0x8E,
    ("STY", "zp"): 0x84,
    ("STY", "zpx"): 0x94,
    ("STY", "abs"): 0x8C,
    ("TAX", "impl"): 0xAA,
    ("TAY", "impl"): 0xA8,
    ("TSX", "impl"): 0xBA,
    ("TXA", "impl"): 0x8A,
    ("TXS", "impl"): 0x9A,
    ("TYA", "impl"): 0x98,
}


def parse_number(token: str, labels: Dict[str, int]) -> int:
    t = token.strip()
    if t in labels:
        return labels[t]
    if re.fullmatch(r"'.'", t):
        return ord(t[1])
    if t.startswith("$"):
        return int(t[1:], 16)
    if t.startswith("0x") or t.startswith("0X"):
        return int(t, 16)
    if t.startswith("%"):
        return int(t[1:], 2)
    return int(t, 10)


def split_csv(expr: str) -> List[str]:
    parts = [p.strip() for p in expr.split(",")]
    return [p for p in parts if p]


def parse_source(text: str) -> List[ParsedLine]:
    parsed: List[ParsedLine] = []
    for i, raw in enumerate(text.splitlines(), start=1):
        line = raw.split(";", 1)[0].strip()
        if not line:
            parsed.append(ParsedLine(i, None, None, None, raw))
            continue

        label = None
        if ":" in line:
            maybe_label, rest = line.split(":", 1)
            if maybe_label.strip() and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", maybe_label.strip()):
                label = maybe_label.strip()
                line = rest.strip()

        if not line:
            parsed.append(ParsedLine(i, label, None, None, raw))
            continue

        pieces = line.split(None, 1)
        op = pieces[0].upper()
        args = pieces[1].strip() if len(pieces) > 1 else None
        parsed.append(ParsedLine(i, label, op, args, raw))
    return parsed


def detect_mode(mnemonic: str, arg_text: str | None, labels: Dict[str, int]) -> Tuple[str, int | None]:
    if arg_text is None:
        return ("impl", None)
    arg = arg_text.strip()
    if arg.upper() == "A":
        return ("acc", None)
    if arg.startswith("#"):
        return ("imm", parse_number(arg[1:].strip(), labels))
    if arg.startswith("(") and arg.endswith(",X)"):
        return ("indx", parse_number(arg[1:-3].strip(), labels))
    if arg.startswith("(") and arg.endswith("),Y"):
        return ("indy", parse_number(arg[1:-3].strip(), labels))
    if arg.startswith("(") and arg.endswith(")"):
        return ("ind", parse_number(arg[1:-1].strip(), labels))

    m = re.fullmatch(r"(.+),\s*([XxYy])", arg)
    if m:
        value = parse_number(m.group(1).strip(), labels)
        idx = m.group(2).upper()
        if value <= 0xFF:
            return (("zpx" if idx == "X" else "zpy"), value)
        return (("absx" if idx == "X" else "absy"), value)

    value = parse_number(arg, labels)
    if mnemonic in BRANCH_MNEMONICS:
        return ("rel", value)
    if value <= 0xFF:
        return ("zp", value)
    return ("abs", value)


def mode_size(mode: str) -> int:
    if mode in {"impl", "acc"}:
        return 1
    if mode in {"imm", "zp", "zpx", "zpy", "indx", "indy", "rel"}:
        return 2
    return 3


def assemble(text: str) -> Tuple[int, bytearray]:
    lines = parse_source(text)
    labels: Dict[str, int] = {}
    pc = 0
    origin = None

    # Pass 1: label resolution
    for line in lines:
        if line.label:
            labels[line.label] = pc
        if not line.op:
            continue
        if line.op == ".ORG":
            if not line.args:
                raise AssemblerError(f"Line {line.line_no}: .org requires an address")
            pc = parse_number(line.args, labels)
            if origin is None:
                origin = pc
            continue
        if line.op == ".BYTE":
            if not line.args:
                raise AssemblerError(f"Line {line.line_no}: .byte requires at least one value")
            pc += len(split_csv(line.args))
            continue
        if line.op == ".WORD":
            if not line.args:
                raise AssemblerError(f"Line {line.line_no}: .word requires at least one value")
            pc += 2 * len(split_csv(line.args))
            continue

        mode, _ = detect_mode(line.op, line.args, labels)
        if (line.op, mode) not in OPCODES:
            raise AssemblerError(f"Line {line.line_no}: unsupported addressing mode '{mode}' for {line.op}")
        pc += mode_size(mode)

    if origin is None:
        origin = 0
    output = bytearray()
    pc = origin

    # Pass 2: emit bytes
    for line in lines:
        if not line.op:
            continue
        if line.op == ".ORG":
            target = parse_number(line.args or "0", labels)
            if target < origin:
                raise AssemblerError(f"Line {line.line_no}: .org cannot move before initial origin")
            while origin + len(output) < target:
                output.append(0)
            pc = target
            continue
        if line.op == ".BYTE":
            for part in split_csv(line.args or ""):
                output.append(parse_number(part, labels) & 0xFF)
                pc += 1
            continue
        if line.op == ".WORD":
            for part in split_csv(line.args or ""):
                value = parse_number(part, labels) & 0xFFFF
                output.extend((value & 0xFF, (value >> 8) & 0xFF))
                pc += 2
            continue

        mode, value = detect_mode(line.op, line.args, labels)
        opcode = OPCODES.get((line.op, mode))
        if opcode is None:
            raise AssemblerError(f"Line {line.line_no}: unsupported addressing mode '{mode}' for {line.op}")

        output.append(opcode)
        pc += 1

        if mode in {"impl", "acc"}:
            continue
        if value is None:
            raise AssemblerError(f"Line {line.line_no}: missing operand")

        if mode == "rel":
            offset = value - (pc + 1)
            if offset < -128 or offset > 127:
                raise AssemblerError(f"Line {line.line_no}: branch out of range ({offset})")
            output.append(offset & 0xFF)
            pc += 1
        elif mode in {"imm", "zp", "zpx", "zpy", "indx", "indy"}:
            output.append(value & 0xFF)
            pc += 1
        else:
            output.extend((value & 0xFF, (value >> 8) & 0xFF))
            pc += 2

    return origin, output


def main() -> int:
    parser = argparse.ArgumentParser(description="Assemble 6502 source into raw binary")
    parser.add_argument("input", type=Path, help="Input .asm file")
    parser.add_argument("-o", "--output", type=Path, required=True, help="Output binary file")
    args = parser.parse_args()

    try:
        origin, blob = assemble(args.input.read_text())
    except AssemblerError as exc:
        print(f"error: {exc}")
        return 1

    args.output.write_bytes(blob)
    print(f"Assembled {len(blob)} bytes at origin ${origin:04X} -> {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
