"""The golden model of audio_core/vad.c: the same speech detector in plain Python.

Chip and firmware teams first write an algorithm in Python or MATLAB, where it is easy to
read and change, then write the fast version (C or hardware) and check that both give the
same output for the same input. This file is that reference. tests/test_audio_core.py runs
it next to the compiled C and compares every value of every frame, bit by bit.

Only whole numbers are used, exactly like the C code. Python's >> rounds down for negative
numbers, the same as the arithmetic shift that C compilers use.

    arecord -f S16_LE -r 16000 -c 1 -d 10 me.wav      record ten seconds (on Linux)
    python audio_core/golden.py me.wav                see what the detector hears
"""
import array
import sys
import wave

FRAME = 320  # samples in 20 ms at 16 kHz
DB = 256  # 1 dB in Q8 fixed point
SILENCE = -100 * DB
START_ABOVE, STAY_ABOVE = 8 * DB, 4 * DB
MIN_SPEECH = -55 * DB
FLOOR_BIAS = 2 * DB
NEAR = 17 * DB
UP, DOWN, FORGET = 230, 26, 3
START_FRAMES, HANGOVER = 3, 15
BUCKETS, BUCKET_FRAMES = 4, 50


def log2_q8(v):
    """256 * log2(v), with integers only."""
    shifts = 0
    while v >= 512:
        v >>= 1
        shifts += 1
    while v < 256:
        v <<= 1
        shifts -= 1
    f = v - 256
    return ((shifts + 8) << 8) + f + ((f * (256 - f) * 88) >> 16)


class Vad:
    """Feed 320 samples at a time to step(); read level, floor and speaking after it."""

    def __init__(self):
        self.last_x = self.last_y = 0
        self.minimum = [0] * BUCKETS
        self.bucket = self.in_bucket = 0
        self.level = self.floor = self.own = SILENCE
        self.run = self.hang = self.speaking = self.clipped = 0

    def step(self, pcm):
        # 1. DC blocker (high-pass at about 80 Hz) and energy
        energy, self.clipped = 0, 0
        last_x, last_y = self.last_x, self.last_y
        for x in pcm:
            if x >= 32700 or x <= -32700:
                self.clipped += 1
            y = x - last_x + last_y - (last_y >> 5)
            last_x, last_y = x, y
            energy += y * y
        self.last_x, self.last_y = last_x, last_y

        # 2. Level in dB below full scale
        self.level = ((log2_q8(energy) - 2130 - 30 * 256) * 771) >> 8 if energy else SILENCE
        self.level = max(self.level, SILENCE)

        # 3. Noise floor: the quietest frame of the last few seconds (pure zeros are skipped)
        if energy:
            if self.in_bucket == 0 or self.level < self.minimum[self.bucket]:
                self.minimum[self.bucket] = self.level
            self.in_bucket += 1
            if self.in_bucket == BUCKET_FRAMES:
                self.in_bucket = 0
                self.bucket = (self.bucket + 1) % BUCKETS
        self.floor = min(self.minimum) + FLOOR_BIAS

        # 4. Is this the student, or someone else in the room?
        if not self.speaking:
            self.own -= FORGET
        else:
            self.own += UP if self.level > self.own else -DOWN
        near = self.level > MIN_SPEECH and self.level > self.own - NEAR

        # 5. Decision with two thresholds, a start check and a hangover
        above = self.level - self.floor
        if self.speaking:
            if above > STAY_ABOVE and near:
                self.hang = HANGOVER
            else:
                self.hang -= 1
                if self.hang <= 0:
                    self.speaking = self.run = 0
        else:
            self.run = self.run + 1 if above > START_ABOVE and near else 0
            if self.run >= START_FRAMES:
                self.speaking, self.hang = 1, HANGOVER
                self.own = max(self.own, self.floor)
        return self.speaking


def run(samples):
    """Run over a whole recording. Returns one (speaking, level_q8, floor_q8, clipped) per frame."""
    vad, rows = Vad(), []
    for start in range(0, len(samples) - FRAME + 1, FRAME):
        speaking = vad.step(samples[start:start + FRAME])
        rows.append((speaking, vad.level, vad.floor, vad.clipped))
    return rows


def main():
    with wave.open(sys.argv[1]) as file:
        if (file.getframerate(), file.getnchannels(), file.getsampwidth()) != (16000, 1, 2):
            sys.exit("Please record 16 kHz, mono, 16 bit.")
        samples = array.array("h", file.readframes(file.getnframes()))
    for number, (speaking, level, floor, _) in enumerate(run(samples)):
        if number % 5 == 0:  # ten lines a second
            bar = "#" * max(0, (level // DB + 70) // 2)
            print(f"{number * 0.02:5.1f} s {level / DB:6.1f} dB, room {floor / DB:6.1f} dB  {'SPEECH' if speaking else '      '} {bar}")


if __name__ == "__main__":
    main()
