from PySide6.QtCore import QSettings

from converter.core.presets import (
    AudioMode,
    Codec,
    DEFAULT_CRF,
    DEFAULT_VARIANT,
)
from converter.ui.settings_strip import SettingsStrip


def test_defaults(qapp):
    s = SettingsStrip()
    st = s.settings()
    assert st.codec is Codec.PRORES
    assert st.variant == DEFAULT_VARIANT[Codec.PRORES]
    assert st.audio == AudioMode.ENCODE


def test_switch_to_h264_uses_crf(qapp):
    s = SettingsStrip()
    s.codec_list.itemClicked.emit(s.codec_list.item(2))  # H.264
    st = s.settings()
    assert st.codec is Codec.H264
    assert st.crf == DEFAULT_CRF[Codec.H264]
    assert hasattr(s, "quality_slider")


def test_choose_variant(qapp):
    s = SettingsStrip()
    hq = next(
        i for i in (s.quality_list.item(r) for r in range(s.quality_list.count()))
        if i.text() == "HQ"
    )
    s.quality_list.itemClicked.emit(hq)
    assert s.settings().variant == "HQ"


def test_choose_custom_resolution(qapp):
    s = SettingsStrip()
    s.res_w.setValue(1280)
    s.res_h.setValue(720)
    custom = s.res_list.item(s.res_list.count() - 1)
    s.res_list.itemClicked.emit(custom)
    assert s.settings().resolution == (1280, 720)


def test_choose_fps_and_audio(qapp):
    s = SettingsStrip()
    s.fps_list.itemClicked.emit(s.fps_list.item(4))  # 29.97
    assert s.settings().fps == "30000/1001"
    s.audio_list.itemClicked.emit(s.audio_list.item(0))  # Copy
    assert s.settings().audio is AudioMode.COPY


def test_settings_signal_emitted(qapp):
    s = SettingsStrip()
    got = []
    s.settings_changed.connect(lambda: got.append(1))
    s.codec_list.itemClicked.emit(s.codec_list.item(1))  # DNxHR
    assert got


def test_load_save_roundtrip(qapp, tmp_path):
    ini = str(tmp_path / "s.ini")
    s = SettingsStrip()
    s.codec_list.itemClicked.emit(s.codec_list.item(3))  # H.265
    s.res_w.setValue(1280)
    s.res_h.setValue(720)
    s.quality_slider.setValue(30)
    s.quality_slider.sliderReleased.emit()  # CRF commits on slider release
    s.destination = "/tmp/out"
    s.res_list.itemClicked.emit(s.res_list.item(s.res_list.count() - 1))  # Custom
    s.save_settings(QSettings(ini, QSettings.Format.IniFormat))

    s2 = SettingsStrip()
    s2.load_settings(QSettings(ini, QSettings.Format.IniFormat))
    st = s2.settings()
    assert st.codec is Codec.H265
    assert st.crf == 30
    assert s2.destination == "/tmp/out"
    assert st.resolution == (1280, 720)
