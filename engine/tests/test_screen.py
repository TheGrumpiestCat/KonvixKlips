from pathlib import Path

import pytest

from konvix import score, screen

SAMPLES = Path(__file__).resolve().parents[2] / "samples" / "siege"  # the owner's screenshots, not in git


def test_killfeed_signal():
    ev = [{"t": 100, "type": "kill"}, {"t": 105, "type": "kill"}, {"t": 300, "type": "win"}]
    assert score.killfeed_signal(ev, 102) == 1.0
    assert score.killfeed_signal(ev[:1], 102) == 0.5
    assert score.killfeed_signal(ev, 200) == 0
    assert score.killfeed_signal(ev, 295) == 0.6


def test_presets():
    assert screen.preset("Rainbow Six Siege")["regions"]
    assert screen.preset("Other") is None


# expected events per screenshot (file name ends with the time it was taken)
EXPECT = {"230123": set(), "230220": {"kill", "win"}, "230312": {"kill"}, "230333": set(), "230355": {"win"},
          "230427": set(), "230504": {"win"}, "230527": {"win"}, "230653": set()}


@pytest.mark.skipif(not SAMPLES.exists(), reason="needs the owner's Siege screenshots in samples/siege")
def test_siege_screenshots():
    cv2 = pytest.importorskip("cv2")
    pre = screen.preset("Rainbow Six Siege")
    for f in sorted(SAMPLES.glob("*.png")):
        key = f.stem[-6:]
        if key in EXPECT:
            frame = cv2.resize(cv2.imread(str(f)), (screen.W, screen.H))
            assert screen.frame_events(frame, pre) == EXPECT[key], f.name
