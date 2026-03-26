class A51():
    r1_tap = (1 << 13) | (1 << 16) | (1 << 17) | (1 << 18)
    r2_tap = (1 << 20) | (1 << 21)
    r3_tap = (1 << 7) | (1 << 20) | (1 << 21) | (1 << 22)

    r1_clock = 8
    r2_clock = 10
    r3_clock = 10

    r1_length = 19
    r2_length = 22
    r3_length = 23

    def __init__(self):
        self.r1 = 0
        self.r2 = 0
        self.r3 = 0

    @staticmethod
    def parity(x):
        x ^= x >> 32
        x ^= x >> 16
        x ^= x >> 8
        x ^= x >> 4
        x ^= x >> 2
        x ^= x >> 1
        return x & 1

    def clock_r1(self):
        feedback = self.parity(self.r1 & self.r1_tap)
        self.r1 = (self.r1 >> 1) | (feedback << (self.r1_length - 1))

    def clock_r2(self):
        feedback = self.parity(self.r2 & self.r2_tap)
        self.r2 = (self.r2 >> 1) | (feedback << (self.r2_length - 1))

    def clock_r3(self):
        feedback = self.parity(self.r3 & self.r3_tap)
        self.r3 = (self.r3 >> 1) | (feedback << (self.r3_length - 1))

    def majority(self):
        b1 = (self.r1 >> self.r1_clock) & 1
        b2 = (self.r2 >> self.r2_clock) & 1
        b3 = (self.r3 >> self.r3_clock) & 1
        return (b1 & b2) | (b2 & b3) | (b1 & b3)

    def clock(self):
        maj = self.majority()
        if ((self.r1 >> self.r1_clock) & 1) == maj:
            self.clock_r1()
        if ((self.r2 >> self.r2_clock) & 1) == maj:
            self.clock_r2()
        if ((self.r3 >> self.r3_clock) & 1) == maj:
            self.clock_r3()

    def output_bit(self):
        return ((self.r1 >> (self.r1_length - 1)) ^
                (self.r2 >> (self.r2_length - 1)) ^
                (self.r3 >> (self.r3_length - 1))) & 1

    def load_register(self, key:int, frame:int):
        self.r1 = self.r2 = self.r3 = 0

        for i in range(64):
                bit = (key >> i) & 1
                self.r1 = (self.r1 >> 1) | ((self.output_bit() ^ bit) << (self.r1_length - 1))
                self.r2 = (self.r2 >> 1) | ((self.output_bit() ^ bit) << (self.r2_length - 1))
                self.r3 = (self.r3 >> 1) | ((self.output_bit() ^ bit) << (self.r3_length - 1))
                self.clock_r1(); self.clock_r2(); self.clock_r3()

        for i in range(22):
                bit = (frame >> i) & 1
                self.r1 = (self.r1 >> 1) | ((self.output_bit() ^ bit) << (self.r1_length - 1))
                self.r2 = (self.r2 >> 1) | ((self.output_bit() ^ bit) << (self.r2_length - 1))
                self.r3 = (self.r3 >> 1) | ((self.output_bit() ^ bit) << (self.r3_length - 1))
                self.clock_r1(); self.clock_r2(); self.clock_r3()

        for _ in range(100):
            self.clock()

    def keystream(self, bits_len: int) -> list[int]:
        bits = []
        for _ in range(bits_len):
            self.clock()
            bits.append(self.output_bit())
        return bits


    def to_binary(self, text:str) -> list[int]:
        bits = []
        for char in text:
            for i in range(7, -1, -1):
                bits.append((ord(char) >> i) & 1)
        return bits

    def to_text (self, bits:list[int]) -> str:
        char = []
        for i in range(0, len(bits), 8):
            byte = bits[i:i+8]
            char.append(chr(int(''.join(map(str,byte)), 2)))
        return ''.join(char)

    def encrypt(self, plaintext: str, key: int, base_frame: int) -> list[int]:
        plain_bits = self.to_binary(plaintext)
        blocks     = [plain_bits[i:i+228]
                    for i in range(0, len(plain_bits), 228)]
        encrypted  = []
        for i, block in enumerate(blocks):
            frame = (base_frame + i) & ((1 << 22) - 1)
            self.load_register(key, frame)
            ks = self.keystream(len(block))
            encrypted.extend([b ^ k for b, k in zip(block, ks)])
        return encrypted

    def decrypt(self, cipher_bits: list[int], key: int, base_frame: int) -> str:
        blocks    = [cipher_bits[i:i+228]
                    for i in range(0, len(cipher_bits), 228)]
        decrypted = []
        for i, block in enumerate(blocks):
            frame = (base_frame + i) & ((1 << 22) - 1)
            self.load_register(key, frame)
            ks = self.keystream(len(block))
            decrypted.extend([c ^ k for c, k in zip(block, ks)])
        return self.to_text(decrypted)
