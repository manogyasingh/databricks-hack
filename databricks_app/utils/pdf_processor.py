"""
PDF Processing utilities for the AI PDF Form Filler.

Functions for:
- Converting PDF pages to images
- Drawing bounding boxes on images
- Overlaying text onto PDFs

Uses PyMuPDF (fitz) for PDF operations.
"""

import io
import os
import tempfile
from typing import List, Dict, Any, Optional, Union

import fitz  # PyMuPDF
from PIL import Image, ImageDraw


def pdf_to_images(pdf_path: str) -> List[Image.Image]:
    """
    Converts each page of the PDF to a list of PIL Images.
    Uses PyMuPDF to avoid requiring Poppler.
    
    Args:
        pdf_path: Path to the PDF file
    
    Returns:
        List of PIL Image objects, one per page
    """
    doc = fitz.open(pdf_path)
    images = []
    
    for i in range(len(doc)):
        page = doc.load_page(i)
        pix = page.get_pixmap(dpi=150)
        img_data = pix.tobytes("png")
        img = Image.open(io.BytesIO(img_data))
        images.append(img)
    
    doc.close()
    return images


def pdf_bytes_to_images(pdf_bytes: bytes) -> List[Image.Image]:
    """
    Converts PDF bytes to a list of PIL Images.
    
    Args:
        pdf_bytes: PDF file content as bytes
    
    Returns:
        List of PIL Image objects, one per page
    """
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    images = []
    
    for i in range(len(doc)):
        page = doc.load_page(i)
        pix = page.get_pixmap(dpi=150)
        img_data = pix.tobytes("png")
        img = Image.open(io.BytesIO(img_data))
        images.append(img)
    
    doc.close()
    return images


def draw_bounding_boxes(
    image: Image.Image, 
    fields: List[Dict[str, Any]],
    highlight_index: Optional[int] = None
) -> Image.Image:
    """
    Draws bounding boxes on the PIL image.
    
    Args:
        image: PIL Image to draw on
        fields: List of dicts with 'box_2d' [x1, y1, x2, y2] (1000-normalized)
        highlight_index: If provided, this field index will be highlighted differently
    
    Returns:
        New PIL Image with bounding boxes drawn
    """
    img_copy = image.copy()
    draw = ImageDraw.Draw(img_copy)
    width, height = img_copy.size
    
    for i, field in enumerate(fields):
        box = field.get("box_2d")
        if box:
            x1, y1, x2, y2 = box
            # Denormalize (coordinates are 0-1000)
            rect = [
                x1 * width / 1000,
                y1 * height / 1000,
                x2 * width / 1000,
                y2 * height / 1000
            ]
            
            # Use different color for highlighted field
            if highlight_index is not None and i == highlight_index:
                color = "green"
                line_width = 4
            else:
                color = "red"
                line_width = 2
            
            draw.rectangle(rect, outline=color, width=line_width)
            
            label = field.get("label")
            if label:
                # Draw label above the box
                text_pos = (rect[0], rect[1] - 15 if rect[1] > 15 else rect[1])
                draw.text(text_pos, label, fill=color)
                
    return img_copy


def overlay_text(
    pdf_path: str, 
    filled_fields: List[Dict[str, Any]], 
    output_path: str
) -> str:
    """
    Overlays text onto the PDF based on filled_fields.
    
    Args:
        pdf_path: Path to the input PDF
        filled_fields: List of dicts with:
            - 'page': int (0-indexed)
            - 'value': str (text to overlay)
            - 'box_2d': [x1, y1, x2, y2] (1000-normalized)
        output_path: Path where the filled PDF will be saved
    
    Returns:
        The output_path where the file was saved
    """
    doc = fitz.open(pdf_path)
    
    for field in filled_fields:
        page_idx = field.get("page", 0)
        if page_idx >= len(doc):
            continue
            
        page = doc.load_page(page_idx)
        page_width = page.rect.width
        page_height = page.rect.height
        
        # Denormalize coordinates (0-1000)
        box = field.get("box_2d", [0, 0, 0, 0])
        x1, y1, x2, y2 = box
        
        rect = fitz.Rect(
            x1 * page_width / 1000,
            y1 * page_height / 1000,
            x2 * page_width / 1000,
            y2 * page_height / 1000
        )
        
        text = field.get("value", "")
        
        if text:
            # Insert text into the bounding box
            # Blue text to differentiate from original
            rc = page.insert_textbox(
                rect, 
                text, 
                fontsize=12, 
                color=(0, 0, 1)
            )
            
            if rc < 0:
                # Fallback: simple text insertion at top-left of rect
                page.insert_text(
                    rect.tl + (2, 12), 
                    text, 
                    fontsize=12, 
                    color=(0, 0, 1)
                )
            
    doc.save(output_path)
    doc.close()
    return output_path


def overlay_text_to_bytes(
    pdf_path: str, 
    filled_fields: List[Dict[str, Any]]
) -> bytes:
    """
    Overlays text onto the PDF and returns as bytes.
    Useful for direct download without saving to disk.
    
    Args:
        pdf_path: Path to the input PDF
        filled_fields: List of field dicts with page, value, box_2d
    
    Returns:
        The filled PDF as bytes
    """
    # Create temp file for output
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        output_path = tmp.name
    
    try:
        overlay_text(pdf_path, filled_fields, output_path)
        with open(output_path, "rb") as f:
            return f.read()
    finally:
        if os.path.exists(output_path):
            os.unlink(output_path)


def get_pdf_page_count(pdf_path: str) -> int:
    """
    Get the number of pages in a PDF.
    
    Args:
        pdf_path: Path to the PDF file
    
    Returns:
        Number of pages
    """
    doc = fitz.open(pdf_path)
    count = len(doc)
    doc.close()
    return count


def get_pdf_info(pdf_path: str) -> Dict[str, Any]:
    """
    Get metadata and info about a PDF.
    
    Args:
        pdf_path: Path to the PDF file
    
    Returns:
        Dict with page_count, width, height, etc.
    """
    doc = fitz.open(pdf_path)
    
    # Get first page dimensions
    if len(doc) > 0:
        first_page = doc.load_page(0)
        width = first_page.rect.width
        height = first_page.rect.height
    else:
        width = height = 0
    
    info = {
        "page_count": len(doc),
        "width": width,
        "height": height,
        "metadata": doc.metadata,
    }
    
    doc.close()
    return info
