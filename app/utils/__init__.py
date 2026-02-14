"""Utility modules for video analysis."""

from .ocr_utils import (
    OCRResult,
    detect_ui_elements,
    extract_text_from_frame,
    find_text_in_frame,
)
from .video_utils import (
    VideoFrame,
    VideoMetadata,
    compute_frame_difference,
    create_video_timeline,
    detect_significant_changes,
    extract_frame_at_timestamp,
    extract_frames,
    get_video_metadata,
    save_frame,
)
from .xml_parser import (
    TestCase,
    TestReport,
    TestSuite,
    extract_test_steps_from_output,
    parse_junit_xml,
    parse_test_output,
)

__all__ = [
    "OCRResult",
    "VideoFrame",
    "VideoMetadata",
    "TestCase",
    "TestSuite",
    "TestReport",
    "extract_text_from_frame",
    "find_text_in_frame",
    "detect_ui_elements",
    "get_video_metadata",
    "extract_frames",
    "extract_frame_at_timestamp",
    "compute_frame_difference",
    "detect_significant_changes",
    "save_frame",
    "create_video_timeline",
    "parse_junit_xml",
    "parse_test_output",
    "extract_test_steps_from_output",
]
