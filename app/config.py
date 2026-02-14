"""Configuration management for the Hercules Video Analysis Agent."""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class AnalysisConfig:
    """Configuration for video analysis parameters."""

    # Frame extraction settings
    frame_interval_seconds: float = 1.0
    min_frame_difference_threshold: float = 0.05
    max_frames_per_video: int = 500

    # OCR settings
    ocr_confidence_threshold: float = 0.6
    ocr_language: str = "eng"

    # Deviation detection settings
    confidence_threshold: float = 0.7
    timestamp_tolerance_seconds: float = 2.0

    # Output settings
    save_evidence_frames: bool = True
    evidence_output_dir: Path = field(default_factory=lambda: Path("outputs/evidence"))

    # LLM settings
    openai_api_key: Optional[str] = field(default_factory=lambda: os.getenv("OPENAI_API_KEY"))
    llm_model: str = field(default_factory=lambda: os.getenv("LLM_MODEL", "gpt-4o"))
    llm_temperature: float = 0.0

    def __post_init__(self) -> None:
        """Ensure output directories exist."""
        self.evidence_output_dir.mkdir(parents=True, exist_ok=True)


@dataclass
class InputPaths:
    """Input file paths for analysis."""

    planning_log: Path
    videos: list[Path]
    test_output: Path

    def validate(self) -> list[str]:
        """Validate that all input files exist."""
        errors = []
        if not self.planning_log.exists():
            errors.append(f"Planning log not found: {self.planning_log}")
        for video in self.videos:
            if not video.exists():
                errors.append(f"Video file not found: {video}")
        if not self.test_output.exists():
            errors.append(f"Test output not found: {self.test_output}")
        return errors


def get_config() -> AnalysisConfig:
    """Get the analysis configuration from environment variables."""
    return AnalysisConfig(
        frame_interval_seconds=float(os.getenv("FRAME_INTERVAL_SECONDS", "1.0")),
        min_frame_difference_threshold=float(os.getenv("MIN_FRAME_DIFF_THRESHOLD", "0.05")),
        max_frames_per_video=int(os.getenv("MAX_FRAMES_PER_VIDEO", "500")),
        ocr_confidence_threshold=float(os.getenv("OCR_CONFIDENCE_THRESHOLD", "0.6")),
        ocr_language=os.getenv("OCR_LANGUAGE", "eng"),
        confidence_threshold=float(os.getenv("CONFIDENCE_THRESHOLD", "0.7")),
        timestamp_tolerance_seconds=float(os.getenv("TIMESTAMP_TOLERANCE_SECONDS", "2.0")),
        save_evidence_frames=os.getenv("SAVE_EVIDENCE_FRAMES", "true").lower() == "true",
        evidence_output_dir=Path(os.getenv("EVIDENCE_OUTPUT_DIR", "outputs/evidence")),
        openai_api_key=os.getenv("OPENAI_API_KEY"),
        llm_model=os.getenv("LLM_MODEL", "gpt-4o"),
        llm_temperature=float(os.getenv("LLM_TEMPERATURE", "0.0")),
    )
