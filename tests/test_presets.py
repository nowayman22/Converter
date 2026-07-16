import pytest

from converter.core.presets import CONTAINER, Codec, variant_by_label


def test_prores_422_variant():
    v = variant_by_label(Codec.PRORES, "422")
    assert v.value == "2"
    assert v.pix_fmt == "yuv422p10le"


def test_prores_4444_pix_fmt():
    assert variant_by_label(Codec.PRORES, "4444").pix_fmt == "yuv444p10le"


def test_dnxhr_hqx():
    v = variant_by_label(Codec.DNXHR, "HQX")
    assert v.value == "dnxhr_hqx"
    assert v.pix_fmt == "yuv422p10le"


def test_unknown_variant_raises():
    with pytest.raises(KeyError):
        variant_by_label(Codec.DNXHR, "nope")


def test_containers():
    assert CONTAINER[Codec.PRORES] == ".mov"
    assert CONTAINER[Codec.DNXHR] == ".mov"
    assert CONTAINER[Codec.H264] == ".mp4"
    assert CONTAINER[Codec.H265] == ".mp4"
