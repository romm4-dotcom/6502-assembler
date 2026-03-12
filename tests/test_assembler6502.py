import unittest

from assembler6502 import assemble


class AssemblerTests(unittest.TestCase):
    def test_basic_program_and_branch(self):
        src = """
        .org $8000
start:
        LDX #$03
loop:
        DEX
        BNE loop
        BRK
        """
        origin, blob = assemble(src)
        self.assertEqual(origin, 0x8000)
        self.assertEqual(blob, bytes([0xA2, 0x03, 0xCA, 0xD0, 0xFD, 0x00]))

    def test_directives_and_endianness(self):
        src = """
        .org $1000
        .byte 1, $02, %00000011
        .word $1234, 4660
        """
        origin, blob = assemble(src)
        self.assertEqual(origin, 0x1000)
        self.assertEqual(blob, bytes([1, 2, 3, 0x34, 0x12, 0x34, 0x12]))


if __name__ == "__main__":
    unittest.main()
