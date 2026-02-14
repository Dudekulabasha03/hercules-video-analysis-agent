"""XML parser utilities for JUnit test output parsing."""

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
from xml.etree import ElementTree as ET

logger = logging.getLogger(__name__)


@dataclass
class TestCase:
    """Represents a single test case from JUnit XML."""

    name: str
    classname: str
    time: float
    status: str  # passed, failed, skipped, error
    failure_message: Optional[str] = None
    failure_type: Optional[str] = None
    error_message: Optional[str] = None
    system_out: Optional[str] = None
    system_err: Optional[str] = None
    properties: dict = field(default_factory=dict)


@dataclass
class TestSuite:
    """Represents a test suite from JUnit XML."""

    name: str
    tests: int
    failures: int
    errors: int
    skipped: int
    time: float
    timestamp: Optional[str] = None
    test_cases: list[TestCase] = field(default_factory=list)
    properties: dict = field(default_factory=dict)


@dataclass
class TestReport:
    """Complete test report parsed from JUnit XML."""

    test_suites: list[TestSuite]
    total_tests: int
    total_failures: int
    total_errors: int
    total_skipped: int
    total_time: float
    overall_status: str  # passed, failed

    @property
    def passed_tests(self) -> int:
        """Number of passed tests."""
        return self.total_tests - self.total_failures - self.total_errors - self.total_skipped


def parse_junit_xml(xml_path: Path) -> Optional[TestReport]:
    """
    Parse a JUnit XML file and extract test results.

    Args:
        xml_path: Path to the JUnit XML file

    Returns:
        TestReport object or None if parsing fails
    """
    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()

        # Handle both <testsuites> and single <testsuite> root
        if root.tag == "testsuites":
            suites_elements = root.findall("testsuite")
        elif root.tag == "testsuite":
            suites_elements = [root]
        else:
            logger.error(f"Unknown root element: {root.tag}")
            return None

        test_suites = []
        total_tests = 0
        total_failures = 0
        total_errors = 0
        total_skipped = 0
        total_time = 0.0

        for suite_elem in suites_elements:
            suite = parse_test_suite(suite_elem)
            test_suites.append(suite)

            total_tests += suite.tests
            total_failures += suite.failures
            total_errors += suite.errors
            total_skipped += suite.skipped
            total_time += suite.time

        overall_status = "passed" if (total_failures + total_errors) == 0 else "failed"

        return TestReport(
            test_suites=test_suites,
            total_tests=total_tests,
            total_failures=total_failures,
            total_errors=total_errors,
            total_skipped=total_skipped,
            total_time=total_time,
            overall_status=overall_status,
        )

    except ET.ParseError as e:
        logger.error(f"Failed to parse XML: {e}")
        return None
    except Exception as e:
        logger.error(f"Error reading JUnit XML: {e}")
        return None


def parse_test_suite(suite_elem: ET.Element) -> TestSuite:
    """
    Parse a testsuite element.

    Args:
        suite_elem: XML Element for testsuite

    Returns:
        TestSuite object
    """
    # Extract suite attributes
    name = suite_elem.get("name", "Unknown")
    tests = int(suite_elem.get("tests", 0))
    failures = int(suite_elem.get("failures", 0))
    errors = int(suite_elem.get("errors", 0))
    skipped = int(suite_elem.get("skipped", 0))
    time = float(suite_elem.get("time", 0))
    timestamp = suite_elem.get("timestamp")

    # Parse properties
    properties = {}
    props_elem = suite_elem.find("properties")
    if props_elem is not None:
        for prop in props_elem.findall("property"):
            prop_name = prop.get("name", "")
            prop_value = prop.get("value", "")
            properties[prop_name] = prop_value

    # Parse test cases
    test_cases = []
    for tc_elem in suite_elem.findall("testcase"):
        test_case = parse_test_case(tc_elem)
        test_cases.append(test_case)

    return TestSuite(
        name=name,
        tests=tests,
        failures=failures,
        errors=errors,
        skipped=skipped,
        time=time,
        timestamp=timestamp,
        test_cases=test_cases,
        properties=properties,
    )


def parse_test_case(tc_elem: ET.Element) -> TestCase:
    """
    Parse a testcase element.

    Args:
        tc_elem: XML Element for testcase

    Returns:
        TestCase object
    """
    name = tc_elem.get("name", "Unknown")
    classname = tc_elem.get("classname", "")
    time = float(tc_elem.get("time", 0))

    # Determine status
    status = "passed"
    failure_message = None
    failure_type = None
    error_message = None

    # Check for failure
    failure_elem = tc_elem.find("failure")
    if failure_elem is not None:
        status = "failed"
        failure_message = failure_elem.text or failure_elem.get("message", "")
        failure_type = failure_elem.get("type", "")

    # Check for error
    error_elem = tc_elem.find("error")
    if error_elem is not None:
        status = "error"
        error_message = error_elem.text or error_elem.get("message", "")

    # Check for skipped
    skipped_elem = tc_elem.find("skipped")
    if skipped_elem is not None:
        status = "skipped"

    # Get system output
    system_out = None
    system_out_elem = tc_elem.find("system-out")
    if system_out_elem is not None:
        system_out = system_out_elem.text

    system_err = None
    system_err_elem = tc_elem.find("system-err")
    if system_err_elem is not None:
        system_err = system_err_elem.text

    # Parse properties
    properties = {}
    props_elem = tc_elem.find("properties")
    if props_elem is not None:
        for prop in props_elem.findall("property"):
            prop_name = prop.get("name", "")
            prop_value = prop.get("value", "")
            properties[prop_name] = prop_value

    return TestCase(
        name=name,
        classname=classname,
        time=time,
        status=status,
        failure_message=failure_message,
        failure_type=failure_type,
        error_message=error_message,
        system_out=system_out,
        system_err=system_err,
        properties=properties,
    )


def parse_html_report(html_path: Path) -> Optional[TestReport]:
    """
    Parse a Hercules HTML report to extract test results.

    Args:
        html_path: Path to the HTML report file

    Returns:
        TestReport object or None if parsing fails
    """
    try:
        with open(html_path, "r", encoding="utf-8") as f:
            html_content = f.read()

        # Extract test summary using regex patterns
        # This is a simplified parser for Hercules HTML reports

        # Find test counts
        tests_match = re.search(r"Total Tests?:\s*(\d+)", html_content, re.IGNORECASE)
        passed_match = re.search(r"Passed:\s*(\d+)", html_content, re.IGNORECASE)
        failed_match = re.search(r"Failed:\s*(\d+)", html_content, re.IGNORECASE)

        total_tests = int(tests_match.group(1)) if tests_match else 0
        passed = int(passed_match.group(1)) if passed_match else 0
        failed = int(failed_match.group(1)) if failed_match else 0

        # Create a basic test report
        test_suite = TestSuite(
            name="HTML Report",
            tests=total_tests,
            failures=failed,
            errors=0,
            skipped=0,
            time=0.0,
            test_cases=[],
        )

        overall_status = "passed" if failed == 0 else "failed"

        return TestReport(
            test_suites=[test_suite],
            total_tests=total_tests,
            total_failures=failed,
            total_errors=0,
            total_skipped=0,
            total_time=0.0,
            overall_status=overall_status,
        )

    except Exception as e:
        logger.error(f"Error parsing HTML report: {e}")
        return None


def parse_test_output(output_path: Path) -> Optional[TestReport]:
    """
    Parse test output file (auto-detect format).

    Args:
        output_path: Path to the test output file (XML or HTML)

    Returns:
        TestReport object or None if parsing fails
    """
    suffix = output_path.suffix.lower()

    if suffix == ".xml":
        return parse_junit_xml(output_path)
    elif suffix in [".html", ".htm"]:
        return parse_html_report(output_path)
    else:
        logger.error(f"Unsupported test output format: {suffix}")
        return None


def extract_test_steps_from_output(test_report: TestReport) -> list[dict]:
    """
    Extract individual test steps from a test report.

    Args:
        test_report: Parsed test report

    Returns:
        List of test step dictionaries
    """
    steps = []

    for suite in test_report.test_suites:
        for test_case in suite.test_cases:
            # Parse step information from test case name
            # Hercules typically names test cases with step descriptions
            step = {
                "name": test_case.name,
                "suite": suite.name,
                "status": test_case.status,
                "duration": test_case.time,
                "failure_message": test_case.failure_message,
                "error_message": test_case.error_message,
            }

            # Extract action verb and target from name
            action_info = extract_action_from_name(test_case.name)
            step.update(action_info)

            steps.append(step)

    return steps


def extract_action_from_name(name: str) -> dict:
    """
    Extract action verb and target from a test case name.

    Args:
        name: Test case name

    Returns:
        Dictionary with action and target
    """
    # Common action patterns
    action_patterns = [
        (r"click(?:s|ed|ing)?\s+(?:on\s+)?(?:the\s+)?['\"]?(.+?)['\"]?$", "click"),
        (r"enter(?:s|ed|ing)?\s+(?:text\s+)?['\"]?(.+?)['\"]?\s+in", "enter_text"),
        (r"navigate(?:s|d)?\s+to\s+['\"]?(.+?)['\"]?$", "navigate"),
        (r"open(?:s|ed)?\s+['\"]?(.+?)['\"]?$", "open"),
        (r"select(?:s|ed)?\s+['\"]?(.+?)['\"]?", "select"),
        (r"fill(?:s|ed)?\s+['\"]?(.+?)['\"]?\s+with", "fill"),
        (r"submit(?:s|ted)?\s+(?:the\s+)?['\"]?(.+?)['\"]?$", "submit"),
        (r"verify|assert|check|should\s+see", "verify"),
    ]

    name_lower = name.lower()

    for pattern, action in action_patterns:
        match = re.search(pattern, name_lower)
        if match:
            target = match.group(1) if match.groups() else ""
            return {"action": action, "target": target.strip()}

    return {"action": "unknown", "target": name}
