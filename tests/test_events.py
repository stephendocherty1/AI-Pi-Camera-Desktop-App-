from pi_vision.events import Detection, EventFilter


def det(label, conf=0.9):
    return Detection(label, conf, (0, 0, 10, 10))


def test_only_targets_are_kept():
    f = EventFilter({"cat"}, cooldown_seconds=30)
    assert [d.label for d in f.select([det("cat"), det("chair")], now=0)] == ["cat"]


def test_empty_targets_means_everything():
    f = EventFilter(set(), cooldown_seconds=30)
    assert {d.label for d in f.select([det("cat"), det("chair")], now=0)} == {"cat", "chair"}


def test_cooldown_suppresses_repeats():
    f = EventFilter({"cat"}, cooldown_seconds=30)
    assert f.select([det("cat")], now=0)
    assert f.select([det("cat")], now=10) == []
    assert f.select([det("cat")], now=31)


def test_keeps_most_confident_per_label():
    f = EventFilter({"person"}, cooldown_seconds=30)
    out = f.select([det("person", 0.6), det("person", 0.95)], now=0)
    assert len(out) == 1 and out[0].confidence == 0.95
