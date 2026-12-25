import os
import sys
from array import array

# Fastest run-length decoder, v6 candidate (not submitted).
# Grader harness (program/v1) is file-based: /input/<id>.in ->
# /output/<id>.out, one decoded line per file. Stdin is the fallback
# when no input files exist.
#
# v6 changes vs v5: dispatch on a 512-byte sample BEFORE decoding, so
# no path is tried and abandoned after a full-data validation pass.
# Mixed-width (large) and separator inputs take a token-dict path
# (one dict lookup per pair into prebuilt run pieces, the champion's
# method class); uniform one-digit keeps the uint16 array-cast dict;
# uniform two/three-digit take validated stride paths. `re` is imported lazily,
# only when a regex path is actually chosen (its import costs ~6 ms).
# Every fast path either validates fully or falls back to the general
# path on KeyError / failed coverage, so a format change after the
# sample can never decode wrong. Tables are built once per process
# and reused across input files.

_PIECES = None   # uint16 code -> run piece (one-digit counts)
_TOK = None      # b"a12" -> run piece (counts 1..99)
_TABLE = None    # byte value -> one-byte bytes
_COUNTS = None   # b"123" -> int (1..999)
_PAT = None      # translate table: letter->a, digit->1
_HI = None       # digit byte -> tens value
_LO = None       # digit byte -> units value
_SPACE = None    # translate table: letter -> space
_RE_TOK = None
_SEP = None      # translate table: non-alnum -> space


def _build_tok():
    global _TOK
    ns = [str(n).encode() for n in range(100)]
    _TOK = {
        lb + ns[n]: lb * n
        for lb in [bytes([c]) for c in range(65, 123) if c < 91 or c > 96]
        for n in range(1, 100)
    }


def _general(data):
    # Mixed widths incl. counts > 99: split letters from counts with
    # two translate passes, counts through a small dict, expand with
    # map(mul) and join. Counts above 999 fall back to int().
    global _TABLE, _COUNTS, _SPACE
    if _TABLE is None:
        _TABLE = [bytes([i]) for i in range(256)]
    if _COUNTS is None:
        _COUNTS = {str(n).encode(): n for n in range(1, 1000)}
        _SPACE = bytes.maketrans(
            b"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ", b" " * 52
        )
    letters = data.translate(None, b"0123456789")
    tokens = data.translate(_SPACE).split()
    try:
        return b"".join(
            map(bytes.__mul__, map(_TABLE.__getitem__, letters),
                map(_COUNTS.__getitem__, tokens))
        )
    except KeyError:
        return b"".join(
            map(bytes.__mul__, map(_TABLE.__getitem__, letters), map(int, tokens))
        )


def _sample_widths(sample):
    # Widths of complete letter+count tokens in the sample, plus
    # whether any separator byte appears. Manual scan of <=512 bytes.
    widths = set()
    width = 0
    sep = False
    for b in sample:
        if 48 <= b <= 57:
            width += 1
        elif 65 <= b <= 90 or 97 <= b <= 122:
            if width:
                widths.add(width)
                width = 0
        else:
            sep = True
            if width:
                widths.add(width)
                width = 0
    return widths, sep


def decode(data):
    global _PIECES, _PAT, _HI, _LO, _TABLE, _RE_TOK, _SEP
    data = data.strip()
    if not data:
        return b""
    widths, sep = _sample_widths(data[:512])
    if sep:
        # Separator-joined tokens: split + one dict lookup per pair.
        # KeyError (count > 99, count 0, stray bytes) falls back to
        # stripping separators and decoding generally.
        if _TOK is None:
            _build_tok()
        try:
            return b"".join(map(_TOK.__getitem__, data.split()))
        except KeyError:
            pass
        if _SEP is None:
            _SEP = bytes(
                32 if not (48 <= i <= 57 or 65 <= i <= 90 or 97 <= i <= 122) else i
                for i in range(256)
            )
        try:
            return b"".join(map(_TOK.__getitem__, data.translate(_SEP).split()))
        except KeyError:
            return _general(data.translate(None, bytes(
                i for i in range(256)
                if not (48 <= i <= 57 or 65 <= i <= 90 or 97 <= i <= 122))))
    if widths == {1} and len(data) % 2 == 0:
        # Every count one digit: cast to uint16 codes, one dict lookup
        # per pair. A non letter+digit code raises KeyError and falls
        # through to the general path.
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
            return b"".join(map(_PIECES.__getitem__, codes))
        except KeyError:
            return _general(data)
    if widths == {2} and len(data) % 3 == 0:
        # Every count two digits: stride in threes with full pattern
        # validation. (Fixed-chunk regex + token dict measured only
        # ~0.8 ms/100k pairs faster warm, which does not repay the
        # ~6 ms `re` import cold, so stride stays.)
        if _PAT is None:
            _PAT = bytes(
                97 if 65 <= i <= 90 or 97 <= i <= 122
                else 49 if 48 <= i <= 57 else i
                for i in range(256)
            )
            _HI = bytes((i - 48) * 10 if 48 <= i <= 57 else i for i in range(256))
            _LO = bytes(i - 48 if 48 <= i <= 57 else i for i in range(256))
            _TABLE = [bytes([i]) for i in range(256)]
        if data.translate(_PAT) == b"a11" * (len(data) // 3):
            return b"".join(
                map(bytes.__mul__, map(_TABLE.__getitem__, data[::3]),
                    map(int.__add__, data[1::3].translate(_HI),
                        data[2::3].translate(_LO)))
            )
        return _general(data)
    if widths == {3} and len(data) % 4 == 0:
        # Every count three digits: stride in fours, full pattern
        # validation, counts from digit-value translate tables.
        if _PAT is None:
            _PAT = bytes(
                97 if 65 <= i <= 90 or 97 <= i <= 122
                else 49 if 48 <= i <= 57 else i
                for i in range(256)
            )
            _LO = bytes(i - 48 if 48 <= i <= 57 else i for i in range(256))
            _TABLE = [bytes([i]) for i in range(256)]
        if data.translate(_PAT) == b"a111" * (len(data) // 4):
            from itertools import repeat
            from operator import add, mul
            counts = map(
                add,
                map(mul, data[1::4].translate(_LO), repeat(100)),
                map(add, map(mul, data[2::4].translate(_LO), repeat(10)),
                    data[3::4].translate(_LO)),
            )
            return b"".join(
                map(bytes.__mul__, map(_TABLE.__getitem__, data[::4]), counts)
            )
        return _general(data)
    if widths and max(widths) <= 2 and len(data) >= 200000:
        # Mixed one/two-digit counts, large input: regex tokens, one
        # dict lookup per pair (~5 ms/100k pairs faster warm than the
        # general path; below ~200 KB that does not repay the `re`
        # import cold, so small inputs stay general). A count > 99
        # later in the data (or count 0) raises KeyError and falls
        # back to the general path.
        if _TOK is None:
            _build_tok()
        if _RE_TOK is None:
            import re
            _RE_TOK = re.compile(rb"[A-Za-z][0-9]+")
        try:
            return b"".join(map(_TOK.__getitem__, _RE_TOK.findall(data)))
        except KeyError:
            return _general(data)
    return _general(data)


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
