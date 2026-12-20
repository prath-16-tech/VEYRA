"""Image preprocessing with OpenCV.

Steps: EXIF orientation -> resize (long side ~1600-2000 px) -> grayscale ->
denoise -> CLAHE contrast -> sharpen if blurred -> coarse rotation (0/90/180/270)
-> deskew (small angles).

Every geometric step is recorded in a 3x3 affine matrix, so boxes found on the
processed image can be mapped back to the input image as the user sees it
(EXIF-corrected, original resolution).
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_PIXELS = 40_000_000  # refuse absurd images (decompression bombs) before decoding
# Variance of the Laplacian over inked areas only (a mostly white page would
# otherwise always look "blurred"). Sharp scans score ~8,000-12,000 at our
# working size; a Gaussian blur of radius 1.8 px scores ~200.
BLUR_THRESHOLD = 800.0
SKEW_SEARCH_DEG = 10.0
MIN_SKEW_TO_FIX_DEG = 0.3


class ImageDecodeError(ValueError):
    """The bytes are not a readable image."""


@dataclass
class PreparedImage:
    """Rotation-independent preprocessing result (computed once per page)."""

    gray: np.ndarray
    matrix: np.ndarray  # original -> gray coordinates
    original_size: tuple[int, int]  # (width, height) of the EXIF-corrected input
    steps: list[str] = field(default_factory=list)
    blurred: bool = False


@dataclass
class PreprocessedImage:
    image: np.ndarray  # 3-channel BGR uint8, ready for the OCR engine
    matrix: np.ndarray  # 3x3 affine: original coordinates -> image coordinates
    original_size: tuple[int, int]
    rotation: int = 0  # degrees clockwise applied to make the page upright
    skew_angle: float = 0.0
    blurred: bool = False
    steps: list[str] = field(default_factory=list)

    def to_original(self, box: list[list[float]]) -> list[list[float]]:
        """Map a box from processed-image pixels back to original-image pixels."""
        inv = np.linalg.inv(self.matrix)
        pts = np.hstack([np.asarray(box, dtype=float), np.ones((len(box), 1))])
        mapped = (inv @ pts.T).T[:, :2]
        w, h = self.original_size
        mapped[:, 0] = mapped[:, 0].clip(0, w)
        mapped[:, 1] = mapped[:, 1].clip(0, h)
        return [[round(float(x), 1), round(float(y), 1)] for x, y in mapped]


# --------------------------------------------------------------------------
# Loading
# --------------------------------------------------------------------------


def load_image(data: bytes) -> np.ndarray:
    """Decode image bytes to an upright BGR array (EXIF orientation applied)."""
    try:
        with Image.open(io.BytesIO(data)) as img:
            if img.width * img.height > MAX_PIXELS:
                raise ImageDecodeError(f"image is too large ({img.width}x{img.height} px)")
            img.seek(0)  # first frame of animated WebP
            img = ImageOps.exif_transpose(img)
            img = _to_rgb(img)
            arr = np.asarray(img, dtype=np.uint8)
    except ImageDecodeError:
        raise
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ImageDecodeError(f"cannot read image: {exc}") from exc
    if arr.ndim != 3 or arr.shape[0] < 8 or arr.shape[1] < 8:
        raise ImageDecodeError("image is empty or too small")
    return cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)


def _to_rgb(img: Image.Image) -> Image.Image:
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        img = img.convert("RGBA")
        background = Image.new("RGBA", img.size, (255, 255, 255, 255))
        return Image.alpha_composite(background, img).convert("RGB")
    if img.mode.startswith("I;16") or img.mode == "I":
        arr = np.asarray(img, dtype=np.float64)
        arr = (255 * (arr - arr.min()) / max(1.0, arr.max() - arr.min())).astype(np.uint8)
        return Image.fromarray(arr).convert("RGB")
    return img.convert("RGB")


# --------------------------------------------------------------------------
# Geometry helpers
# --------------------------------------------------------------------------


def _affine3(m2x3: np.ndarray) -> np.ndarray:
    return np.vstack([m2x3, [0.0, 0.0, 1.0]])


def _rotate_right_angle(img: np.ndarray, rotation: int) -> tuple[np.ndarray, np.ndarray]:
    """Rotate clockwise by 0/90/180/270 degrees; return image and 3x3 matrix."""
    h, w = img.shape[:2]
    rotation %= 360
    if rotation == 90:
        return cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE), np.array([[0, -1, h - 1], [1, 0, 0], [0, 0, 1]], float)
    if rotation == 180:
        return cv2.rotate(img, cv2.ROTATE_180), np.array([[-1, 0, w - 1], [0, -1, h - 1], [0, 0, 1]], float)
    if rotation == 270:
        return cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE), np.array(
            [[0, 1, 0], [-1, 0, w - 1], [0, 0, 1]], float
        )
    return img, np.eye(3)


def _rotate_small(img: np.ndarray, angle: float) -> tuple[np.ndarray, np.ndarray]:
    """Rotate by ``angle`` degrees (counter-clockwise) on an expanded white canvas."""
    h, w = img.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    cos, sin = abs(m[0, 0]), abs(m[0, 1])
    new_w, new_h = int(h * sin + w * cos + 0.5), int(h * cos + w * sin + 0.5)
    m[0, 2] += new_w / 2 - w / 2
    m[1, 2] += new_h / 2 - h / 2
    out = cv2.warpAffine(img, m, (new_w, new_h), flags=cv2.INTER_CUBIC, borderValue=255)
    return out, _affine3(m)


def _ink_mask(gray: np.ndarray, max_side: int = 1000) -> np.ndarray:
    """Binary mask (text = 1) of a downscaled copy, for orientation/skew scoring."""
    h, w = gray.shape[:2]
    scale = min(1.0, max_side / max(h, w))
    small = cv2.resize(gray, (max(1, int(w * scale)), max(1, int(h * scale))), interpolation=cv2.INTER_AREA)
    _, mask = cv2.threshold(small, 0, 1, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    return mask


def _profile_score(mask: np.ndarray) -> float:
    """How strongly ink is organised into horizontal rows (high = text lines are horizontal)."""
    ys, xs = np.nonzero(mask)
    if len(ys) < 50:
        return 0.0
    crop = mask[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    profile = crop.mean(axis=1)
    mean = profile.mean()
    return float(profile.var() / (mean * mean + 1e-9))


# --------------------------------------------------------------------------
# Steps
# --------------------------------------------------------------------------


def ink_sharpness(gray: np.ndarray) -> float | None:
    """Laplacian variance over inked areas; None for a page with (almost) no ink."""
    _, ink = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    ink = cv2.dilate(ink, np.ones((5, 5), np.uint8))
    mask = ink > 0
    if mask.mean() < 0.002 or gray.std() < 2:
        return None
    return float(cv2.Laplacian(gray, cv2.CV_64F)[mask].var())


def prepare(image_bgr: np.ndarray, min_long_side: int = 1600, max_long_side: int = 2000) -> PreparedImage:
    """Resize, grayscale, denoise, CLAHE and (if blurred) sharpen."""
    h, w = image_bgr.shape[:2]
    steps: list[str] = []
    long_side = max(h, w)
    scale = 1.0
    if long_side < min_long_side:
        scale = min_long_side / long_side
    elif long_side > max_long_side:
        scale = max_long_side / long_side
    if abs(scale - 1.0) > 1e-3:
        interp = cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA
        image_bgr = cv2.resize(image_bgr, (round(w * scale), round(h * scale)), interpolation=interp)
        steps.append(f"resize x{scale:.2f}")
    matrix = np.diag([scale, scale, 1.0])

    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    sharpness = ink_sharpness(gray)
    blurred = sharpness is not None and sharpness < BLUR_THRESHOLD

    gray = cv2.fastNlMeansDenoising(gray, None, h=7, templateWindowSize=7, searchWindowSize=21)
    steps.append("denoise")
    gray = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
    steps.append("clahe")
    if blurred:
        soft = cv2.GaussianBlur(gray, (0, 0), 2.0)
        gray = cv2.addWeighted(gray, 1.6, soft, -0.6, 0)
        steps.append(f"sharpen (blur score {sharpness:.0f})")

    return PreparedImage(gray=gray, matrix=matrix, original_size=(w, h), steps=steps, blurred=blurred)


def orientation_candidates(gray: np.ndarray) -> list[int]:
    """Clockwise rotations to try, most likely first.

    Projection profiles tell horizontal text (0/180) from vertical text (90/270);
    which of the pair is upright is settled by OCR confidence in the pipeline.
    """
    mask = _ink_mask(gray)
    horizontal = _profile_score(mask)
    vertical = _profile_score(np.ascontiguousarray(mask.T))
    if vertical > horizontal * 1.3:
        return [90, 270, 0, 180]
    return [0, 180, 90, 270]


def estimate_skew(gray: np.ndarray) -> float:
    """Small skew angle (degrees, counter-clockwise) that makes text rows horizontal."""
    mask = _ink_mask(gray, max_side=800).astype(np.float32)
    if mask.sum() < 50:
        return 0.0
    h, w = mask.shape
    center = (w / 2, h / 2)

    def score(angle: float) -> float:
        m = cv2.getRotationMatrix2D(center, angle, 1.0)
        rotated = cv2.warpAffine(mask, m, (w, h), flags=cv2.INTER_NEAREST, borderValue=0)
        return float(rotated.sum(axis=1).var())

    coarse = np.arange(-SKEW_SEARCH_DEG, SKEW_SEARCH_DEG + 0.01, 0.5)
    best = max(coarse, key=score)
    fine = np.arange(best - 0.5, best + 0.51, 0.1)
    best = max(fine, key=score)
    return round(float(best), 2)


def orient(prepared: PreparedImage, rotation: int) -> PreprocessedImage:
    """Apply a coarse rotation and deskew to a prepared image."""
    steps = list(prepared.steps)
    gray, rot_m = _rotate_right_angle(prepared.gray, rotation)
    matrix = rot_m @ prepared.matrix
    if rotation % 360:
        steps.append(f"rotate {rotation % 360} cw")

    skew = estimate_skew(gray)
    if abs(skew) >= MIN_SKEW_TO_FIX_DEG:
        gray, skew_m = _rotate_small(gray, skew)
        matrix = skew_m @ matrix
        steps.append(f"deskew {skew:+.1f} deg")
    else:
        skew = 0.0

    return PreprocessedImage(
        image=cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR),
        matrix=matrix,
        original_size=prepared.original_size,
        rotation=rotation % 360,
        skew_angle=skew,
        blurred=prepared.blurred,
        steps=steps,
    )


def preprocess(image_bgr: np.ndarray, rotation: int | None = None, **resize_kwargs: int) -> PreprocessedImage:
    """One-shot preprocessing. ``rotation=None`` picks the most likely orientation."""
    prepared = prepare(image_bgr, **resize_kwargs)
    if rotation is None:
        rotation = orientation_candidates(prepared.gray)[0]
    return orient(prepared, rotation)
