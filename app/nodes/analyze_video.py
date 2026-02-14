"""Video analysis node for detecting actions in video frames."""

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from app.config import AnalysisConfig
from app.utils.ocr_utils import extract_text_from_frame, find_text_in_frame
from app.utils.video_utils import (
    VideoMetadata,
    compute_frame_difference,
    detect_significant_changes,
    extract_frame_at_timestamp,
    extract_frames,
    get_video_metadata,
    save_frame,
)

logger = logging.getLogger(__name__)


@dataclass
class VideoObservation:
    """An observed action or event in the video."""

    timestamp: float
    frame_number: int
    description: str
    action_type: str
    detected_text: list[str] = field(default_factory=list)
    confidence: float = 0.0
    evidence_path: Optional[str] = None
    metadata: dict = field(default_factory=dict)


@dataclass
class VideoAnalysisResult:
    """Complete analysis result for all videos."""

    observations: list[VideoObservation]
    video_metadata: list[VideoMetadata]
    total_duration: float
    significant_changes: list[dict]
    timeline: list[dict]


def analyze_videos(
    video_paths: list[Path],
    config: AnalysisConfig,
) -> VideoAnalysisResult:
    """
    Analyze multiple videos to detect actions and changes.

    Args:
        video_paths: List of paths to video files
        config: Analysis configuration

    Returns:
        VideoAnalysisResult containing all observations
    """
    all_observations = []
    all_metadata = []
    all_changes = []
    total_duration = 0.0

    for video_path in video_paths:
        logger.info(f"Analyzing video: {video_path}")

        # Get video metadata
        metadata = get_video_metadata(video_path)
        if metadata is None:
            logger.warning(f"Could not read video metadata: {video_path}")
            continue

        all_metadata.append(metadata)
        total_duration += metadata.duration_seconds

        # Detect significant changes
        changes = detect_significant_changes(
            video_path,
            threshold=config.min_frame_difference_threshold,
            interval_seconds=config.frame_interval_seconds / 2,
        )
        all_changes.extend(changes)

        # Analyze frames for actions
        observations = analyze_video_frames(
            video_path,
            config,
        )
        all_observations.extend(observations)

    # Sort all observations by timestamp
    all_observations.sort(key=lambda x: x.timestamp)

    # Build timeline
    timeline = build_timeline(all_observations, all_changes)

    return VideoAnalysisResult(
        observations=all_observations,
        video_metadata=all_metadata,
        total_duration=total_duration,
        significant_changes=all_changes,
        timeline=timeline,
    )


def analyze_video_frames(
    video_path: Path,
    config: AnalysisConfig,
) -> list[VideoObservation]:
    """
    Analyze frames from a video to detect actions.

    Args:
        video_path: Path to the video file
        config: Analysis configuration

    Returns:
        List of VideoObservation objects
    """
    observations = []
    prev_frame = None
    prev_text = ""

    for video_frame in extract_frames(
        video_path,
        interval_seconds=config.frame_interval_seconds,
        max_frames=config.max_frames_per_video,
    ):
        # Extract text from frame
        ocr_result = extract_text_from_frame(
            video_frame.frame,
            language=config.ocr_language,
            confidence_threshold=config.ocr_confidence_threshold,
        )

        current_text = ocr_result.text

        # Detect changes from previous frame
        if prev_frame is not None:
            frame_diff = compute_frame_difference(prev_frame, video_frame.frame)

            # Significant visual change detected
            if frame_diff > config.min_frame_difference_threshold:
                # Analyze what changed
                observation = analyze_frame_change(
                    video_frame,
                    prev_text,
                    current_text,
                    frame_diff,
                    config,
                )

                if observation:
                    observations.append(observation)

        prev_frame = video_frame.frame
        prev_text = current_text

    return observations


def analyze_frame_change(
    video_frame,
    prev_text: str,
    current_text: str,
    frame_diff: float,
    config: AnalysisConfig,
) -> Optional[VideoObservation]:
    """
    Analyze a frame change to determine what action occurred.

    Args:
        video_frame: Current video frame
        prev_text: Text from previous frame
        current_text: Text from current frame
        frame_diff: Difference score between frames
        config: Analysis configuration

    Returns:
        VideoObservation or None
    """
    # Determine action type based on change characteristics
    action_type = "unknown"
    description = ""
    confidence = 0.5

    # Analyze text changes
    prev_words = set(prev_text.lower().split())
    current_words = set(current_text.lower().split())

    new_words = current_words - prev_words
    removed_words = prev_words - current_words

    # Detect page navigation (major change + different text)
    if frame_diff > 0.3:
        action_type = "navigate"
        description = "Page navigation detected"
        confidence = 0.8

        # Try to identify the new page
        if new_words:
            page_indicators = ["login", "home", "dashboard", "settings", "account", "profile"]
            for indicator in page_indicators:
                if indicator in new_words:
                    description = f"Navigated to {indicator} page"
                    confidence = 0.9
                    break

    # Detect form input (moderate change + new text)
    elif 0.05 < frame_diff < 0.2 and new_words:
        action_type = "enter_text"
        new_text = " ".join(list(new_words)[:5])
        description = f"Text entered: {new_text}"
        confidence = 0.7

    # Detect button click (small change)
    elif 0.02 < frame_diff < 0.15:
        action_type = "click"
        description = "Button or element clicked"
        confidence = 0.6

        # Look for button-like text
        button_words = ["submit", "login", "save", "cancel", "ok", "next", "continue"]
        for word in button_words:
            if word in current_words:
                description = f"Clicked '{word}' button"
                confidence = 0.8
                break

    # Detect popup/modal
    elif frame_diff > 0.15 and len(new_words) > 10:
        action_type = "popup"
        description = "Popup or modal appeared"
        confidence = 0.7

    # Skip if confidence too low
    if confidence < config.confidence_threshold:
        return None

    # Save evidence frame if configured
    evidence_path = None
    if config.save_evidence_frames:
        evidence_path = str(save_frame(
            video_frame.frame,
            config.evidence_output_dir,
            video_frame.timestamp,
        ))

    return VideoObservation(
        timestamp=video_frame.timestamp,
        frame_number=video_frame.frame_number,
        description=description,
        action_type=action_type,
        detected_text=list(current_words)[:20],
        confidence=confidence,
        evidence_path=evidence_path,
        metadata={
            "frame_diff": frame_diff,
            "new_words": list(new_words)[:10],
            "removed_words": list(removed_words)[:10],
        },
    )


def search_for_action_in_video(
    video_path: Path,
    action: str,
    target: str,
    config: AnalysisConfig,
) -> Optional[VideoObservation]:
    """
    Search for a specific action in a video.

    Args:
        video_path: Path to the video file
        action: Action type to search for (click, enter_text, etc.)
        target: Target element or text
        config: Analysis configuration

    Returns:
        VideoObservation if found, None otherwise
    """
    logger.debug(f"Searching for action '{action}' on target '{target}'")

    for video_frame in extract_frames(
        video_path,
        interval_seconds=config.frame_interval_seconds,
        max_frames=config.max_frames_per_video,
    ):
        # Search for target text in frame
        found = find_text_in_frame(
            video_frame.frame,
            target,
            config.ocr_language,
            fuzzy_match=True,
        )

        if found:
            evidence_path = None
            if config.save_evidence_frames:
                evidence_path = str(save_frame(
                    video_frame.frame,
                    config.evidence_output_dir,
                    video_frame.timestamp,
                ))

            return VideoObservation(
                timestamp=video_frame.timestamp,
                frame_number=video_frame.frame_number,
                description=f"Found '{target}' in frame",
                action_type=action,
                detected_text=[target],
                confidence=0.8,
                evidence_path=evidence_path,
                metadata={"found_location": found},
            )

    return None


def build_timeline(
    observations: list[VideoObservation],
    changes: list[dict],
) -> list[dict]:
    """
    Build a unified timeline from observations and changes.

    Args:
        observations: List of video observations
        changes: List of detected changes

    Returns:
        Sorted list of timeline events
    """
    timeline = []

    # Add observations to timeline
    for obs in observations:
        timeline.append({
            "timestamp": obs.timestamp,
            "type": "observation",
            "action": obs.action_type,
            "description": obs.description,
            "confidence": obs.confidence,
        })

    # Add significant changes to timeline
    for change in changes:
        timeline.append({
            "timestamp": change["timestamp"],
            "type": "change",
            "change_type": change["type"],
            "score": change["difference_score"],
        })

    # Sort by timestamp
    timeline.sort(key=lambda x: x["timestamp"])

    return timeline


def node_analyze_video(state: dict) -> dict:
    """
    LangGraph node function for video analysis.

    Args:
        state: Current graph state

    Returns:
        Updated state with video analysis results
    """
    video_paths = [Path(p) for p in state.get("video_paths", [])]
    config = state.get("config", AnalysisConfig())

    if not video_paths:
        return {
            **state,
            "error": "No video paths provided",
            "video_analysis": None,
        }

    # Validate video paths
    missing_videos = [p for p in video_paths if not p.exists()]
    if missing_videos:
        return {
            **state,
            "error": f"Video files not found: {missing_videos}",
            "video_analysis": None,
        }

    # Perform analysis
    analysis_result = analyze_videos(video_paths, config)

    logger.info(
        f"Video analysis complete: {len(analysis_result.observations)} observations, "
        f"{analysis_result.total_duration:.1f}s total duration"
    )

    # Convert to serializable format
    observations_data = [
        {
            "timestamp": obs.timestamp,
            "frame_number": obs.frame_number,
            "description": obs.description,
            "action_type": obs.action_type,
            "confidence": obs.confidence,
            "evidence_path": obs.evidence_path,
            "detected_text": obs.detected_text,
        }
        for obs in analysis_result.observations
    ]

    return {
        **state,
        "video_analysis": analysis_result,
        "video_observations": observations_data,
        "video_timeline": analysis_result.timeline,
        "total_video_duration": analysis_result.total_duration,
    }
