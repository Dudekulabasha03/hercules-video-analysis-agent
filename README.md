# Hercules Video Deviation Analysis Agent

An AI-powered analysis agent that validates whether a Hercules test run was executed as planned by comparing the agent's planning log, video evidence, and final test output.

## Overview

This agent detects deviations where planned steps were skipped, altered, or not visibly executed in the video recordings. It produces comprehensive deviation reports with confidence scores and evidence frame snapshots.

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    HERCULES VIDEO ANALYSIS AGENT                 │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐  │
│  │  Parse   │───▶│ Analyze  │───▶│ Validate │───▶│Deviation │  │
│  │   Log    │    │  Video   │    │  Output  │    │  Engine  │  │
│  └──────────┘    └──────────┘    └──────────┘    └──────────┘  │
│       │               │               │               │          │
│       ▼               ▼               ▼               ▼          │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐  │
│  │ Planned  │    │  Video   │    │   Test   │    │Deviation │  │
│  │  Steps   │    │Observat- │    │ Results  │    │  Report  │  │
│  │          │    │  ions    │    │          │    │          │  │
│  └──────────┘    └──────────┘    └──────────┘    └──────────┘  │
│                                                                  │
│                         ┌──────────┐                            │
│                         │  Report  │                            │
│                         │Generator │                            │
│                         └──────────┘                            │
│                              │                                   │
│                              ▼                                   │
│                    ┌─────────────────┐                          │
│                    │ JSON | TXT | MD │                          │
│                    │    Reports      │                          │
│                    └─────────────────┘                          │
└─────────────────────────────────────────────────────────────────┘
```

## Features

- **Multi-format Log Parsing**: Supports JSON (agent_inner_thoughts.json) and Gherkin text formats
- **Video Analysis**: Frame extraction, OCR text detection, UI change detection
- **Deviation Detection**: Identifies observed, missing, altered, and inconsistent steps
- **Order Drift Detection**: Flags when steps execute out of expected order
- **Evidence Collection**: Saves frame snapshots as proof
- **Confidence Scoring**: Each deviation includes a confidence score (0-1)
- **Multiple Report Formats**: JSON, human-readable text, and Markdown

## Installation

### Prerequisites

- Python 3.10+
- Tesseract OCR installed on your system
- FFmpeg (for video processing)

### Install Dependencies

```bash
# Clone the repository
git clone https://github.com/Dudekulabasha03/hercules-video-analysis-agent.git
cd hercules-video-analysis-agent

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Install Tesseract OCR

**Windows:**
```powershell
# Using Chocolatey
choco install tesseract

# Or download from: https://github.com/UB-Mannheim/tesseract/wiki
```

**macOS:**
```bash
brew install tesseract
```

**Linux:**
```bash
sudo apt-get install tesseract-ocr
```

## How to Run

### Basic Usage

```bash
python -m app.main \
    --log sample_inputs/planning_log.txt \
    --video sample_inputs/run_video.webm \
    --output sample_inputs/final_output.xml
```

### With Multiple Videos

```bash
python -m app.main \
    --log path/to/planning_log.json \
    --video video1.mp4 video2.mp4 video3.mp4 \
    --output path/to/test_results.xml \
    --output-dir my_reports
```

### CLI Options

| Option | Short | Description | Default |
|--------|-------|-------------|---------|
| `--log` | `-l` | Path to planning log file (required) | - |
| `--video` | `-v` | Path(s) to video file(s) - supports .mp4, .webm, .avi, .mov (required) | - |
| `--output` | `-o` | Path to test output file (required) | - |
| `--output-dir` | `-d` | Directory for reports | `outputs` |
| `--frame-interval` | - | Frame extraction interval (seconds) | `1.0` |
| `--confidence-threshold` | - | Minimum confidence threshold | `0.7` |
| `--no-evidence` | - | Disable evidence frame saving | `false` |
| `--verbose` | `-V` | Enable verbose logging | `false` |

### Using Docker

```bash
# Build the image
docker build -t hercules-analyzer .

# Run analysis
docker run -v $(pwd)/inputs:/app/inputs -v $(pwd)/outputs:/app/outputs \
    hercules-analyzer \
    --log /app/inputs/planning_log.json \
    --video /app/inputs/video.mp4 \
    --output /app/inputs/test_results.xml
```

## Design Decisions

1. **LangGraph Orchestration**: Modular node-based architecture for clear separation of concerns and easy extensibility.

2. **Frame-based Analysis**: Extract frames at configurable intervals rather than real-time to balance accuracy and performance.

3. **Multi-source Verification**: Cross-reference video observations with test output for higher confidence scores.

4. **Conservative Matching**: Use fuzzy matching with configurable thresholds to handle variations in step descriptions.

5. **Evidence Preservation**: Save frame snapshots at detection points for manual review.

## Limitations

- **OCR Accuracy**: Text detection depends on video quality and UI contrast
- **No Audio Analysis**: Currently only analyzes visual content
- **Action Detection**: Relies on visual changes; subtle interactions may be missed
- **Password Fields**: Cannot verify masked input content
- **Complex Animations**: Fast animations may not be captured at default frame intervals

## Future Improvements

- [ ] LLM-enhanced action classification using GPT-4 Vision
- [ ] Real-time video streaming analysis
- [ ] Audio transcript integration
- [ ] Browser automation replay for verification
- [ ] Custom detector plugins
- [ ] Dashboard UI for interactive review
- [ ] CI/CD integration examples

## Project Structure

```
hercules-video-analysis-agent/
├── app/
│   ├── __init__.py
│   ├── main.py              # CLI entry point
│   ├── graph.py             # LangGraph workflow
│   ├── config.py            # Configuration management
│   ├── nodes/
│   │   ├── parse_log.py     # Planning log parser
│   │   ├── analyze_video.py # Video frame analysis
│   │   ├── validate_output.py # Test output validation
│   │   ├── deviation_engine.py # Deviation detection
│   │   └── report_generator.py # Report generation
│   └── utils/
│       ├── ocr_utils.py     # OCR utilities
│       ├── video_utils.py   # Video processing
│       └── xml_parser.py    # JUnit XML parsing
├── sample_inputs/           # Example input files
├── outputs/                 # Generated reports
│   └── evidence/           # Frame snapshots
├── requirements.txt
├── Dockerfile
└── README.md
```


## References

- [Hercules GitHub](https://github.com/test-zeus-ai/testzeus-hercules)
- [LangGraph Documentation](https://langchain-ai.github.io/langgraph/)
- [Tesseract OCR](https://github.com/tesseract-ocr/tesseract)
