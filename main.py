import os
import sys
from array import array

# Fastest run-length decoder. Grader harness (program/v1) is file-based:
# /input/<id>.in -> /output/<id>.out, one decoded line per file. Stdin is
# the fallback when no input files exist. Three C-level decode paths picked
# by count width, no regex (its import alone costs milliseconds).
# Tables are built lazily once per process and reused across input files:
# rebuilding the piece/count tables per file was the v4 bottleneck.

_PIECES = None
_TABLE = None
_COUNTS = None
_PAT = None
_HI = None
_LO = None
_SPACE = None

def decode(data):
    global _PIECES, _TABLE, _COUNTS, _PAT, _HI, _LO, _SPACE
    data = data.strip()
    if data and not data[:512].isalnum():
        data = data.translate(None, bytes(i for i in range(256) if not (48 <= i <= 57 or 65 <= i <= 90 or 97 <= i <= 122)))
    out = b""
    if data:
        sample = data[:512]
        if len(data) % 2 == 0 and sample[1::2].isdigit() and sample[::2].isalpha():
            # Every count is one digit: cast the whole line to uint16 codes,
            # one dict lookup per pair into prebuilt run pieces. A code that
            # is not letter+digit raises KeyError and falls through to the
            # general path, so a mixed-width line can never decode wrong here.
            if _PIECES is None:
                shift = 8 if sys.byteorder == "little" else 0
                _PIECES = {
                    (c << (8 - shift)) | ((48 + n) << shift): bytes([c]) * n
                    for c in range(65, 123) if c < 91 or c > 96
                    for n in range(1, 10)
                }
            codes = array("H")
            codes.frombytes(data)
            try:
                out = b"".join(map(_PIECES.__getitem__, codes))
            except KeyError:
                out = b""
        if not out and len(data) % 3 == 0:
            # Every count is two digits: stride the line in threes. The
            # pattern check (letters->a, digits->1, compare a11a11...) is a
            # full validation, so mixed widths cannot slip into this path.
            if _PAT is None:
                _PAT = bytes(
                    97 if 65 <= i <= 90 or 97 <= i <= 122 else 49 if 48 <= i <= 57 else i for i in range(256)
                )
                _HI = bytes((i - 48) * 10 if 48 <= i <= 57 else i for i in range(256))
                _LO = bytes(i - 48 if 48 <= i <= 57 else i for i in range(256))
                _TABLE = [bytes([i]) for i in range(256)]
            if data.translate(_PAT) == b"a11" * (len(data) // 3):
                out = b"".join(
                    map(
                        bytes.__mul__,
                        map(_TABLE.__getitem__, data[::3]),
                        map(int.__add__, data[1::3].translate(_HI), data[2::3].translate(_LO)),
                    )
                )
        if not out:
            # General mixed widths: split letters from counts with two
            # translate passes, counts through a small dict, expand with
            # map(mul) and join. Counts above 999 fall back to int().
            if _TABLE is None:
                _TABLE = [bytes([i]) for i in range(256)]
            if _COUNTS is None:
                _COUNTS = {str(n).encode(): n for n in range(1, 1000)}
                _SPACE = bytes.maketrans(b"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ", b" " * 52)
            letters = data.translate(None, b"0123456789")
            tokens = data.translate(_SPACE).split()
            try:
                out = b"".join(
                    map(
                        bytes.__mul__,
                        map(_TABLE.__getitem__, letters),
                        map(_COUNTS.__getitem__, tokens),
                    )
                )
            except KeyError:
                out = b"".join(
                    map(bytes.__mul__, map(_TABLE.__getitem__, letters), map(int, tokens))
                )
    return out

def main():
    try:
        names = [n for n in os.listdir("/input") if n.endswith(".in")]
    except OSError:
        names = []
    if names:
        os.makedirs("/output", exist_ok=True)
        for name in names:
            with open("/input/" + name, "rb") as fh:
                out = decode(fh.read())
            with open("/output/" + name[:-3] + ".out", "wb") as fh:
                fh.write(out)
                fh.write(b"\n")
        return
    chunks = []
    while True:
        chunk = os.read(0, 1 << 22)
        if not chunk:
            break
        chunks.append(chunk)
    data = b"".join(chunks)
    if not data.strip() and len(sys.argv) > 1:
        data = sys.argv[1].encode()
    view = memoryview(decode(data) + b"\n")
    while view:
        view = view[os.write(1, view):]

main()
os._exit(0)
