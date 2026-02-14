"""Report generator node for producing deviation reports."""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


def generate_json_report(state: dict, output_path: Path) -> Path:
    """
    Generate a JSON deviation report.

    Args:
        state: Analysis state dictionary
        output_path: Path to save the report

    Returns:
        Path to the generated report
    """
    report = {
        "metadata": {
            "generated_at": datetime.now().isoformat(),
            "agent_version": "1.0.0",
            "planning_log": state.get("planning_log_path", ""),
            "video_files": state.get("video_paths", []),
            "test_output": state.get("test_output_path", ""),
        },
        "summary": {
            "total_steps": state.get("deviation_metrics", {}).get("total_steps", 0),
            "observed_steps": state.get("deviation_metrics", {}).get("observed_steps", 0),
            "missing_steps": state.get("deviation_metrics", {}).get("missing_steps", 0),
            "altered_steps": state.get("deviation_metrics", {}).get("altered_steps", 0),
            "inconsistent_steps": state.get("deviation_metrics", {}).get("inconsistent_steps", 0),
            "accuracy": state.get("deviation_metrics", {}).get("accuracy", 0),
            "deviation_rate": state.get("deviation_metrics", {}).get("deviation_rate", 0),
            "consistency_score": state.get("deviation_metrics", {}).get("consistency_score", 0),
            "order_drift_detected": state.get("deviation_metrics", {}).get("order_drift_detected", False),
            "overall_result": determine_overall_result(state),
        },
        "deviations": state.get("deviations", []),
        "test_results": {
            "overall_status": state.get("overall_test_status", "unknown"),
            "passed": state.get("test_validation", {}).get("passed_tests", 0) if state.get("test_validation") else 0,
            "failed": state.get("test_validation", {}).get("failed_tests", 0) if state.get("test_validation") else 0,
            "total": state.get("test_validation", {}).get("total_tests", 0) if state.get("test_validation") else 0,
        },
        "video_analysis": {
            "total_duration": state.get("total_video_duration", 0),
            "observations_count": len(state.get("video_observations", [])),
        },
        "order_drift": state.get("order_drift_details", []),
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, default=str)

    logger.info(f"JSON report saved to: {output_path}")
    return output_path


def generate_table_report(state: dict) -> str:
    """
    Generate a human-readable table report.

    Args:
        state: Analysis state dictionary

    Returns:
        Formatted table string
    """
    deviations = state.get("deviations", [])
    metrics = state.get("deviation_metrics", {})

    lines = []

    # Header
    lines.append("=" * 80)
    lines.append("HERCULES VIDEO DEVIATION ANALYSIS REPORT")
    lines.append("=" * 80)
    lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("")

    # Summary
    lines.append("-" * 80)
    lines.append("SUMMARY")
    lines.append("-" * 80)
    lines.append(f"Total Steps:        {metrics.get('total_steps', 0)}")
    lines.append(f"Observed:           {metrics.get('observed_steps', 0)}")
    lines.append(f"Missing:            {metrics.get('missing_steps', 0)}")
    lines.append(f"Altered:            {metrics.get('altered_steps', 0)}")
    lines.append(f"Inconsistent:       {metrics.get('inconsistent_steps', 0)}")
    lines.append("")
    lines.append(f"Accuracy:           {metrics.get('accuracy', 0):.1%}")
    lines.append(f"Deviation Rate:     {metrics.get('deviation_rate', 0):.1%}")
    lines.append(f"Consistency Score:  {metrics.get('consistency_score', 0):.1%}")
    lines.append("")

    if metrics.get("order_drift_detected"):
        lines.append("⚠️  ORDER DRIFT DETECTED - Steps executed out of expected order")
    lines.append("")

    # Deviation Table
    lines.append("-" * 80)
    lines.append("STEP DEVIATIONS")
    lines.append("-" * 80)
    lines.append("")

    # Table header
    lines.append(f"{'Step':<6} {'Description':<35} {'Status':<12} {'Confidence':<10} {'Notes'}")
    lines.append("-" * 100)

    for d in deviations:
        status_icon = get_status_icon(d.get("status", "unknown"))
        description = d.get("description", "")[:33]
        confidence = f"{d.get('confidence', 0):.0%}"

        notes = d.get("notes", "")[:30]
        if d.get("timestamp") is not None:
            notes = f"@{d['timestamp']:.1f}s " + notes

        lines.append(
            f"{d.get('step_number', 0):<6} {description:<35} {status_icon:<12} {confidence:<10} {notes}"
        )

    lines.append("")

    # Overall Result
    lines.append("-" * 80)
    overall = determine_overall_result(state)
    if overall == "no_deviations":
        lines.append("✅ RESULT: No deviations detected.")
    else:
        lines.append(f"❌ RESULT: {metrics.get('missing_steps', 0) + metrics.get('altered_steps', 0)} deviation(s) detected.")
    lines.append("-" * 80)

    return "\n".join(lines)


def get_status_icon(status: str) -> str:
    """Get display icon for a status."""
    icons = {
        "observed": "✅ Observed",
        "missing": "❌ Missing",
        "altered": "⚠️ Altered",
        "inconsistent": "🔄 Inconsist",
        "unknown": "❓ Unknown",
    }
    return icons.get(status, f"❓ {status}")


def determine_overall_result(state: dict) -> str:
    """Determine the overall result of the analysis."""
    metrics = state.get("deviation_metrics", {})

    missing = metrics.get("missing_steps", 0)
    altered = metrics.get("altered_steps", 0)
    inconsistent = metrics.get("inconsistent_steps", 0)

    if missing + altered + inconsistent == 0:
        return "no_deviations"
    else:
        return "deviations_detected"


def generate_markdown_report(state: dict) -> str:
    """
    Generate a Markdown deviation report.

    Args:
        state: Analysis state dictionary

    Returns:
        Markdown formatted string
    """
    deviations = state.get("deviations", [])
    metrics = state.get("deviation_metrics", {})

    lines = []

    # Title
    lines.append("# Hercules Video Deviation Analysis Report")
    lines.append("")
    lines.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("")

    # Summary
    lines.append("## Summary")
    lines.append("")
    lines.append(f"| Metric | Value |")
    lines.append("|--------|-------|")
    lines.append(f"| Total Steps | {metrics.get('total_steps', 0)} |")
    lines.append(f"| Observed | {metrics.get('observed_steps', 0)} |")
    lines.append(f"| Missing | {metrics.get('missing_steps', 0)} |")
    lines.append(f"| Altered | {metrics.get('altered_steps', 0)} |")
    lines.append(f"| Inconsistent | {metrics.get('inconsistent_steps', 0)} |")
    lines.append(f"| Accuracy | {metrics.get('accuracy', 0):.1%} |")
    lines.append(f"| Deviation Rate | {metrics.get('deviation_rate', 0):.1%} |")
    lines.append(f"| Consistency Score | {metrics.get('consistency_score', 0):.1%} |")
    lines.append("")

    if metrics.get("order_drift_detected"):
        lines.append("> ⚠️ **Warning:** Order drift detected - steps executed out of expected order")
        lines.append("")

    # Deviations Table
    lines.append("## Step Analysis")
    lines.append("")
    lines.append("| Step | Description | Result | Notes |")
    lines.append("|------|-------------|--------|-------|")

    for d in deviations:
        step_num = d.get("step_number", 0)
        desc = d.get("description", "")[:40].replace("|", "\\|")
        status = d.get("status", "unknown")

        if status == "observed":
            result = "✅ Observed"
        elif status == "missing":
            result = "❌ Missing"
        elif status == "altered":
            result = "⚠️ Altered"
        else:
            result = f"❓ {status}"

        notes = d.get("notes", "")[:40].replace("|", "\\|")

        lines.append(f"| {step_num} | {desc} | {result} | {notes} |")

    lines.append("")

    # Conclusion
    lines.append("## Conclusion")
    lines.append("")

    overall = determine_overall_result(state)
    if overall == "no_deviations":
        lines.append("**✅ No deviations detected.** The test execution matches the planned steps.")
    else:
        total_deviations = (
            metrics.get("missing_steps", 0) +
            metrics.get("altered_steps", 0) +
            metrics.get("inconsistent_steps", 0)
        )
        lines.append(f"**❌ {total_deviations} deviation(s) detected.** Review the step analysis above for details.")

    return "\n".join(lines)


def node_report_generator(state: dict) -> dict:
    """
    LangGraph node function for report generation.

    Args:
        state: Current graph state

    Returns:
        Updated state with generated reports
    """
    output_dir = Path(state.get("output_dir", "outputs"))
    output_dir.mkdir(parents=True, exist_ok=True)

    # Generate JSON report
    json_path = output_dir / "deviation_report.json"
    generate_json_report(state, json_path)

    # Generate table report
    table_report = generate_table_report(state)

    # Save table report to file
    table_path = output_dir / "deviation_report.txt"
    with open(table_path, "w", encoding="utf-8") as f:
        f.write(table_report)

    # Generate markdown report
    markdown_report = generate_markdown_report(state)
    md_path = output_dir / "deviation_report.md"
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(markdown_report)

    # Determine final message
    overall = determine_overall_result(state)
    if overall == "no_deviations":
        final_message = "✅ No deviations detected."
    else:
        metrics = state.get("deviation_metrics", {})
        total_deviations = (
            metrics.get("missing_steps", 0) +
            metrics.get("altered_steps", 0)
        )
        final_message = f"❌ {total_deviations} deviation(s) detected. See report for details."

    # Print summary to console
    print("\n" + "=" * 60)
    print(table_report)
    print("=" * 60)
    print(f"\nReports saved to:")
    print(f"  - JSON: {json_path}")
    print(f"  - Text: {table_path}")
    print(f"  - Markdown: {md_path}")

    return {
        **state,
        "report_json_path": str(json_path),
        "report_table_path": str(table_path),
        "report_markdown_path": str(md_path),
        "table_report": table_report,
        "final_message": final_message,
        "analysis_complete": True,
    }
