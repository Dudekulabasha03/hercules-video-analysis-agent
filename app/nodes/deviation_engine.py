"""Deviation engine node for detecting discrepancies between plan and execution."""

import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

logger = logging.getLogger(__name__)


class DeviationStatus(Enum):
    """Status of a step verification."""

    OBSERVED = "observed"
    MISSING = "missing"
    ALTERED = "altered"
    INCONSISTENT = "inconsistent"
    UNKNOWN = "unknown"


@dataclass
class StepDeviation:
    """Represents a deviation analysis for a single step."""

    step_number: int
    description: str
    action: str
    target: str
    status: DeviationStatus
    confidence: float
    timestamp: Optional[float] = None
    notes: str = ""
    evidence_path: Optional[str] = None
    video_observation: Optional[dict] = None
    test_result: Optional[dict] = None
    metadata: dict = field(default_factory=dict)


@dataclass
class DeviationReport:
    """Complete deviation analysis report."""

    deviations: list[StepDeviation]
    total_steps: int
    observed_steps: int
    missing_steps: int
    altered_steps: int
    inconsistent_steps: int
    accuracy: float
    deviation_rate: float
    consistency_score: float
    order_drift_detected: bool = False
    order_drift_details: list[dict] = field(default_factory=list)


def detect_deviations(
    planned_steps: list[dict],
    video_observations: list[dict],
    test_validation: Optional[dict],
    timestamp_tolerance: float = 2.0,
    execution_trace: Optional[list] = None,
) -> DeviationReport:
    """
    Detect deviations between planned steps and observed execution.

    Args:
        planned_steps: List of planned steps from planning log
        video_observations: List of observations from video analysis
        test_validation: Test output validation results
        timestamp_tolerance: Tolerance for timestamp matching (seconds)
        execution_trace: List of ExecutionEntry from Hercules logs showing actual execution

    Returns:
        DeviationReport with all deviation analysis
    """
    deviations = []
    observed_count = 0
    missing_count = 0
    altered_count = 0
    inconsistent_count = 0

    # Track matched video observations
    matched_observations = set()

    # Check order drift
    order_drift_detected = False
    order_drift_details = []

    last_matched_timestamp = -1.0

    for step in planned_steps:
        step_number = step.get("step_number", 0)
        description = step.get("description", "")
        action = step.get("action", "")
        target = step.get("target", "")

        # Find matching execution from Hercules logs (most reliable)
        exec_match = find_matching_execution(
            step, execution_trace, step_number
        )

        # Find matching video observation
        video_match = find_matching_observation(
            step,
            video_observations,
            matched_observations,
            timestamp_tolerance,
        )

        # Find matching test result
        test_match = None
        if test_validation:
            test_match = find_matching_test_result(step, test_validation)

        # Determine deviation status - prioritize execution trace
        status, confidence, notes = analyze_step_status(
            step, video_match, test_match, exec_match
        )

        # Check for order drift
        if video_match and video_match.get("timestamp", 0) < last_matched_timestamp:
            order_drift_detected = True
            order_drift_details.append({
                "step_number": step_number,
                "expected_after": last_matched_timestamp,
                "observed_at": video_match.get("timestamp"),
                "description": description,
            })

        if video_match:
            last_matched_timestamp = video_match.get("timestamp", last_matched_timestamp)

        # Create deviation record
        deviation = StepDeviation(
            step_number=step_number,
            description=description,
            action=action,
            target=target,
            status=status,
            confidence=confidence,
            timestamp=video_match.get("timestamp") if video_match else None,
            notes=notes,
            evidence_path=video_match.get("evidence_path") if video_match else None,
            video_observation=video_match,
            test_result=test_match,
        )

        deviations.append(deviation)

        # Update counts
        if status == DeviationStatus.OBSERVED:
            observed_count += 1
        elif status == DeviationStatus.MISSING:
            missing_count += 1
        elif status == DeviationStatus.ALTERED:
            altered_count += 1
        elif status == DeviationStatus.INCONSISTENT:
            inconsistent_count += 1

    total_steps = len(planned_steps)

    # Calculate metrics
    accuracy = observed_count / total_steps if total_steps > 0 else 0.0
    deviation_rate = (missing_count + altered_count + inconsistent_count) / total_steps if total_steps > 0 else 0.0

    # Consistency score considers test output alignment
    test_alignment = 0
    if test_validation:
        passed = test_validation.get("passed_tests", 0)
        total = test_validation.get("total_tests", 1)
        test_alignment = passed / total if total > 0 else 0.0

    consistency_score = (accuracy + test_alignment) / 2

    return DeviationReport(
        deviations=deviations,
        total_steps=total_steps,
        observed_steps=observed_count,
        missing_steps=missing_count,
        altered_steps=altered_count,
        inconsistent_steps=inconsistent_count,
        accuracy=accuracy,
        deviation_rate=deviation_rate,
        consistency_score=consistency_score,
        order_drift_detected=order_drift_detected,
        order_drift_details=order_drift_details,
    )


def find_matching_observation(
    step: dict,
    observations: list[dict],
    matched: set,
    timestamp_tolerance: float,
) -> Optional[dict]:
    """
    Find a video observation that matches a planned step.

    Args:
        step: Planned step dictionary
        observations: List of video observations
        matched: Set of already matched observation indices
        timestamp_tolerance: Tolerance for timestamp matching

    Returns:
        Matching observation or None
    """
    action = step.get("action", "").lower()
    target = step.get("target", "").lower()
    description = step.get("description", "").lower()

    best_match = None
    best_score = 0.0
    best_idx = -1

    for idx, obs in enumerate(observations):
        if idx in matched:
            continue

        score = compute_observation_match_score(
            action, target, description, obs
        )

        if score > best_score and score > 0.3:
            best_score = score
            best_match = obs
            best_idx = idx

    if best_match and best_idx >= 0:
        matched.add(best_idx)

    return best_match


def compute_observation_match_score(
    action: str,
    target: str,
    description: str,
    observation: dict,
) -> float:
    """
    Compute match score between a step and an observation.

    Args:
        action: Step action type
        target: Step target
        description: Step description
        observation: Video observation dictionary

    Returns:
        Match score between 0 and 1
    """
    score = 0.0
    factors = 0

    obs_action = observation.get("action_type", "").lower()
    obs_description = observation.get("description", "").lower()
    obs_text = " ".join(observation.get("detected_text", [])).lower()

    # Action type match
    if action and obs_action:
        factors += 1
        if action == obs_action:
            score += 1.0
        elif action in obs_action or obs_action in action:
            score += 0.5

    # Target in detected text
    if target:
        factors += 1
        target_lower = target.lower()
        if target_lower in obs_text:
            score += 1.0
        elif any(word in obs_text for word in target_lower.split()):
            score += 0.5

    # Description similarity
    if description and obs_description:
        factors += 1
        desc_words = set(description.split())
        obs_words = set(obs_description.split())
        overlap = len(desc_words & obs_words)
        if overlap > 0:
            score += 0.6 * (overlap / max(len(desc_words), len(obs_words)))

    return score / factors if factors > 0 else 0.0


def find_matching_execution(
    step: dict,
    execution_trace: Optional[list],
    step_number: int,
) -> Optional[object]:
    """
    Find a matching execution entry from Hercules logs.

    The execution trace entries don't map 1:1 to steps. Each entry
    can cover one or more steps. We match by content similarity.

    Args:
        step: Planned step dictionary
        execution_trace: List of ExecutionEntry objects
        step_number: Current step number

    Returns:
        Matching ExecutionEntry or None
    """
    if not execution_trace:
        return None

    description = step.get("description", "").lower()
    action = step.get("action", "").lower()

    # Map steps to their corresponding execution entries based on content
    # Each execution entry's step_summary describes what was done
    best_match = None
    best_score = 0.0

    for exec_entry in execution_trace:
        summary = exec_entry.step_summary.lower()
        details = exec_entry.details.lower() if exec_entry.details else ""

        score = 0.0

        # Check for keyword matches
        if "navigate" in description or "homepage" in description:
            if "homepage" in summary or "loaded" in summary or "navigate" in summary:
                score += 0.8
        if "search" in description and ("search" in summary or "search" in details):
            score += 0.8
        if "enter" in description or "type" in description:
            if "enter" in summary or "type" in summary or "text" in summary:
                score += 0.8
        if "filter" in description:
            if "filter" in summary or "neck" in summary.lower():
                score += 0.8
        if "validate" in description or "verify" in description:
            if "valid" in summary or "verif" in summary or "confirm" in details:
                score += 0.6
        if "click" in description:
            if "click" in summary:
                score += 0.8

        # Word overlap scoring
        desc_words = set(description.split())
        summary_words = set(summary.split())
        overlap = len(desc_words & summary_words)
        if overlap > 2:
            score += 0.3 * min(overlap / 5, 1.0)

        if score > best_score:
            best_score = score
            best_match = exec_entry

    # Only return match if score is good enough
    if best_score >= 0.5:
        return best_match

    # Fallback: use index-based mapping for early steps
    # First few execution entries typically cover early plan steps
    if step_number <= len(execution_trace):
        return execution_trace[step_number - 1]

    return None


def find_matching_test_result(
    step: dict,
    test_validation: dict,
) -> Optional[dict]:
    """
    Find a test result that matches a planned step.

    Args:
        step: Planned step dictionary
        test_validation: Test validation results

    Returns:
        Matching test result or None
    """
    test_steps = test_validation.get("test_steps", [])
    action = step.get("action", "").lower()
    target = step.get("target", "").lower()
    description = step.get("description", "").lower()

    for test_step in test_steps:
        test_action = test_step.get("action", "").lower()
        test_target = test_step.get("target", "").lower()
        test_name = test_step.get("name", "").lower()

        # Check for match
        action_match = action == test_action or action in test_action
        target_match = target in test_target or test_target in target

        desc_words = set(description.split())
        name_words = set(test_name.split())
        desc_overlap = len(desc_words & name_words) / max(len(desc_words), len(name_words), 1)

        if (action_match and target_match) or desc_overlap > 0.5:
            return test_step

    return None


def analyze_step_status(
    step: dict,
    video_match: Optional[dict],
    test_match: Optional[dict],
    exec_match: Optional[object] = None,
) -> tuple[DeviationStatus, float, str]:
    """
    Analyze the status of a step based on execution trace, video, and test evidence.

    Args:
        step: Planned step dictionary
        video_match: Matching video observation or None
        test_match: Matching test result or None
        exec_match: Matching execution entry from Hercules logs or None

    Returns:
        Tuple of (status, confidence, notes)
    """
    # Prioritize execution trace from Hercules logs (most reliable)
    if exec_match is not None:
        if exec_match.is_success:
            return (
                DeviationStatus.OBSERVED,
                0.98,
                f"Step completed: {exec_match.status}",
            )
        else:
            # Execution trace shows failure
            return (
                DeviationStatus.ALTERED,
                0.95,
                f"Step failed: {exec_match.details[:100] if exec_match.details else exec_match.status}",
            )

    video_found = video_match is not None
    test_found = test_match is not None
    test_passed = test_match.get("status") == "passed" if test_match else False

    # Both video and test evidence found
    if video_found and test_found:
        if test_passed:
            return (
                DeviationStatus.OBSERVED,
                0.95,
                "Step verified in video and test passed",
            )
        else:
            return (
                DeviationStatus.INCONSISTENT,
                0.8,
                f"Step visible in video but test failed: {test_match.get('failure_message', 'Unknown error')}",
            )

    # Only video evidence found
    if video_found and not test_found:
        confidence = video_match.get("confidence", 0.7)
        return (
            DeviationStatus.OBSERVED,
            confidence,
            f"Step observed in video at {video_match.get('timestamp', 0):.1f}s",
        )

    # Only test evidence found
    if not video_found and test_found:
        if test_passed:
            return (
                DeviationStatus.OBSERVED,
                0.6,
                "Step passed in test but not clearly visible in video",
            )
        else:
            return (
                DeviationStatus.ALTERED,
                0.7,
                f"Step failed in test: {test_match.get('failure_message', 'Unknown error')}",
            )

    # No evidence found
    return (
        DeviationStatus.MISSING,
        0.8,
        "Step not observed in video or test output",
    )


def node_deviation_engine(state: dict) -> dict:
    """
    LangGraph node function for deviation detection.

    Args:
        state: Current graph state

    Returns:
        Updated state with deviation analysis
    """
    planned_steps = state.get("planned_steps", [])
    video_observations = state.get("video_observations", [])
    test_validation = state.get("test_validation")
    config = state.get("config")

    timestamp_tolerance = 2.0
    if config:
        timestamp_tolerance = getattr(config, "timestamp_tolerance_seconds", 2.0)

    if not planned_steps:
        return {
            **state,
            "error": "No planned steps available for deviation analysis",
            "deviation_report": None,
        }

    # Get execution trace if available
    execution_trace = state.get("execution_trace", [])

    # Detect deviations
    deviation_report = detect_deviations(
        planned_steps,
        video_observations,
        test_validation,
        timestamp_tolerance,
        execution_trace,
    )

    logger.info(
        f"Deviation analysis complete: "
        f"{deviation_report.observed_steps}/{deviation_report.total_steps} observed, "
        f"accuracy={deviation_report.accuracy:.2%}"
    )

    # Convert to serializable format
    deviations_data = [
        {
            "step_number": d.step_number,
            "description": d.description,
            "action": d.action,
            "target": d.target,
            "status": d.status.value,
            "confidence": d.confidence,
            "timestamp": d.timestamp,
            "notes": d.notes,
            "evidence_path": d.evidence_path,
        }
        for d in deviation_report.deviations
    ]

    metrics = {
        "total_steps": deviation_report.total_steps,
        "observed_steps": deviation_report.observed_steps,
        "missing_steps": deviation_report.missing_steps,
        "altered_steps": deviation_report.altered_steps,
        "inconsistent_steps": deviation_report.inconsistent_steps,
        "accuracy": deviation_report.accuracy,
        "deviation_rate": deviation_report.deviation_rate,
        "consistency_score": deviation_report.consistency_score,
        "order_drift_detected": deviation_report.order_drift_detected,
    }

    return {
        **state,
        "deviation_report": deviation_report,
        "deviations": deviations_data,
        "deviation_metrics": metrics,
        "order_drift_details": deviation_report.order_drift_details,
    }
