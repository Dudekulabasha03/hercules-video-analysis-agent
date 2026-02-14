"""Video processing utilities for frame extraction and analysis."""

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Generator, Optional

import cv2
import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class VideoFrame:
    """Represents a single video frame with metadata."""

    frame: np.ndarray
    timestamp: float
    frame_number: int
    video_path: str


@dataclass
class VideoMetadata:
    """Metadata about a video file."""

    path: str
    duration_seconds: float
    fps: float
    total_frames: int
    width: int
    height: int


def get_video_metadata(video_path: Path) -> Optional[VideoMetadata]:
    """
    Extract metadata from a video file.

    Args:
        video_path: Path to the video file

    Returns:
        VideoMetadata object or None if video cannot be opened
    """
    cap = cv2.VideoCapture(str(video_path))

    if not cap.isOpened():
        logger.error(f"Cannot open video: {video_path}")
        return None

    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        duration = total_frames / fps if fps > 0 else 0

        return VideoMetadata(
            path=str(video_path),
            duration_seconds=duration,
            fps=fps,
            total_frames=total_frames,
            width=width,
            height=height,
        )
    finally:
        cap.release()


def extract_frames(
    video_path: Path,
    interval_seconds: float = 1.0,
    max_frames: int = 500,
) -> Generator[VideoFrame, None, None]:
    """
    Extract frames from a video at specified intervals.

    Args:
        video_path: Path to the video file
        interval_seconds: Time interval between extracted frames
        max_frames: Maximum number of frames to extract

    Yields:
        VideoFrame objects
    """
    cap = cv2.VideoCapture(str(video_path))

    if not cap.isOpened():
        logger.error(f"Cannot open video: {video_path}")
        return

    fps = cap.get(cv2.CAP_PROP_FPS)
    if fps <= 0:
        logger.error(f"Invalid FPS for video: {video_path}")
        cap.release()
        return

    frame_interval = int(fps * interval_seconds)
    frame_count = 0
    extracted_count = 0

    try:
        while extracted_count < max_frames:
            ret, frame = cap.read()
            if not ret:
                break

            if frame_count % frame_interval == 0:
                timestamp = frame_count / fps
                yield VideoFrame(
                    frame=frame,
                    timestamp=timestamp,
                    frame_number=frame_count,
                    video_path=str(video_path),
                )
                extracted_count += 1

            frame_count += 1
    finally:
        cap.release()

    logger.info(f"Extracted {extracted_count} frames from {video_path}")


def extract_frame_at_timestamp(
    video_path: Path,
    timestamp_seconds: float,
) -> Optional[VideoFrame]:
    """
    Extract a single frame at a specific timestamp.

    Args:
        video_path: Path to the video file
        timestamp_seconds: Timestamp in seconds

    Returns:
        VideoFrame object or None if extraction fails
    """
    cap = cv2.VideoCapture(str(video_path))

    if not cap.isOpened():
        logger.error(f"Cannot open video: {video_path}")
        return None

    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        frame_number = int(timestamp_seconds * fps)

        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_number)
        ret, frame = cap.read()

        if ret:
            return VideoFrame(
                frame=frame,
                timestamp=timestamp_seconds,
                frame_number=frame_number,
                video_path=str(video_path),
            )
        return None
    finally:
        cap.release()


def compute_frame_difference(
    frame1: np.ndarray,
    frame2: np.ndarray,
) -> float:
    """
    Compute the structural difference between two frames.

    Args:
        frame1: First frame (BGR)
        frame2: Second frame (BGR)

    Returns:
        Difference score between 0 and 1 (0 = identical, 1 = completely different)
    """
    # Resize frames to same size if needed
    if frame1.shape != frame2.shape:
        frame2 = cv2.resize(frame2, (frame1.shape[1], frame1.shape[0]))

    # Convert to grayscale
    gray1 = cv2.cvtColor(frame1, cv2.COLOR_BGR2GRAY)
    gray2 = cv2.cvtColor(frame2, cv2.COLOR_BGR2GRAY)

    # Compute absolute difference
    diff = cv2.absdiff(gray1, gray2)

    # Normalize to 0-1 range
    return np.mean(diff) / 255.0


def detect_significant_changes(
    video_path: Path,
    threshold: float = 0.05,
    interval_seconds: float = 0.5,
) -> list[dict]:
    """
    Detect timestamps where significant visual changes occur.

    Args:
        video_path: Path to the video file
        threshold: Minimum difference threshold to consider a change significant
        interval_seconds: Interval for frame sampling

    Returns:
        List of change events with timestamps and difference scores
    """
    changes = []
    prev_frame = None

    for video_frame in extract_frames(video_path, interval_seconds):
        if prev_frame is not None:
            diff = compute_frame_difference(prev_frame.frame, video_frame.frame)

            if diff > threshold:
                changes.append({
                    "timestamp": video_frame.timestamp,
                    "frame_number": video_frame.frame_number,
                    "difference_score": diff,
                    "type": categorize_change(diff),
                })

        prev_frame = video_frame

    return changes


def categorize_change(difference_score: float) -> str:
    """
    Categorize the type of change based on difference score.

    Args:
        difference_score: Difference score between 0 and 1

    Returns:
        Category string
    """
    if difference_score > 0.3:
        return "major_change"  # Page navigation, popup
    elif difference_score > 0.15:
        return "moderate_change"  # Section update, form submission
    elif difference_score > 0.05:
        return "minor_change"  # Button click, hover effect
    else:
        return "no_change"


def detect_cursor_position(frame: np.ndarray) -> Optional[tuple[int, int]]:
    """
    Attempt to detect cursor position in a frame.

    Note: This is a simplified implementation. Real cursor detection
    may require more sophisticated methods or OS-level integration.

    Args:
        frame: BGR image from OpenCV

    Returns:
        Tuple of (x, y) coordinates or None if not detected
    """
    # Convert to grayscale
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    # Look for typical cursor patterns (small bright regions)
    # This is a heuristic approach and may not work for all cursor types
    _, thresh = cv2.threshold(gray, 240, 255, cv2.THRESH_BINARY)

    # Find contours
    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    for contour in contours:
        area = cv2.contourArea(contour)
        # Cursor is typically small
        if 50 < area < 500:
            M = cv2.moments(contour)
            if M["m00"] != 0:
                cx = int(M["m10"] / M["m00"])
                cy = int(M["m01"] / M["m00"])
                return (cx, cy)

    return None


def save_frame(
    frame: np.ndarray,
    output_path: Path,
    timestamp: Optional[float] = None,
) -> Path:
    """
    Save a frame to disk.

    Args:
        frame: BGR image from OpenCV
        output_path: Directory to save the frame
        timestamp: Optional timestamp for filename

    Returns:
        Path to the saved frame
    """
    output_path.mkdir(parents=True, exist_ok=True)

    if timestamp is not None:
        filename = f"frame_{timestamp:.2f}s.png"
    else:
        import time
        filename = f"frame_{int(time.time() * 1000)}.png"

    filepath = output_path / filename
    cv2.imwrite(str(filepath), frame)

    return filepath


def create_video_timeline(
    video_path: Path,
    events: list[dict],
    output_path: Path,
) -> Path:
    """
    Create a visual timeline of events from a video.

    Args:
        video_path: Path to the video file
        events: List of events with timestamps
        output_path: Directory to save the timeline

    Returns:
        Path to the saved timeline image
    """
    metadata = get_video_metadata(video_path)
    if not metadata:
        raise ValueError(f"Cannot read video metadata: {video_path}")

    # Create timeline image
    timeline_width = 1200
    timeline_height = 200
    timeline = np.ones((timeline_height, timeline_width, 3), dtype=np.uint8) * 255

    # Draw timeline base
    cv2.line(timeline, (50, 100), (timeline_width - 50, 100), (0, 0, 0), 2)

    # Draw events
    for event in events:
        x = int(50 + (event["timestamp"] / metadata.duration_seconds) * (timeline_width - 100))
        color = (0, 255, 0) if event.get("status") == "observed" else (0, 0, 255)
        cv2.circle(timeline, (x, 100), 8, color, -1)

        # Draw label
        label = event.get("description", "")[:20]
        cv2.putText(
            timeline, label, (x - 30, 80),
            cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 0), 1
        )

    output_path.mkdir(parents=True, exist_ok=True)
    filepath = output_path / "timeline.png"
    cv2.imwrite(str(filepath), timeline)

    return filepath
