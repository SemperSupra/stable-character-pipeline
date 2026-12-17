"""Synthetic interchange oracles. No donor binaries required."""
import io
import sys
import wave
from fractions import Fraction


def require(result):
    if not result:
        raise AssertionError("fixture mismatch")


def maps():
    from PIL import Image
    for side in (8, 32):
        for bits in (8, 16):
            scale = (2**bits - 1) // (side - 1)
            expected = [[scale * c for y in range(side) for x in range(side)
                         for c in [x if channel == 0 else y]]
                        for channel in range(2)]
            actual = []
            for values in expected:
                image = Image.new("L" if bits == 8 else "I;16", (side, side))
                image.putdata(values)
                buf = io.BytesIO()
                image.save(buf, format="PNG")
                buf.seek(0)
                with Image.open(buf) as decoded:
                    require(decoded.size == (side, side))
                    actual.append(list(decoded.get_flattened_data()))
            require(actual == expected)
            require(actual[::-1] != expected)
            require([actual[0], actual[0]] != expected)
    print("PNG 4 round trips, 8 detected channel faults")


def audio():
    for hz in (44100, 48000):
        for fps in (Fraction(24), Fraction(30000, 1001)):
            cut = round(17 * hz / fps)
            buf = io.BytesIO()
            with wave.open(buf, "wb") as w:
                w.setparams((1, 2, hz, 0, "NONE", ""))
                w.writeframes(bytes(2 * cut) + b"\xff\x7f" + bytes(32))
            buf.seek(0)
            with wave.open(buf, "rb") as w:
                require(w.getframerate() == hz)
                data = w.readframes(w.getnframes())
            require(data.index(b"\xff\x7f") == 2 * cut)
            require(abs(Fraction(cut, hz) * fps - 17) < Fraction(1, 1000))
            require(abs(Fraction(cut, hz) * fps - 18) > Fraction(1, 2))
    print("WAV 4 impulse round trips, 4 detected frame offsets")


def timeline():
    import opentimelineio as otio
    for rate in (24, 25, 30000/1001, 60000/1001):
        t = otio.schema.Timeline(name="synthetic")
        track = otio.schema.Track()
        t.tracks.append(track)
        rt = otio.opentime.RationalTime
        for name, start, duration in [("A", 3, 17), ("B", 9, 23)]:
            track.append(otio.schema.Clip(name=name, source_range=otio.opentime.TimeRange(
                rt(start, rate), rt(duration, rate))))
        raw = otio.adapters.write_to_string(t, adapter_name="otio_json")
        out = otio.adapters.read_from_string(raw, adapter_name="otio_json").tracks[0]
        def observe():
            return [(c.name, c.source_range.start_time.value, c.duration().value,
                     c.duration().rate, c.range_in_parent().start_time.value) for c in out]
        expected = [("A", 3, 17, rate, 0), ("B", 9, 23, rate, 17)]
        require(observe() == expected)
        out[0].source_range = otio.opentime.TimeRange(rt(3, rate), rt(18, rate))
        require(observe() != expected and observe()[1][-1] == 18)
    print("OTIO 4 round trips, 4 detected shifted cuts")


if __name__ == "__main__":
    {"maps": maps, "audio": audio, "timeline": timeline}[sys.argv[1]]()
