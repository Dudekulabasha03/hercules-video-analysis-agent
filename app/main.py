"""Main entry point for the Hercules Video Analysis Agent."""

import argparse
import logging
import sys
from pathlib import Path

from app.config import AnalysisConfig, get_config
from app.graph import run_analysis

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ],
)

logger = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Hercules Video Deviation Analysis Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s --log planning.json --video video.mp4 --output results.xml
  %(prog)s --log planning.json --video recording.webm --output results.xml
  %(prog)s --log logs/agent_thoughts.json --video video1.mp4 video2.webm --output test_results.xml

Output:
  Reports are saved to the outputs/ directory by default:
  - deviation_report.json  (structured JSON report)
  - deviation_report.txt   (human-readable table)
  - deviation_report.md    (Markdown format)
  - evidence/              (frame snapshots)
        """,
    )

    parser.add_argument(
        "--log",
        "-l",
        required=True,
        type=str,
        help="Path to the planning log file (JSON or TXT)",
    )

    parser.add_argument(
        "--video",
        "-v",
        required=True,
        nargs="+",
        type=str,
        help="Path(s) to video recording file(s) (supports .mp4, .webm, .avi, .mov)",
    )

    parser.add_argument(
        "--output",
        "-o",
        required=True,
        type=str,
        help="Path to the test output file (XML or HTML)",
    )

    parser.add_argument(
        "--output-dir",
        "-d",
        type=str,
        default="outputs",
        help="Directory to save reports (default: outputs)",
    )

    parser.add_argument(
        "--frame-interval",
        type=float,
        default=1.0,
        help="Interval between frame extractions in seconds (default: 1.0)",
    )

    parser.add_argument(
        "--confidence-threshold",
        type=float,
        default=0.7,
        help="Minimum confidence threshold for detection (default: 0.7)",
    )

    parser.add_argument(
        "--no-evidence",
        action="store_true",
        help="Disable saving evidence frame snapshots",
    )

    parser.add_argument(
        "--verbose",
        "-V",
        action="store_true",
        help="Enable verbose logging",
    )

    return parser.parse_args()


def validate_inputs(args: argparse.Namespace) -> list[str]:
    """
    Validate input file paths.

    Args:
        args: Parsed command line arguments

    Returns:
        List of error messages (empty if all valid)
    """
    errors = []

    # Check planning log
    log_path = Path(args.log)
    if not log_path.exists():
        errors.append(f"Planning log not found: {log_path}")

    # Check video files
    for video_path in args.video:
        if not Path(video_path).exists():
            errors.append(f"Video file not found: {video_path}")

    # Check test output
    output_path = Path(args.output)
    if not output_path.exists():
        errors.append(f"Test output not found: {output_path}")

    return errors


def main() -> int:
    """
    Main entry point.

    Returns:
        Exit code (0 for success, 1 for error)
    """
    print("""
    ╔══════════════════════════════════════════════════════════════╗
    ║     Hercules Video Deviation Analysis Agent v1.0.0           ║
    ║     Comparing Plans, Videos, and Test Outputs                ║
    ╚══════════════════════════════════════════════════════════════╝
    """)

    # Parse arguments
    args = parse_args()

    # Set logging level
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Validate inputs
    errors = validate_inputs(args)
    if errors:
        logger.error("Input validation failed:")
        for error in errors:
            logger.error(f"  - {error}")
        return 1

    # Create configuration
    config = AnalysisConfig(
        frame_interval_seconds=args.frame_interval,
        confidence_threshold=args.confidence_threshold,
        save_evidence_frames=not args.no_evidence,
        evidence_output_dir=Path(args.output_dir) / "evidence",
    )

    logger.info("Configuration:")
    logger.info(f"  Frame interval: {config.frame_interval_seconds}s")
    logger.info(f"  Confidence threshold: {config.confidence_threshold}")
    logger.info(f"  Save evidence: {config.save_evidence_frames}")

    try:
        # Run the analysis
        result = run_analysis(
            planning_log_path=args.log,
            video_paths=args.video,
            test_output_path=args.output,
            output_dir=args.output_dir,
            config=config,
        )

        # Check for errors
        if result.get("error"):
            logger.error(f"Analysis completed with errors: {result['error']}")
            return 1

        # Print final message
        print("\n" + "=" * 60)
        print(result.get("final_message", "Analysis complete."))
        print("=" * 60)

        return 0

    except Exception as e:
        logger.exception(f"Analysis failed with exception: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
