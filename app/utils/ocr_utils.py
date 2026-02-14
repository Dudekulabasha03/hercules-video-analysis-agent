"""OCR utilities for extracting text from video frames."""

import logging
from dataclasses import dataclass
from typing import Optional

import cv2
import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

# Check if Tesseract is available
TESSERACT_AVAILABLE = False
try:
    import pytesseract
    # Test if tesseract is actually installed
    pytesseract.get_tesseract_version()
    TESSERACT_AVAILABLE = True
except Exception:
    logger.warning("Tesseract OCR not available. Text detection from video frames will be disabled.")
    pytesseract = None


@dataclass
class OCRResult:
    """Result of OCR extraction."""

    text: str
    confidence: float
    bounding_boxes: list[dict]


def preprocess_frame_for_ocr(frame: np.ndarray) -> np.ndarray:
    """
    Preprocess a frame for better OCR accuracy.

    Args:
        frame: BGR image from OpenCV

    Returns:
        Preprocessed grayscale image
    """
    # Convert to grayscale
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    # Apply adaptive thresholding for better text detection
    thresh = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2
    )

    # Denoise
    denoised = cv2.fastNlMeansDenoising(thresh, None, 10, 7, 21)

    return denoised


def extract_text_from_frame(
    frame: np.ndarray,
    language: str = "eng",
    confidence_threshold: float = 0.6,
) -> OCRResult:
    """
    Extract text from a video frame using OCR.

    Args:
        frame: BGR image from OpenCV
        language: Tesseract language code
        confidence_threshold: Minimum confidence for text detection

    Returns:
        OCRResult containing extracted text and metadata
    """
    # Return empty result if Tesseract not available
    if not TESSERACT_AVAILABLE or pytesseract is None:
        return OCRResult(text="", confidence=0.0, bounding_boxes=[])

    try:
        # Preprocess frame
        processed = preprocess_frame_for_ocr(frame)

        # Convert to PIL Image for pytesseract
        pil_image = Image.fromarray(processed)

        # Get detailed OCR data
        ocr_data = pytesseract.image_to_data(
            pil_image, lang=language, output_type=pytesseract.Output.DICT
        )

        # Extract text with confidence filtering
        texts = []
        bounding_boxes = []
        confidences = []

        for i, conf in enumerate(ocr_data["conf"]):
            if conf != -1 and conf >= confidence_threshold * 100:
                text = ocr_data["text"][i].strip()
                if text:
                    texts.append(text)
                    confidences.append(conf / 100.0)
                    bounding_boxes.append({
                        "x": ocr_data["left"][i],
                        "y": ocr_data["top"][i],
                        "width": ocr_data["width"][i],
                        "height": ocr_data["height"][i],
                        "text": text,
                        "confidence": conf / 100.0,
                    })

        full_text = " ".join(texts)
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0

        return OCRResult(
            text=full_text,
            confidence=avg_confidence,
            bounding_boxes=bounding_boxes,
        )

    except Exception as e:
        logger.debug(f"OCR extraction failed: {e}")
        return OCRResult(text="", confidence=0.0, bounding_boxes=[])


def find_text_in_frame(
    frame: np.ndarray,
    target_text: str,
    language: str = "eng",
    fuzzy_match: bool = True,
) -> Optional[dict]:
    """
    Find specific text in a frame and return its location.

    Args:
        frame: BGR image from OpenCV
        target_text: Text to search for
        language: Tesseract language code
        fuzzy_match: Allow partial/fuzzy matching

    Returns:
        Bounding box dict if found, None otherwise
    """
    if not TESSERACT_AVAILABLE:
        return None

    ocr_result = extract_text_from_frame(frame, language)

    target_lower = target_text.lower()

    for bbox in ocr_result.bounding_boxes:
        bbox_text = bbox["text"].lower()

        if fuzzy_match:
            # Check for partial match
            if target_lower in bbox_text or bbox_text in target_lower:
                return bbox
        else:
            # Exact match
            if bbox_text == target_lower:
                return bbox

    # Check full text for the target
    if target_lower in ocr_result.text.lower():
        return {"text": target_text, "found_in_full_text": True}

    return None


def detect_ui_elements(frame: np.ndarray) -> list[dict]:
    """
    Detect common UI elements (buttons, input fields) in a frame.

    Args:
        frame: BGR image from OpenCV

    Returns:
        List of detected UI elements with their properties
    """
    elements = []

    # Convert to grayscale
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    # Detect edges
    edges = cv2.Canny(gray, 50, 150)

    # Find contours (potential UI elements)
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)

        # Filter by size (UI elements are typically a certain size range)
        if 30 < w < frame.shape[1] * 0.8 and 20 < h < frame.shape[0] * 0.3:
            # Extract region for OCR
            roi = frame[y : y + h, x : x + w]
            ocr_result = extract_text_from_frame(roi)

            element_type = "unknown"
            if h < 50 and w > h * 2:
                element_type = "button" if ocr_result.text else "input_field"
            elif abs(w - h) < 20:
                element_type = "checkbox" if w < 40 else "icon"

            elements.append({
                "type": element_type,
                "x": x,
                "y": y,
                "width": w,
                "height": h,
                "text": ocr_result.text,
                "confidence": ocr_result.confidence,
            })

    return elements
