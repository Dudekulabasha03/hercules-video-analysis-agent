"""Parse planning log node for extracting test steps."""

import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)


@dataclass
class PlannedStep:
    """Represents a single planned step from the agent log."""

    step_number: int
    description: str
    action: str
    target: str
    expected_outcome: Optional[str] = None
    raw_content: Optional[str] = None
    metadata: dict = field(default_factory=dict)


@dataclass
class ExecutionEntry:
    """Represents execution status of a step from Hercules logs."""
    
    step_summary: str
    status: str  # COMPLETED_SUCCESSFULLY, VERIFICATION_FAILED, etc.
    details: str
    is_success: bool


@dataclass
class PlanningLog:
    """Parsed planning log containing all planned steps."""

    steps: list[PlannedStep]
    raw_log: Any
    source_file: str
    total_steps: int
    execution_trace: list[ExecutionEntry] = field(default_factory=list)

    @property
    def step_descriptions(self) -> list[str]:
        """Get list of step descriptions."""
        return [step.description for step in self.steps]


def parse_planning_log(log_path: Path) -> Optional[PlanningLog]:
    """
    Parse a Hercules planning log file.

    Supports multiple log formats:
    - JSON (agent_inner_thoughts.json, chat_messages.json)
    - Plain text logs

    Args:
        log_path: Path to the planning log file

    Returns:
        PlanningLog object or None if parsing fails
    """
    try:
        suffix = log_path.suffix.lower()

        if suffix == ".json":
            return parse_json_log(log_path)
        elif suffix in [".txt", ".log"]:
            return parse_text_log(log_path)
        else:
            # Try JSON first, then text
            try:
                return parse_json_log(log_path)
            except json.JSONDecodeError:
                return parse_text_log(log_path)

    except Exception as e:
        logger.error(f"Failed to parse planning log: {e}")
        return None


def parse_json_log(log_path: Path) -> Optional[PlanningLog]:
    """
    Parse a JSON format planning log.

    Args:
        log_path: Path to the JSON log file

    Returns:
        PlanningLog object
    """
    with open(log_path, "r", encoding="utf-8") as f:
        log_data = json.load(f)

    steps = []
    seen_steps = set()  # Track unique steps to avoid duplicates
    execution_trace = []  # Track execution status from user messages

    # Handle different JSON structures from Hercules
    if isinstance(log_data, dict):
        # Hercules agent_inner_logs.json format - look for planner_agent
        for agent_name, messages in log_data.items():
            if isinstance(messages, list):
                for message in messages:
                    # Extract execution status from user messages
                    if message.get("role") == "user" and message.get("name") == "user":
                        content = message.get("content", "")
                        if isinstance(content, str):
                            exec_entry = extract_execution_status(content)
                            if exec_entry:
                                execution_trace.append(exec_entry)
                    
                    # Extract plan from planner_agent messages
                    if message.get("name") == "planner_agent" or message.get("role") == "assistant":
                        content = message.get("content", {})
                        if isinstance(content, dict) and "plan" in content:
                            extracted_steps = extract_from_structured_content(content, 0)
                            # Only add if we haven't seen these steps before
                            for step in extracted_steps:
                                step_key = (step.step_number, step.description[:50])
                                if step_key not in seen_steps:
                                    seen_steps.add(step_key)
                                    steps.append(step)
                            # Found the plan, don't break - continue to get execution trace

    elif isinstance(log_data, list):
        # Direct list of messages
        for message in log_data:
            extracted_steps = extract_steps_from_message(message, len(steps))
            for step in extracted_steps:
                steps.append(step)

    # Sort steps by step number
    steps.sort(key=lambda x: x.step_number)

    return PlanningLog(
        steps=steps,
        raw_log=log_data,
        source_file=str(log_path),
        total_steps=len(steps),
        execution_trace=execution_trace,
    )


def parse_text_log(log_path: Path) -> Optional[PlanningLog]:
    """
    Parse a plain text planning log.

    Args:
        log_path: Path to the text log file

    Returns:
        PlanningLog object
    """
    with open(log_path, "r", encoding="utf-8") as f:
        content = f.read()

    steps = []
    lines = content.split("\n")

    # Look for step patterns
    step_patterns = [
        r"Step\s+(\d+):\s*(.+)",
        r"(\d+)\.\s*(.+)",
        r"(?:Given|When|Then|And)\s+(.+)",
        r"Action:\s*(.+)",
        r"Click\s+(?:on\s+)?(.+)",
        r"Enter\s+(.+)",
        r"Navigate\s+to\s+(.+)",
        r"Verify\s+(.+)",
    ]

    step_number = 0
    for line in lines:
        line = line.strip()
        if not line:
            continue

        for pattern in step_patterns:
            match = re.match(pattern, line, re.IGNORECASE)
            if match:
                step_number += 1
                description = match.group(2) if len(match.groups()) > 1 else match.group(1)

                action, target = extract_action_and_target(description)

                steps.append(PlannedStep(
                    step_number=step_number,
                    description=description.strip(),
                    action=action,
                    target=target,
                    raw_content=line,
                ))
                break

    return PlanningLog(
        steps=steps,
        raw_log=content,
        source_file=str(log_path),
        total_steps=len(steps),
    )


def extract_execution_status(content: str) -> Optional[ExecutionEntry]:
    """
    Extract execution status from Hercules user message content.
    
    Args:
        content: User message content string
        
    Returns:
        ExecutionEntry if status found, None otherwise
    """
    if "previous_step_status:" not in content:
        return None
    
    # Extract status
    status_match = re.search(r"previous_step_status:\s*(\S+)", content)
    status = status_match.group(1) if status_match else "UNKNOWN"
    
    # Extract step summary
    step_match = re.search(r"previous_step:\s*(.+?)(?=\nprevious_step_status|$)", content, re.DOTALL)
    step_summary = step_match.group(1).strip() if step_match else ""
    
    # Extract verification status
    verify_status_match = re.search(r"Verification_Status:\s*(\S+)", content)
    verify_status = verify_status_match.group(1) if verify_status_match else ""
    
    # Extract verification details
    verify_match = re.search(r"Verification_Details:\s*(.+?)(?=\n[A-Z_]+:|$)", content, re.DOTALL)
    details = verify_match.group(1).strip() if verify_match else ""
    
    # Check both previous_step_status and Verification_Status
    # A step is successful if previous step completed AND verification passed
    is_success = (
        status in ["COMPLETED_SUCCESSFULLY"] and 
        "FAILED" not in verify_status.upper()
    )
    
    return ExecutionEntry(
        step_summary=step_summary,
        status=status if "FAILED" not in verify_status.upper() else f"{status} (Verification: {verify_status})",
        details=details,
        is_success=is_success,
    )


def extract_steps_from_message(message: dict, current_step: int) -> list[PlannedStep]:
    """
    Extract planned steps from a single message.

    Args:
        message: Message dict from the log
        current_step: Current step counter

    Returns:
        List of PlannedStep objects
    """
    steps = []

    content = message.get("content", "")
    if isinstance(content, dict):
        # Structured content
        steps.extend(extract_from_structured_content(content, current_step))
    elif isinstance(content, str):
        # String content - parse for steps
        steps.extend(extract_from_string_content(content, current_step))

    return steps


def extract_from_structured_content(content: dict, current_step: int) -> list[PlannedStep]:
    """
    Extract steps from structured JSON content.

    Args:
        content: Structured content dict
        current_step: Current step counter

    Returns:
        List of PlannedStep objects
    """
    steps = []

    # Handle Hercules format: "plan" field contains numbered steps as a string
    if "plan" in content and isinstance(content["plan"], str):
        plan_text = content["plan"]
        # Parse numbered steps like "1. Navigate to... \n2. Validate..."
        numbered_pattern = r"(\d+)\.\s*([^\n]+)"
        matches = re.findall(numbered_pattern, plan_text)
        for num, description in matches:
            description = description.strip()
            if description:
                action, target = extract_action_and_target(description)
                steps.append(PlannedStep(
                    step_number=int(num),
                    description=description,
                    action=action,
                    target=target,
                    raw_content=description,
                ))
        if steps:
            return steps  # Return early if we found Hercules-style plan

    # Look for plan or steps arrays
    for key in ["plan", "steps", "actions", "tasks"]:
        if key in content:
            plan_items = content[key]
            if isinstance(plan_items, list):
                for i, item in enumerate(plan_items):
                    step = create_step_from_item(item, current_step + i + 1)
                    if step:
                        steps.append(step)

    # Look for single action
    if "action" in content or "task" in content:
        step = create_step_from_item(content, current_step + 1)
        if step:
            steps.append(step)

    # Look for thought/reasoning with embedded steps
    if "thought" in content or "reasoning" in content:
        thought = content.get("thought", content.get("reasoning", ""))
        if isinstance(thought, str):
            embedded_steps = extract_from_string_content(thought, current_step)
            steps.extend(embedded_steps)

    return steps


def extract_from_string_content(content: str, current_step: int) -> list[PlannedStep]:
    """
    Extract steps from string content.

    Args:
        content: String content
        current_step: Current step counter

    Returns:
        List of PlannedStep objects
    """
    steps = []

    # Gherkin-style patterns
    gherkin_pattern = r"(?:Given|When|Then|And|But)\s+(.+?)(?=\n(?:Given|When|Then|And|But)|$)"
    gherkin_matches = re.findall(gherkin_pattern, content, re.IGNORECASE | re.DOTALL)

    for i, match in enumerate(gherkin_matches):
        description = match.strip()
        if description:
            action, target = extract_action_and_target(description)
            steps.append(PlannedStep(
                step_number=current_step + i + 1,
                description=description,
                action=action,
                target=target,
                raw_content=match,
            ))

    # If no Gherkin steps found, look for numbered steps
    if not steps:
        numbered_pattern = r"(?:^|\n)\s*(\d+)[.)\s]+(.+?)(?=\n\s*\d+[.)\s]|$)"
        numbered_matches = re.findall(numbered_pattern, content, re.DOTALL)

        for num, description in numbered_matches:
            description = description.strip()
            if description:
                action, target = extract_action_and_target(description)
                steps.append(PlannedStep(
                    step_number=int(num),
                    description=description,
                    action=action,
                    target=target,
                    raw_content=description,
                ))

    # Look for action keywords
    if not steps:
        action_patterns = [
            (r"click(?:s|ed|ing)?\s+(?:on\s+)?(?:the\s+)?(.+?)(?:\.|$)", "click"),
            (r"enter(?:s|ed|ing)?\s+['\"]?(.+?)['\"]?\s+(?:in|into)", "enter_text"),
            (r"type(?:s|d)?\s+['\"]?(.+?)['\"]?\s+(?:in|into)", "enter_text"),
            (r"navigate(?:s|d)?\s+to\s+(.+?)(?:\.|$)", "navigate"),
            (r"go(?:es)?\s+to\s+(.+?)(?:\.|$)", "navigate"),
            (r"open(?:s|ed)?\s+(.+?)(?:\.|$)", "open"),
            (r"fill(?:s|ed)?\s+(?:in\s+)?(.+?)\s+with", "fill"),
            (r"select(?:s|ed)?\s+(.+?)(?:\.|$)", "select"),
            (r"check(?:s|ed)?\s+(.+?)(?:\.|$)", "verify"),
            (r"verify\s+(.+?)(?:\.|$)", "verify"),
            (r"assert\s+(.+?)(?:\.|$)", "verify"),
            (r"submit(?:s|ted)?\s+(?:the\s+)?(.+?)(?:\.|$)", "submit"),
        ]

        for pattern, action in action_patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            for match in matches:
                current_step += 1
                steps.append(PlannedStep(
                    step_number=current_step,
                    description=f"{action} {match}",
                    action=action,
                    target=match.strip(),
                    raw_content=match,
                ))

    return steps


def create_step_from_item(item: Any, step_number: int) -> Optional[PlannedStep]:
    """
    Create a PlannedStep from a plan item.

    Args:
        item: Plan item (dict or string)
        step_number: Step number

    Returns:
        PlannedStep or None
    """
    if isinstance(item, str):
        action, target = extract_action_and_target(item)
        return PlannedStep(
            step_number=step_number,
            description=item,
            action=action,
            target=target,
            raw_content=item,
        )
    elif isinstance(item, dict):
        description = item.get("description", item.get("task", item.get("action", "")))
        action = item.get("action", item.get("type", ""))
        target = item.get("target", item.get("element", item.get("selector", "")))

        if not action:
            action, extracted_target = extract_action_and_target(description)
            if not target:
                target = extracted_target

        return PlannedStep(
            step_number=step_number,
            description=description,
            action=action,
            target=target,
            expected_outcome=item.get("expected", item.get("expected_outcome")),
            raw_content=str(item),
            metadata=item,
        )

    return None


def extract_action_and_target(text: str) -> tuple[str, str]:
    """
    Extract action verb and target from text.

    Args:
        text: Text to parse

    Returns:
        Tuple of (action, target)
    """
    text_lower = text.lower().strip()

    action_keywords = {
        "click": ["click", "press", "tap", "hit"],
        "enter_text": ["enter", "type", "input", "fill"],
        "navigate": ["navigate", "go to", "visit", "open url"],
        "open": ["open", "launch"],
        "select": ["select", "choose", "pick"],
        "verify": ["verify", "check", "assert", "confirm", "should see", "expect"],
        "submit": ["submit", "send"],
        "scroll": ["scroll"],
        "wait": ["wait", "pause"],
        "hover": ["hover", "mouse over"],
    }

    for action, keywords in action_keywords.items():
        for keyword in keywords:
            if text_lower.startswith(keyword):
                target = text[len(keyword):].strip()
                # Clean up common prefixes
                for prefix in ["on ", "to ", "the ", "in ", "into ", "for "]:
                    if target.lower().startswith(prefix):
                        target = target[len(prefix):]
                return action, target.strip()

    # Default: use first word as action, rest as target
    parts = text.split(maxsplit=1)
    if len(parts) == 2:
        return parts[0].lower(), parts[1]
    return "unknown", text


def node_parse_log(state: dict) -> dict:
    """
    LangGraph node function for parsing planning logs.

    Args:
        state: Current graph state

    Returns:
        Updated state with parsed planning log
    """
    log_path = Path(state.get("planning_log_path", ""))

    if not log_path.exists():
        return {
            **state,
            "error": f"Planning log not found: {log_path}",
            "planning_log": None,
        }

    planning_log = parse_planning_log(log_path)

    if planning_log is None:
        return {
            **state,
            "error": "Failed to parse planning log",
            "planning_log": None,
        }

    logger.info(f"Parsed {planning_log.total_steps} steps from planning log")

    # Convert to serializable format
    steps_data = [
        {
            "step_number": step.step_number,
            "description": step.description,
            "action": step.action,
            "target": step.target,
            "expected_outcome": step.expected_outcome,
        }
        for step in planning_log.steps
    ]

    return {
        **state,
        "planning_log": planning_log,
        "planned_steps": steps_data,
        "total_planned_steps": planning_log.total_steps,
        "execution_trace": planning_log.execution_trace or [],
    }
