# 6502 Assembler

A small two-pass assembler for MOS 6502 assembly.

## Features

- Labels (`loop:`)
- Directives: `.org`, `.byte`, `.word`
- Number formats:
  - Decimal (`42`)
  - Hex (`$2A` or `0x2A`)
  - Binary (`%101010`)
  - Char literals (`'A'`)
- Comments with `;`
- Most official 6502 instruction/addressing-mode combinations

## Usage

```bash
python3 assembler6502.py input.asm -o output.bin
```

## Example

```asm
.org $8000
start:
    LDX #$03
loop:
    DEX
    BNE loop
    BRK
```
