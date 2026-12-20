"""Preprocessing: rotated, blurred, skewed, EXIF-rotated and tiny images all work."""
import cv2
import numpy as np
import pytest
from PIL import Image, ImageFilter

from app.preprocessing import ImageDecodeError, estimate_skew, load_image, orient, orientation_candidates, prepare, preprocess
from tests.conftest import image_bytes


def bgr(img: Image.Image) -> np.ndarray:
    return cv2.cvtColor(np.asarray(img.convert("RGB")), cv2.COLOR_RGB2BGR)


def test_resize_to_target_long_side(doc_image):
    pre = preprocess(bgr(doc_image))
    assert 1600 <= max(pre.image.shape[:2]) <= 2000 + 60  # deskew canvas may add a little
    assert pre.image.ndim == 3 and pre.image.dtype == np.uint8
    assert "clahe" in pre.steps and "denoise" in pre.steps


def test_small_image_is_upscaled(doc_image):
    small = doc_image.resize((400, 533))
    pre = preprocess(bgr(small))
    assert max(pre.image.shape[:2]) >= 1600


@pytest.mark.parametrize("angle", [90, 270])
def test_sideways_page_is_detected(doc_image, angle):
    rotated = doc_image.rotate(angle, expand=True, fillcolor="white")
    prepared = prepare(bgr(rotated))
    candidates = orientation_candidates(prepared.gray)
    assert set(candidates[:2]) == {90, 270}
    pre = orient(prepared, candidates[0])
    h, w = pre.image.shape[:2]
    assert h > w  # portrait again after rotating


def test_upright_page_is_not_rotated(doc_image):
    prepared = prepare(bgr(doc_image))
    assert orientation_candidates(prepared.gray)[0] == 0


def test_upside_down_page_is_a_candidate(doc_image):
    prepared = prepare(bgr(doc_image.rotate(180)))
    assert 180 in orientation_candidates(prepared.gray)[:2]


def test_blurred_image_preprocesses(doc_image):
    blurred = doc_image.filter(ImageFilter.GaussianBlur(3))
    pre = preprocess(bgr(blurred))
    assert pre.blurred is True
    assert any(step.startswith("sharpen") for step in pre.steps)


@pytest.mark.parametrize("skew", [3.0, -4.0])
def test_skew_is_estimated_and_removed(doc_image, skew):
    skewed = doc_image.rotate(skew, expand=True, fillcolor="white", resample=Image.BICUBIC)
    prepared = prepare(bgr(skewed))
    assert estimate_skew(prepared.gray) == pytest.approx(-skew, abs=0.6)
    pre = orient(prepared, 0)
    assert estimate_skew(cv2.cvtColor(pre.image, cv2.COLOR_BGR2GRAY)) == pytest.approx(0, abs=0.6)


def test_boxes_map_back_to_original_coordinates(doc_image):
    rotated = doc_image.rotate(90, expand=True, fillcolor="white")  # 1600 x 1200 landscape
    prepared = prepare(bgr(rotated))
    pre = orient(prepared, 90)
    # The top-left corner of the upright page is the bottom-left corner of the rotated input.
    h, w = pre.image.shape[:2]
    corner = pre.to_original([[0, 0], [w, 0], [w, h], [0, h]])
    xs, ys = [p[0] for p in corner], [p[1] for p in corner]
    assert min(xs) == pytest.approx(0, abs=40) and max(xs) == pytest.approx(rotated.width, abs=40)
    assert min(ys) == pytest.approx(0, abs=40) and max(ys) == pytest.approx(rotated.height, abs=40)
    mapped = np.array(pre.to_original([[0, 0]])[0])
    assert mapped[0] < rotated.width * 0.1 and mapped[1] > rotated.height * 0.9


def test_exif_orientation_is_applied(doc_image):
    exif = Image.Exif()
    exif[0x0112] = 6  # "rotate 90 CW to display"
    sideways = doc_image.rotate(90, expand=True, fillcolor="white")
    data = image_bytes(sideways, "JPEG", exif=exif.tobytes())
    arr = load_image(data)
    assert arr.shape[0] > arr.shape[1]  # displayed upright (portrait)


def test_rgba_and_grayscale_inputs(doc_image):
    assert load_image(image_bytes(doc_image.convert("RGBA"))).shape[2] == 3
    assert load_image(image_bytes(doc_image.convert("L"))).shape[2] == 3


def test_webp_input(doc_image):
    assert load_image(image_bytes(doc_image, "WEBP")).shape[2] == 3


def test_corrupt_image_raises_decode_error():
    with pytest.raises(ImageDecodeError):
        load_image(b"\x89PNG\r\n\x1a\n" + b"garbage" * 50)


def test_blank_page_does_not_crash():
    blank = np.full((1000, 800, 3), 255, np.uint8)
    pre = preprocess(blank)
    assert pre.skew_angle == 0.0
    assert pre.blurred is False  # an empty page is not "blurred"


def test_sharp_page_is_not_flagged_blurred(doc_image):
    assert preprocess(bgr(doc_image)).blurred is False
