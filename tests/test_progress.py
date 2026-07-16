from converter.core.progress import ProgressParser, progress_stats


def test_progress_stats():
    fields = {"out_time_us": "5000000", "speed": "2.0x", "progress": "continue"}
    percent, speed, eta = progress_stats(fields, duration=10.0)
    assert percent == 50.0
    assert speed == 2.0
    assert eta == 2.5


def test_progress_stats_handles_na():
    fields = {"out_time_us": "N/A", "speed": "N/A"}
    assert progress_stats(fields, duration=10.0) == (0.0, 0.0, 0.0)


def test_na_speed_with_valid_time():
    fields = {"out_time_us": "5000000", "speed": "N/A"}
    percent, speed, eta = progress_stats(fields, duration=10.0)
    assert percent == 50.0
    assert speed == 0.0
    assert eta == 0.0


def test_na_time_with_valid_speed():
    fields = {"out_time_us": "N/A", "speed": "2.0x"}
    percent, speed, eta = progress_stats(fields, duration=10.0)
    assert percent == 0.0
    assert speed == 2.0
    assert eta == 5.0


def test_zero_duration_gives_zero_percent():
    fields = {"out_time_us": "5000000", "speed": "1.0x"}
    percent, _, _ = progress_stats(fields, duration=0.0)
    assert percent == 0.0


def test_percent_capped_at_100():
    fields = {"out_time_us": "20000000", "speed": "1.0x"}
    percent, _, eta = progress_stats(fields, duration=10.0)
    assert percent == 100.0
    assert eta == 0.0


def test_parser_handles_split_chunks():
    p = ProgressParser(duration=10.0)
    # first chunk ends mid-line: no complete block yet
    assert p.feed("frame=10\nout_time_us=2500") == []
    results = p.feed("000\nspeed=1.25x\nprogress=continue\n")
    assert len(results) == 1
    percent, speed, eta = results[0]
    assert percent == 25.0
    assert speed == 1.25
    assert eta == 6.0


def test_parser_multiple_blocks_in_one_chunk():
    p = ProgressParser(duration=10.0)
    text = (
        "out_time_us=1000000\nspeed=1x\nprogress=continue\n"
        "out_time_us=10000000\nspeed=1x\nprogress=end\n"
    )
    results = p.feed(text)
    assert len(results) == 2
    assert results[0][0] == 10.0
    assert results[1][0] == 100.0
