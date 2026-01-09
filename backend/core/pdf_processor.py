"""
PDF Processing Module
Extracts text from PDFs while preserving structure
"""
import logging
from pathlib import Path
import re
from typing import Dict, List, Tuple
import pymupdf  # PyMuPDF

logger = logging.getLogger(__name__)


class PDFProcessor:
    """Handles PDF text extraction"""

    def __init__(self):
        self.supported_formats = [".pdf"]

    def extract_text(self, pdf_path: str) -> Tuple[str, List[Dict]]:
        """
        Extract text and structure from PDF file
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            Tuple of (extracted text, document structure)
            Structure is list of sections with {title, level, start_page, end_page}
        """
        try:
            pdf_path = Path(pdf_path)
            if not pdf_path.exists():
                raise FileNotFoundError(f"PDF not found: {pdf_path}")

            text = []
            with pymupdf.open(pdf_path) as doc:
                for page_num, page in enumerate(doc, 1):
                    # Extract text block by block to preserve structure
                    page_text = page.get_text()
                    if page_text.strip():
                        text.append(f"--- Page {page_num} ---\n{page_text}\n")

            full_text = "\n".join(text)
            
            # Extract document structure
            structure = self.extract_structure(pdf_path)
            
            logger.info(f"Extracted {len(full_text)} characters and {len(structure)} sections from {pdf_path.name}")
            return full_text, structure

        except Exception as e:
            logger.error(f"Error processing PDF {pdf_path}: {str(e)}")
            raise

    def extract_structure(self, pdf_path: str) -> List[Dict]:
        """
        Extract document structure (headings, sections) from PDF
        
        Detects headings based on:
        - Font size (larger = higher level)
        - Bold text
        - Patterns like "Chapter X", "Section X.Y", "X.Y.Z Title"
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            List of section dictionaries with title, level, start_page, end_page
        """
        structure = []
        
        try:
            with pymupdf.open(pdf_path) as doc:
                # First pass: detect font sizes
                font_sizes = []
                for page in doc:
                    blocks = page.get_text("dict")["blocks"]
                    for block in blocks:
                        if "lines" in block:
                            for line in block["lines"]:
                                for span in line["spans"]:
                                    font_sizes.append(span["size"])
                
                # Calculate median font size (body text)
                if font_sizes:
                    sorted_sizes = sorted(font_sizes)
                    median_size = sorted_sizes[len(sorted_sizes) // 2]
                    large_threshold = median_size * 1.3  # 30% larger = heading
                else:
                    median_size = 11
                    large_threshold = 14
                
                # Second pass: extract headings
                for page_num, page in enumerate(doc, 1):
                    blocks = page.get_text("dict")["blocks"]
                    
                    for block in blocks:
                        if "lines" not in block:
                            continue
                        
                        for line in block["lines"]:
                            line_text = ""
                            max_size = 0
                            is_bold = False
                            
                            for span in line["spans"]:
                                line_text += span["text"]
                                max_size = max(max_size, span["size"])
                                if "bold" in span["font"].lower():
                                    is_bold = True
                            
                            line_text = line_text.strip()
                            
                            # Skip empty lines or very long lines (likely body text)
                            if not line_text or len(line_text) > 150:
                                continue
                            
                            # Check if this looks like a heading
                            is_heading = False
                            level = 3
                            
                            # Pattern-based detection
                            chapter_match = re.match(r'^(Chapter|CHAPTER)\s+(\d+|[IVXLCDM]+)[:\s.-](.+)', line_text)
                            section_match = re.match(r'^(Section|SECTION)\s+(\d+\.\d+)[:\s.-](.+)', line_text)
                            numbered_match = re.match(r'^(\d+\.\d*\.?\d*)\s+([A-Z].+)', line_text)
                            
                            if chapter_match:
                                is_heading = True
                                level = 1
                                title = f"Chapter {chapter_match.group(2)}: {chapter_match.group(3).strip()}"
                            elif section_match:
                                is_heading = True
                                level = 2
                                title = f"Section {section_match.group(2)}: {section_match.group(3).strip()}"
                            elif numbered_match:
                                is_heading = True
                                # Count dots to determine level
                                dots = numbered_match.group(1).count('.')
                                level = min(dots + 1, 3)
                                title = line_text
                            # Font-based detection
                            elif max_size >= large_threshold or (is_bold and max_size >= median_size):
                                # Must start with capital or number
                                if line_text[0].isupper() or line_text[0].isdigit():
                                    is_heading = True
                                    # Size-based level
                                    if max_size >= median_size * 1.8:
                                        level = 1
                                    elif max_size >= median_size * 1.5:
                                        level = 2
                                    else:
                                        level = 3
                                    title = line_text
                            
                            if is_heading:
                                structure.append({
                                    "title": title,
                                    "level": level,
                                    "page": page_num,
                                    "start_page": page_num
                                })
                
                # Set end_page for each section (starts where next same/higher level starts)
                for i, section in enumerate(structure):
                    end_page = doc.page_count
                    for next_section in structure[i+1:]:
                        if next_section["level"] <= section["level"]:
                            end_page = next_section["page"] - 1
                            break
                    section["end_page"] = end_page
                
                logger.info(f"Detected {len(structure)} structural elements")
                
        except Exception as e:
            logger.warning(f"Could not extract structure: {str(e)}")
            structure = []
        
        return structure

    def extract_metadata(self, pdf_path: str) -> dict:
        """
        Extract metadata from PDF
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            Dictionary with metadata
        """
        try:
            with pymupdf.open(pdf_path) as doc:
                metadata = doc.metadata
                return {
                    "title": metadata.get("title", ""),
                    "author": metadata.get("author", ""),
                    "subject": metadata.get("subject", ""),
                    "pages": doc.page_count,
                }
        except Exception as e:
            logger.error(f"Error extracting metadata: {str(e)}")
            return {}
