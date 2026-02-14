"""Validate output node for parsing and analyzing test results."""

import logging
from pathlib import Path
from typing import Optional

from app.utils.xml_parser import (
    TestReport,
    extract_test_steps_from_output,
    parse_test_output,
)

logger = logging.getLogger(__name__)


def validate_test_output(output_path: Path) -> Optional[dict]:
    """
    Validate and parse test output file.

    Args:
        output_path: Path to the test output file (XML or HTML)

    Returns:
        Dictionary with validation results or None if parsing fails
    """
    if not output_path.exists():
        logger.error(f"Test output file not found: {output_path}")
        return None

    # Parse the test output
    test_report = parse_test_output(output_path)

    if test_report is None:
        logger.error(f"Failed to parse test output: {output_path}")
        return None

    # Extract steps from the report
    test_steps = extract_test_steps_from_output(test_report)

    # Build validation result
    result = {
        "source_file": str(output_path),
        "overall_status": test_report.overall_status,
        "total_tests": test_report.total_tests,
        "passed_tests": test_report.passed_tests,
        "failed_tests": test_report.total_failures,
        "error_tests": test_report.total_errors,
        "skipped_tests": test_report.total_skipped,
        "total_time": test_report.total_time,
        "test_steps": test_steps,
        "suites": [],
    }

    # Add suite information
    for suite in test_report.test_suites:
        suite_info = {
            "name": suite.name,
            "tests": suite.tests,
            "failures": suite.failures,
            "errors": suite.errors,
            "skipped": suite.skipped,
            "time": suite.time,
            "test_cases": [
                {
                    "name": tc.name,
                    "status": tc.status,
                    "time": tc.time,
                    "failure_message": tc.failure_message,
                    "error_message": tc.error_message,
                }
                for tc in suite.test_cases
            ],
        }
        result["suites"].append(suite_info)

    return result


def compare_test_output_with_plan(
    test_result: dict,
    planned_steps: list[dict],
) -> dict:
    """
    Compare test output results with planned steps.

    Args:
        test_result: Parsed test output result
        planned_steps: List of planned steps from planning log

    Returns:
        Comparison result with alignment information
    """
    comparison = {
        "aligned_steps": [],
        "mismatched_steps": [],
        "extra_test_steps": [],
        "missing_test_steps": [],
    }

    test_steps = test_result.get("test_steps", [])

    # Track which test steps have been matched
    matched_test_indices = set()

    # Try to align planned steps with test steps
    for planned_step in planned_steps:
        best_match = None
        best_match_idx = -1
        best_score = 0.0

        for idx, test_step in enumerate(test_steps):
            if idx in matched_test_indices:
                continue

            score = compute_step_similarity(planned_step, test_step)

            if score > best_score and score > 0.3:
                best_score = score
                best_match = test_step
                best_match_idx = idx

        if best_match:
            matched_test_indices.add(best_match_idx)

            alignment = {
                "planned_step": planned_step,
                "test_step": best_match,
                "similarity_score": best_score,
                "status_match": best_match.get("status") == "passed",
            }

            if best_score > 0.7 and alignment["status_match"]:
                comparison["aligned_steps"].append(alignment)
            else:
                comparison["mismatched_steps"].append(alignment)
        else:
            comparison["missing_test_steps"].append(planned_step)

    # Find extra test steps not matched to any planned step
    for idx, test_step in enumerate(test_steps):
        if idx not in matched_test_indices:
            comparison["extra_test_steps"].append(test_step)

    return comparison


def compute_step_similarity(planned_step: dict, test_step: dict) -> float:
    """
    Compute similarity between a planned step and a test step.

    Args:
        planned_step: Planned step dictionary
        test_step: Test step dictionary

    Returns:
        Similarity score between 0 and 1
    """
    score = 0.0
    factors = 0

    # Compare actions
    planned_action = planned_step.get("action", "").lower()
    test_action = test_step.get("action", "").lower()

    if planned_action and test_action:
        factors += 1
        if planned_action == test_action:
            score += 1.0
        elif planned_action in test_action or test_action in planned_action:
            score += 0.5

    # Compare targets
    planned_target = planned_step.get("target", "").lower()
    test_target = test_step.get("target", "").lower()

    if planned_target and test_target:
        factors += 1
        if planned_target == test_target:
            score += 1.0
        elif planned_target in test_target or test_target in planned_target:
            score += 0.5
        else:
            # Word overlap
            planned_words = set(planned_target.split())
            test_words = set(test_target.split())
            overlap = len(planned_words & test_words)
            if overlap > 0:
                score += 0.3 * (overlap / max(len(planned_words), len(test_words)))

    # Compare descriptions
    planned_desc = planned_step.get("description", "").lower()
    test_name = test_step.get("name", "").lower()

    if planned_desc and test_name:
        factors += 1
        if planned_desc == test_name:
            score += 1.0
        elif planned_desc in test_name or test_name in planned_desc:
            score += 0.6
        else:
            # Word overlap
            planned_words = set(planned_desc.split())
            test_words = set(test_name.split())
            overlap = len(planned_words & test_words)
            if overlap > 0:
                score += 0.4 * (overlap / max(len(planned_words), len(test_words)))

    return score / factors if factors > 0 else 0.0


def node_validate_output(state: dict) -> dict:
    """
    LangGraph node function for validating test output.

    Args:
        state: Current graph state

    Returns:
        Updated state with validation results
    """
    output_path = Path(state.get("test_output_path", ""))

    if not output_path.exists():
        return {
            **state,
            "error": f"Test output not found: {output_path}",
            "test_validation": None,
        }

    # Validate and parse test output
    validation_result = validate_test_output(output_path)

    if validation_result is None:
        return {
            **state,
            "error": "Failed to validate test output",
            "test_validation": None,
        }

    logger.info(
        f"Test output validation: {validation_result['passed_tests']}/{validation_result['total_tests']} passed"
    )

    # Compare with planned steps if available
    planned_steps = state.get("planned_steps", [])
    comparison = None

    if planned_steps:
        comparison = compare_test_output_with_plan(validation_result, planned_steps)
        logger.info(
            f"Plan comparison: {len(comparison['aligned_steps'])} aligned, "
            f"{len(comparison['mismatched_steps'])} mismatched"
        )

    return {
        **state,
        "test_validation": validation_result,
        "test_plan_comparison": comparison,
        "overall_test_status": validation_result["overall_status"],
    }
