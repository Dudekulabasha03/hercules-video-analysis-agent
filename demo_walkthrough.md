# Demo Walkthrough

This document explains the approach and demonstrates a live run of the Hercules Video Deviation Analysis Agent.

## Approach Overview

### 1. Input Ingestion

The agent accepts three types of inputs:

1. **Planning Log**: The agent's internal thoughts/steps (JSON or Gherkin text)
2. **Video Recording(s)**: Screen recordings of the test execution
3. **Test Output**: JUnit XML or HTML test results

### 2. Processing Pipeline

```
Input Files → Parse Log → Analyze Video → Validate Output → Detect Deviations → Generate Report
```

#### Step 1: Parse Planning Log
- Extract step-by-step actions from the log
- Identify action verbs (click, enter, navigate, verify)
- Parse targets (buttons, fields, pages)
- Build ordered step list

#### Step 2: Analyze Video
- Extract frames at regular intervals (default: 1 second)
- Apply OCR to detect text in each frame
- Compute frame differences to detect visual changes
- Identify action types based on change patterns:
  - Major change (>30%) = Navigation
  - Moderate change + new text = Text entry
  - Small change = Button click
- Build timeline of observations

#### Step 3: Validate Test Output
- Parse JUnit XML or HTML report
- Extract test case names and statuses
- Match test cases to planned steps
- Record pass/fail status

#### Step 4: Deviation Engine
- For each planned step:
  - Search video observations for matching action
  - Search test results for matching case
  - Determine status: observed, missing, altered, inconsistent
  - Calculate confidence score
  - Check for order drift

#### Step 5: Report Generation
- Generate JSON report with full details
- Generate human-readable table
- Generate Markdown report
- Save evidence frame snapshots

### 3. Step Comparison Logic

```
Planned Step → Find Video Match → Find Test Match → Determine Status
     ↓              ↓                  ↓                 ↓
  "Click      Check if video     Check if test    OBSERVED (both found)
   Login"     shows click at     passed for       MISSING (neither found)
              timestamp X        this step        ALTERED (test failed)
                                                  INCONSISTENT (conflict)
```

## Live Demo

### Setup

```bash
# Activate virtual environment
source venv/bin/activate  # or venv\Scripts\activate on Windows

# Verify installation
python -m app.main --help
```

### Run with Sample Inputs

```bash
python -m app.main \
    --log sample_inputs/planning_log.txt \
    --video sample_inputs/run_video.mp4 \
    --output sample_inputs/final_output.xml \
    --verbose
```