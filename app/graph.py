"""LangGraph orchestration for the Hercules Video Analysis Agent."""

import logging
from typing import Any, TypedDict

from langgraph.graph import END, StateGraph

from app.nodes import (
    node_analyze_video,
    node_deviation_engine,
    node_parse_log,
    node_report_generator,
    node_validate_output,
)

logger = logging.getLogger(__name__)


class AnalysisState(TypedDict, total=False):
    """State schema for the analysis workflow."""

    # Input paths
    planning_log_path: str
    video_paths: list[str]
    test_output_path: str
    output_dir: str

    # Configuration
    config: Any

    # Parse Log outputs
    planning_log: Any
    planned_steps: list[dict]
    total_planned_steps: int
    execution_trace: list  # Execution status from Hercules logs

    # Video Analysis outputs
    video_analysis: Any
    video_observations: list[dict]
    video_timeline: list[dict]
    total_video_duration: float

    # Validate Output outputs
    test_validation: dict
    test_plan_comparison: dict
    overall_test_status: str

    # Deviation Engine outputs
    deviation_report: Any
    deviations: list[dict]
    deviation_metrics: dict
    order_drift_details: list[dict]

    # Report Generator outputs
    report_json_path: str
    report_table_path: str
    report_markdown_path: str
    table_report: str
    final_message: str
    analysis_complete: bool

    # Error handling
    error: str


def should_continue(state: AnalysisState) -> str:
    """
    Determine if the workflow should continue or end due to error.

    Args:
        state: Current workflow state

    Returns:
        Next node name or END
    """
    if state.get("error"):
        logger.error(f"Workflow error: {state['error']}")
        return "report_generator"  # Generate report even with errors
    return "continue"


def create_analysis_graph() -> StateGraph:
    """
    Create the LangGraph workflow for video analysis.

    The workflow follows this structure:
    Start → Parse Log → Analyze Video → Validate Output → Deviation Engine → Report Generator → End

    Returns:
        Compiled StateGraph
    """
    # Initialize the graph with the state schema
    workflow = StateGraph(AnalysisState)

    # Add nodes
    workflow.add_node("parse_log", node_parse_log)
    workflow.add_node("analyze_video", node_analyze_video)
    workflow.add_node("validate_output", node_validate_output)
    workflow.add_node("deviation_engine", node_deviation_engine)
    workflow.add_node("report_generator", node_report_generator)

    # Define the workflow edges
    workflow.set_entry_point("parse_log")

    # Sequential flow with error checking
    workflow.add_conditional_edges(
        "parse_log",
        lambda state: "analyze_video" if not state.get("error") else "report_generator",
        {
            "analyze_video": "analyze_video",
            "report_generator": "report_generator",
        },
    )

    workflow.add_conditional_edges(
        "analyze_video",
        lambda state: "validate_output" if not state.get("error") else "report_generator",
        {
            "validate_output": "validate_output",
            "report_generator": "report_generator",
        },
    )

    workflow.add_conditional_edges(
        "validate_output",
        lambda state: "deviation_engine" if not state.get("error") else "report_generator",
        {
            "deviation_engine": "deviation_engine",
            "report_generator": "report_generator",
        },
    )

    workflow.add_edge("deviation_engine", "report_generator")
    workflow.add_edge("report_generator", END)

    return workflow.compile()


def run_analysis(
    planning_log_path: str,
    video_paths: list[str],
    test_output_path: str,
    output_dir: str = "outputs",
    config: Any = None,
) -> dict:
    """
    Run the complete analysis workflow.

    Args:
        planning_log_path: Path to the planning log file
        video_paths: List of paths to video files
        test_output_path: Path to the test output file
        output_dir: Directory to save output reports
        config: Optional AnalysisConfig object

    Returns:
        Final workflow state with analysis results
    """
    # Create the workflow graph
    graph = create_analysis_graph()

    # Prepare initial state
    initial_state: AnalysisState = {
        "planning_log_path": planning_log_path,
        "video_paths": video_paths,
        "test_output_path": test_output_path,
        "output_dir": output_dir,
        "config": config,
    }

    logger.info("Starting Hercules Video Analysis workflow...")
    logger.info(f"  Planning log: {planning_log_path}")
    logger.info(f"  Videos: {video_paths}")
    logger.info(f"  Test output: {test_output_path}")

    # Run the workflow
    final_state = graph.invoke(initial_state)

    logger.info("Analysis workflow completed.")

    return final_state


def run_analysis_async(
    planning_log_path: str,
    video_paths: list[str],
    test_output_path: str,
    output_dir: str = "outputs",
    config: Any = None,
):
    """
    Run the analysis workflow with streaming updates.

    Args:
        planning_log_path: Path to the planning log file
        video_paths: List of paths to video files
        test_output_path: Path to the test output file
        output_dir: Directory to save output reports
        config: Optional AnalysisConfig object

    Yields:
        State updates as the workflow progresses
    """
    # Create the workflow graph
    graph = create_analysis_graph()

    # Prepare initial state
    initial_state: AnalysisState = {
        "planning_log_path": planning_log_path,
        "video_paths": video_paths,
        "test_output_path": test_output_path,
        "output_dir": output_dir,
        "config": config,
    }

    logger.info("Starting Hercules Video Analysis workflow (streaming)...")

    # Stream the workflow execution
    for state_update in graph.stream(initial_state):
        yield state_update

    logger.info("Analysis workflow completed.")
