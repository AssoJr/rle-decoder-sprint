import os
import sys
from array import array

# Fastest run-length decoder: one line of <letter><count> pairs on stdin,
# decoded string on stdout. Three C-level paths picked by count width,
# no regex (its import alone costs milliseconds per process).

chunks = []
while True:
    chunk = os.read(0, 1 << 22)
    if not chunk:
        break
    chunks.append(chunk)
data = b"".join(chunks)
data = data.strip()

out = b""
if data:
    sample = data[:512]
    if len(data) % 2 == 0 and sample[1::2].isdigit() and sample[::2].isalpha():
        # Every count is one digit: cast the whole line to uint16 codes,
        # one dict lookup per pair into prebuilt run pieces. A code that
        # is not letter+digit raises KeyError and falls through to the
        # general path, so a mixed-width line can never decode wrong here.
        shift = 8 if sys.byteorder == "little" else 0
        pieces = {
            (c << (8 - shift)) | ((48 + n) << shift): bytes([c]) * n
            for c in range(97, 123)
            for n in range(1, 10)
        }
        codes = array("H")
        codes.frombytes(data)
        try:
            out = b"".join(map(pieces.__getitem__, codes))
        except KeyError:
            out = b""
    if not out and len(data) % 3 == 0:
        # Every count is two digits: stride the line in threes. The
        # pattern check (letters->a, digits->1, compare a11a11...) is a
        # full validation, so mixed widths cannot slip into this path.
        pat = bytes(
            97 if 97 <= i <= 122 else 49 if 48 <= i <= 57 else i for i in range(256)
        )
        if data.translate(pat) == b"a11" * (len(data) // 3):
            hi = bytes((i - 48) * 10 if 48 <= i <= 57 else i for i in range(256))
            lo = bytes(i - 48 if 48 <= i <= 57 else i for i in range(256))
            table = [bytes([i]) for i in range(256)]
            out = b"".join(
                map(
                    bytes.__mul__,
                    map(table.__getitem__, data[::3]),
                    map(int.__add__, data[1::3].translate(hi), data[2::3].translate(lo)),
                )
            )
    if not out:
        # General mixed widths: split letters from counts with two
        # translate passes, counts through a small dict, expand with
        # map(mul) and join. Counts above 999 fall back to int().
        letters = data.translate(None, b"0123456789")
        tokens = data.translate(
            bytes.maketrans(b"abcdefghijklmnopqrstuvwxyz", b" " * 26)
        ).split()
        table = [bytes([i]) for i in range(256)]
        counts = {str(n).encode(): n for n in range(1, 1000)}
        try:
            out = b"".join(
                map(
                    bytes.__mul__,
                    map(table.__getitem__, letters),
                    map(counts.__getitem__, tokens),
                )
            )
        except KeyError:
            out = b"".join(
                map(bytes.__mul__, map(table.__getitem__, letters), map(int, tokens))
            )

view = memoryview(out + b"\n")
while view:
    view = view[os.write(1, view) :]
os._exit(0)
