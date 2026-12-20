"""OCR engine interface and implementations.

Everything that turns pixels into text sits behind ``OCREngine.run(image)``, so
tests use ``FakeOCREngine`` and never download PaddleOCR models. PaddleOCR is
imported lazily, on first use.
"""
from __future__ import annotations

import logging
import threading
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Optional, Protocol, Sequence

import numpy as np

logger = logging.getLogger(__name__)

Point = list[float]


@dataclass
class TextLine:
    """One line of text found on a page."""

    text: str
    confidence: float  # 0..1
    box: list[Point]  # [[x1,y1],[x2,y2],[x3,y3],[x4,y4]] in the upright (processed) page
    page: int = 1
    id: int = 0  # assigned by the pipeline, unique across the document
    # The same box in the input image's coordinates (what the API returns). Rows are
    # grouped on ``box`` because a sideways photo has vertical text in its own frame.
    orig_box: Optional[list[Point]] = None

    @property
    def output_box(self) -> list[Point]:
        return self.orig_box if self.orig_box is not None else self.box

    @property
    def x_min(self) -> float:
        return min(p[0] for p in self.box)

    @property
    def x_max(self) -> float:
        return max(p[0] for p in self.box)

    @property
    def y_min(self) -> float:
        return min(p[1] for p in self.box)

    @property
    def y_max(self) -> float:
        return max(p[1] for p in self.box)

    @property
    def y_center(self) -> float:
        return (self.y_min + self.y_max) / 2

    @property
    def height(self) -> float:
        return max(1.0, self.y_max - self.y_min)


def rect_box(x0: float, y0: float, x1: float, y1: float) -> list[Point]:
    """Axis-aligned rectangle as a 4-point box (clockwise from top-left)."""
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


class OCREngineError(RuntimeError):
    """The engine could not run (not installed, model failed to load, ...)."""


class OCREngine(Protocol):
    name: str

    @property
    def version(self) -> str: ...

    def run(self, image: np.ndarray) -> list[TextLine]:
        """OCR one BGR or grayscale image. Returned boxes are in that image's pixels."""
        ...


@dataclass
class FakeOCREngine:
    """Deterministic engine for tests and for running without PaddleOCR.

    ``lines`` may be a fixed list (returned for every image) or a callable
    ``image -> list[TextLine]``. With no lines it finds no text, so an image
    yields ``extraction_status: "failed"`` rather than made-up content.
    """

    lines: Sequence[TextLine] | Callable[[np.ndarray], list[TextLine]] = field(default_factory=list)
    name: str = "fake"
    calls: int = 0

    @property
    def version(self) -> str:
        return "fake-1"

    def run(self, image: np.ndarray) -> list[TextLine]:
        self.calls += 1
        if callable(self.lines):
            return list(self.lines(image))
        return [
            TextLine(text=ln.text, confidence=ln.confidence, box=[list(p) for p in ln.box], page=ln.page)
            for ln in self.lines
        ]


class PaddleOCREngine:
    """PaddleOCR wrapper. Supports the 3.x ``predict`` API and the 2.x ``ocr`` API."""

    name = "paddleocr"

    def __init__(
        self,
        lang: str = "en",
        det_model: Optional[str] = "PP-OCRv5_mobile_det",
        rec_model: Optional[str] = "PP-OCRv5_mobile_rec",
        runtime: str = "onnxruntime",
        mkldnn: bool = False,
        det_limit: int = 960,
    ) -> None:
        self.lang = lang
        self.det_model = det_model
        self.rec_model = rec_model
        self.runtime = runtime
        self.mkldnn = mkldnn
        self.det_limit = det_limit
        self._ocr: Any = None
        self._api: str = ""
        self._version = "unknown"
        self._lock = threading.Lock()

    @property
    def version(self) -> str:
        return self._version

    def load(self) -> None:
        with self._lock:
            if self._ocr is not None:
                return
            try:
                import paddleocr  # lazy: heavy import, optional dependency
                from paddleocr import PaddleOCR
            except Exception as exc:  # ImportError, or a broken paddle install
                raise OCREngineError(
                    "PaddleOCR is not installed. Run `pip install -r requirements.txt`, "
                    "or set OCR_ENGINE=fake to run without it."
                ) from exc
            self._version = getattr(paddleocr, "__version__", "unknown")
            try:
                try:
                    # PaddleOCR 3.x. Orientation and deskew are done by our own
                    # preprocessing so that boxes can be mapped back to the input.
                    kwargs: dict[str, Any] = {
                        "use_doc_orientation_classify": False,
                        "use_doc_unwarping": False,
                        "use_textline_orientation": False,
                        "text_det_limit_side_len": self.det_limit,
                        "text_det_limit_type": "max",
                        "enable_mkldnn": self.mkldnn,
                    }
                    if self.det_model:
                        kwargs["text_detection_model_name"] = self.det_model
                    if self.rec_model:
                        kwargs["text_recognition_model_name"] = self.rec_model
                    else:
                        kwargs["lang"] = self.lang
                    if self.runtime == "onnxruntime":
                        kwargs["engine"] = "onnxruntime"
                    self._ocr = PaddleOCR(**kwargs)
                    self._api = "predict"
                except TypeError:
                    self._ocr = PaddleOCR(lang=self.lang, use_angle_cls=False, show_log=False)  # 2.x
                    self._api = "ocr"
            except Exception as exc:
                raise OCREngineError(f"PaddleOCR failed to load: {exc}") from exc
            logger.info(
                "PaddleOCR %s loaded (api=%s, det=%s, rec=%s, runtime=%s)",
                self._version, self._api, self.det_model, self.rec_model, self.runtime,
            )  # fmt: skip

    def run(self, image: np.ndarray) -> list[TextLine]:
        self.load()
        if image.ndim == 2:
            image = np.stack([image] * 3, axis=-1)
        try:
            if self._api == "predict":
                return list(_lines_from_v3(self._ocr.predict(image)))
            return list(_lines_from_v2(self._ocr.ocr(image, cls=False)))
        except Exception as exc:
            raise OCREngineError(f"PaddleOCR failed while reading the page: {str(exc)[:200]}") from exc


def _get(res: Any, key: str) -> Any:
    """Read a key from a PaddleOCR 3.x result object (dict-like, or via .json)."""
    try:
        return res[key]
    except (KeyError, TypeError, IndexError):
        pass
    data = getattr(res, "json", None)
    if callable(data):
        data = data()
    if isinstance(data, dict):
        data = data.get("res", data)
        return data.get(key)
    return None


def _lines_from_v3(results: Iterable[Any]) -> Iterable[TextLine]:
    for res in results or []:
        texts = _get(res, "rec_texts") or []
        scores = _get(res, "rec_scores")
        polys = _get(res, "rec_polys")
        if polys is None:
            polys = _get(res, "dt_polys")
        if scores is None:
            scores = [0.0] * len(texts)
        if polys is None:
            polys = []
        for text, score, poly in zip(texts, scores, polys):
            text = str(text).strip()
            if not text:
                continue
            pts = np.asarray(poly, dtype=float).reshape(-1, 2)
            if len(pts) != 4:  # reduce any polygon to its bounding rectangle
                pts = np.asarray(rect_box(pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max()))
            yield TextLine(text=text, confidence=_clip01(score), box=pts.tolist())


def _lines_from_v2(results: Any) -> Iterable[TextLine]:
    for page in results or []:
        for item in page or []:
            try:
                box, (text, score) = item
            except (TypeError, ValueError):
                continue
            text = str(text).strip()
            if text:
                yield TextLine(text=text, confidence=_clip01(score), box=[[float(x), float(y)] for x, y in box])


def _clip01(value: Any) -> float:
    try:
        return float(min(1.0, max(0.0, float(value))))
    except (TypeError, ValueError):
        return 0.0


_engine_lock = threading.Lock()
_engine: Optional[OCREngine] = None


def get_engine() -> OCREngine:
    """The process-wide engine chosen by ``OCR_ENGINE`` (created lazily)."""
    global _engine
    with _engine_lock:
        if _engine is None:
            from app.config import get_settings

            s = get_settings()
            if s.engine == "fake":
                _engine = FakeOCREngine()
            else:
                _engine = PaddleOCREngine(
                    lang=s.lang,
                    det_model=s.paddle_det_model or None,
                    rec_model=s.paddle_rec_model or None,
                    runtime=s.paddle_runtime,
                    mkldnn=s.paddle_mkldnn,
                    det_limit=s.paddle_det_limit,
                )
        return _engine


def set_engine(engine: Optional[OCREngine]) -> None:
    """Replace the process-wide engine (tests, evaluation)."""
    global _engine
    with _engine_lock:
        _engine = engine
