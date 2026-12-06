"""Regresiones de legibilidad, ambigüedad y evidencia de clips."""
from io import BytesIO

from PIL import Image

from factory_guardian.agent import HybridAgent
from factory_guardian.video import Detection, FrameReview, review_intervals
from web.api import create_app


def test_agent_explains_ambiguous_zone_without_selecting_one(tmp_path):
    agent = HybridAgent(tmp_path / "no_text_model", tmp_path / "no_vision_model")
    result = agent.analyze("Eventos en Cruce C y Pasillo B")
    assert result["text"]["intent"] == "zona_ambigua"
    assert "Cruce C" in result["text"]["reply"]
    assert "Pasillo B" in result["text"]["reply"]
    assert "4 registros" not in result["text"]["reply"]


def test_uniform_image_is_marked_unevaluable_before_classification(tmp_path):
    agent = HybridAgent(tmp_path / "no_text_model", tmp_path / "no_vision_model")
    photograph = BytesIO()
    Image.new("RGB", (224, 224), "gray").save(photograph, format="PNG")
    result = agent.analyze(image_bytes=photograph.getvalue())
    assert result["image"]["status"] == "error"
    assert "no evaluable" in result["image"]["message"]
    assert "probability_uncalibrated" not in result["image"]


def test_intervals_require_repeated_evidence_and_distinguish_approach():
    forklift = Detection("forklift", (100, 100, 200, 200), .92)
    person_left = Detection("person", (218, 147, 246, 206), .88)
    person_closer = Detection("person", (200, 147, 228, 206), .87)
    person_inside = Detection("person", (144, 125, 166, 174), .90)
    reviews = [
        FrameReview(0, .0, (forklift, person_left)),
        FrameReview(1, .5, (forklift, person_closer)),
        FrameReview(2, 1., (forklift, person_inside)),
        FrameReview(3, 1.5, (forklift, person_left)),
    ]
    intervals = review_intervals(reviews)
    assert len(intervals) == 1
    assert intervals[0]["start_s"] == 0.0
    assert intervals[0]["last_seen_s"] == .5
    assert intervals[0]["kind"] == "approach_in_image"


def test_video_endpoint_checks_form_and_reports_missing_detector(tmp_path):
    client = create_app(
        HybridAgent(tmp_path / "no_text_model", tmp_path / "no_vision_model"),
        video_analyzer=None,
    ).test_client()
    assert client.post("/api/v1/analyze-video", data={}).status_code == 400
    assert client.post("/api/v1/analyze-video", data={"video": (BytesIO(b"x"), "x.txt")}).status_code == 415
    assert client.post("/api/v1/analyze-video", data={"video": (BytesIO(b"x"), "x.mp4")}).status_code == 503



def test_overlapping_pairs_become_one_review_interval():
    forklift = Detection("forklift", (100, 100, 200, 200), .92)
    left = Detection("person", (68, 145, 88, 199), .88)
    right = Detection("person", (216, 145, 236, 199), .87)
    reviews = [FrameReview(i, i * .5, (forklift, left, right)) for i in range(3)]
    intervals = review_intervals(reviews)
    assert len(intervals) == 1
    assert intervals[0]["pair_runs"] == 2
    assert intervals[0]["last_seen_s"] == 1.


def test_public_base_does_not_offer_unconfigured_video(tmp_path, monkeypatch):
    from pathlib import Path
    from streamlit.testing.v1 import AppTest

    monkeypatch.delenv("FACTORY_GUARDIAN_API_URL", raising=False)
    monkeypatch.setenv("FACTORY_GUARDIAN_VIDEO_MODEL", str(tmp_path / "missing"))
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "streamlit_app.py")).run()
    assert not app.exception
    assert "Referencia de YouTube" in [button.label for button in app.sidebar.button]
    assert "Revisión de video" not in [button.label for button in app.sidebar.button]
