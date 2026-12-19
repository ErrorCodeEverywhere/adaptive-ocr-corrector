"""Contextual review of OCR text with optional local feedback."""
from .image import OCR, ImagePlan, ImageResult, plan_image
from .english import EnglishResult, Finding, review_english
from .syntax import PythonResult, review_python
from .vision import VisionResult
from .layout import OCRLine, RetryRequest, RetryDecision, LayoutResult, ink_bands, review_layout
from .structure import PageResult, review_page
from .paddle_layout import paddle_lines, review_paddle, review_paddle_page
from .project import ProjectContext, ProjectEdit, ProjectResult
from .active import ReviewItem
from .joint import JointResult, review_joint, recognize_joint
from .routing import EngineText
from .router import OCRRouter, RoutedResult
from .api import Corrector, Result, TextResult
from .chinese import segment_chinese
from .han_model import ChineseBert
from .document import review_document, DocumentResult
from .match_fields import match as match_fields
from .engine import tesseract_confidence
from .context import run
from .semantic import LocalE5

__version__ = "1.1.0a11"
from .table import TableCell, TableResult

from .values import ValueCheck, audit_value, quantity_spans

from .cross import ValueComparison, compare_values

from .mixed_page import MixedPage, PageRegion
from .page_queue import PageReview, rank_pages
from .ocr_export import OCRExport, ExportLine, parse_ocr_output
from .local_service import LocalOCRService
from .evaluation import Evaluation, StageScore, evaluate_stages
from .pipeline import EvaluatedResult, Pipeline, PipelineResult, PreparedImage, preprocess_image, postprocess_text

from .processing import ProcessingHistory, ProcessingChoice

from .batch import run_batch, export_batch, plan_batch, score_page

__all__ = ["run_batch", "export_batch", "plan_batch", "score_page", "ProcessingHistory", "ProcessingChoice", "Evaluation", "StageScore", "evaluate_stages", "EvaluatedResult", "OCRExport", "ExportLine", "parse_ocr_output", "LocalOCRService", "Pipeline", "PipelineResult", "PreparedImage", "preprocess_image", "postprocess_text", "PageReview", "rank_pages", "MixedPage", "PageRegion", "ValueComparison", "compare_values", "ValueCheck", "audit_value", "quantity_spans", "TableCell", "TableResult", "OCRRouter", "RoutedResult", "VisionResult", "OCR", "ImagePlan", "ImageResult", "plan_image", "EnglishResult", "Finding", "review_english", "PythonResult", "review_python", "PageResult", "review_page", "review_paddle_page", "OCRLine", "RetryRequest", "RetryDecision", "LayoutResult", "ink_bands", "review_layout", "paddle_lines", "review_paddle", "ReviewItem", "ProjectContext", "ProjectEdit", "ProjectResult", "review_joint", "recognize_joint", "JointResult", "EngineText", "ChineseBert", "segment_chinese", "review_document", "DocumentResult", "tesseract_confidence", "LocalE5", "Corrector", "Result", "TextResult", "match_fields", "run", "__version__"]
