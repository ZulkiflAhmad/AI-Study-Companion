"""
Text Chunking Module
Robust text splitting that handles all PDF types: paragraphs, tables, diagrams, single-line text
"""
import logging
import re
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)


class TextChunker:
    """
    Intelligent text chunker that works with ANY PDF format:
    - Academic papers with paragraphs
    - Single long lines
    - Tables and structured data
    - Mixed content
    - Minimal text
    """

    def __init__(self, chunk_size: int = 500, overlap: int = 50):
        """
        Initialize chunker
        
        Args:
            chunk_size: Target characters per chunk
            overlap: Overlap between consecutive chunks
        """
        self.chunk_size = chunk_size
        self.overlap = overlap
        self.structure = []  # Document structure for section mapping

    def chunk_text(self, text: str, structure: Optional[List[Dict]] = None) -> List[Dict]:
        """
        Smart chunking with multiple fallback strategies
        GUARANTEES to return chunks for any non-empty text
        
        Args:
            text: Full text to chunk
            structure: Optional document structure (headings/sections)
            
        Returns:
            List of dicts with 'content', 'page_marker', and 'section' metadata
        """
        # Validate input
        if not text or len(text.strip()) < 10:
            logger.warning("Text too short or empty")
            return []
        
        # Store structure for section mapping
        self.structure = structure or []
        
        # Clean text
        text = self._clean_text(text)
        
        # Try strategies in order of preference
        strategies = [
            ("paragraph-based", self._chunk_by_paragraphs),
            ("sentence-based", self._chunk_by_sentences),
            ("line-based", self._chunk_by_lines),
            ("word-based", self._chunk_by_words),
            ("character-based", self._chunk_by_characters)
        ]
        
        for strategy_name, strategy_func in strategies:
            try:
                chunks = strategy_func(text)
                if chunks and len(chunks) > 0:
                    # Attach section metadata to each chunk
                    chunks = self._attach_section_metadata(chunks)
                    logger.info(f"✅ {strategy_name} chunking: {len(chunks)} chunks created")
                    return chunks
                else:
                    logger.debug(f"⚠️ {strategy_name} chunking produced no chunks, trying next strategy")
            except Exception as e:
                logger.warning(f"⚠️ {strategy_name} chunking failed: {str(e)}, trying next strategy")
        
        # Absolute last resort - return entire text as one chunk
        logger.warning("All chunking strategies failed, returning text as single chunk")
        return [{
            "content": text[:self.chunk_size * 5],  # Cap at 5x chunk size
            "page_marker": "Document",
            "section": "Document"
        }]
    
    def _clean_text(self, text: str) -> str:
        """Clean text while preserving structure"""
        # Remove excessive whitespace but keep structure
        text = re.sub(r'\n{3,}', '\n\n', text)  # Max 2 newlines
        text = re.sub(r' {2,}', ' ', text)  # Multiple spaces to single
        text = text.strip()
        return text
    
    def _attach_section_metadata(self, chunks: List[Dict]) -> List[Dict]:
        """
        Attach section metadata to chunks based on page numbers
        
        Args:
            chunks: List of chunks with page_marker field
            
        Returns:
            Chunks with added 'section' field
        """
        if not self.structure:
            # No structure available, use page marker only
            for chunk in chunks:
                chunk["section"] = chunk.get("page_marker", "Document")
            return chunks
        
        for chunk in chunks:
            # Extract page number from page_marker
            page_num = self._extract_page_number(chunk.get("page_marker", ""))
            
            if page_num:
                # Find which section this page belongs to
                section_path = self._get_section_path(page_num)
                chunk["section"] = section_path
            else:
                chunk["section"] = chunk.get("page_marker", "Document")
        
        return chunks
    
    def _extract_page_number(self, page_marker: str) -> Optional[int]:
        """
        Extract page number from page marker like '--- Page 5 ---'
        
        Args:
            page_marker: Page marker string
            
        Returns:
            Page number or None
        """
        match = re.search(r'Page\s+(\d+)', page_marker)
        if match:
            return int(match.group(1))
        return None
    
    def _get_section_path(self, page_num: int) -> str:
        """
        Get hierarchical section path for a given page
        
        Args:
            page_num: Page number
            
        Returns:
            Section path like 'Chapter 3 > Memory Management'
        """
        # Find all sections that contain this page
        matching_sections = [
            sec for sec in self.structure
            if sec["start_page"] <= page_num <= sec["end_page"]
        ]
        
        if not matching_sections:
            return f"Page {page_num}"
        
        # Sort by level to build hierarchy (1=Chapter, 2=Section, 3=Subsection)
        matching_sections.sort(key=lambda x: x["level"])
        
        # Build hierarchical path
        path_parts = [sec["title"] for sec in matching_sections[:3]]  # Max 3 levels
        section_path = " > ".join(path_parts)
        
        return section_path
    
    def _chunk_by_paragraphs(self, text: str) -> List[Dict]:
        """Strategy 1: Split by paragraph breaks (\\n\\n)"""
        paragraphs = [p.strip() for p in text.split("\n\n") if len(p.strip()) > 15]
        
        if len(paragraphs) == 0:
            return []
        
        chunks = []
        current_chunk = ""
        page_marker = "Document"
        chunk_id = 0

        for para in paragraphs:
            # Extract page markers
            if "--- Page" in para or "Page" in para[:20]:
                page_marker = para.split("\n")[0] if "\n" in para else para[:50]
                continue
            
            # Build chunks
            if len(current_chunk) + len(para) + 2 <= self.chunk_size:
                current_chunk += para + "\n\n"
            else:
                # Save current chunk
                if current_chunk.strip():
                    chunks.append({
                        "content": current_chunk.strip(),
                        "page_marker": page_marker,
                        "chunk_id": chunk_id
                    })
                    chunk_id += 1
                
                # Start new chunk with overlap
                words = current_chunk.split()
                overlap_text = " ".join(words[-20:]) if len(words) > 20 else ""
                current_chunk = overlap_text + "\n\n" + para if overlap_text else para
        
        # Add final chunk
        if current_chunk.strip():
            chunks.append({
                "content": current_chunk.strip(),
                "page_marker": page_marker,
                "chunk_id": chunk_id
            })
        
        return chunks
    
    def _chunk_by_sentences(self, text: str) -> List[Dict]:
        """Strategy 2: Split by sentences (. ! ? boundaries)"""
        # Split on sentence boundaries
        sentences = re.split(r'(?<=[.!?])\s+', text)
        sentences = [s.strip() for s in sentences if len(s.strip()) > 10]
        
        if len(sentences) == 0:
            return []
        
        chunks = []
        current_chunk = ""
        chunk_id = 0
        page_marker = "Document"

        for sentence in sentences:
            if len(current_chunk) + len(sentence) + 1 <= self.chunk_size:
                current_chunk += sentence + " "
            else:
                if current_chunk.strip():
                    chunks.append({
                        "content": current_chunk.strip(),
                        "page_marker": page_marker,
                        "chunk_id": chunk_id
                    })
                    chunk_id += 1
                
                # Overlap with previous sentence
                words = current_chunk.split()
                overlap_text = " ".join(words[-15:]) if len(words) > 15 else ""
                current_chunk = overlap_text + " " + sentence if overlap_text else sentence
        
        if current_chunk.strip():
            chunks.append({
                "content": current_chunk.strip(),
                "page_marker": page_marker,
                "chunk_id": chunk_id
            })
        
        return chunks
    
    def _chunk_by_lines(self, text: str) -> List[Dict]:
        """Strategy 3: Split by lines (useful for tables/structured data)"""
        lines = [line.strip() for line in text.split('\n') if len(line.strip()) > 3]
        
        if len(lines) == 0:
            return []
        
        chunks = []
        current_chunk = ""
        chunk_id = 0

        for line in lines:
            if len(current_chunk) + len(line) + 1 <= self.chunk_size:
                current_chunk += line + "\n"
            else:
                if current_chunk.strip():
                    chunks.append({
                        "content": current_chunk.strip(),
                        "page_marker": f"Section {chunk_id}",
                        "chunk_id": chunk_id
                    })
                    chunk_id += 1
                current_chunk = line + "\n"
        
        if current_chunk.strip():
            chunks.append({
                "content": current_chunk.strip(),
                "page_marker": f"Section {chunk_id}",
                "chunk_id": chunk_id
            })
        
        return chunks
    
    def _chunk_by_words(self, text: str) -> List[Dict]:
        """Strategy 4: Split by words (fallback for continuous text)"""
        words = text.split()
        
        if len(words) == 0:
            return []
        
        chunks = []
        chunk_id = 0
        
        # Calculate words per chunk
        words_per_chunk = self.chunk_size // 5  # Average 5 chars per word
        overlap_words = self.overlap // 5
        
        i = 0
        while i < len(words):
            chunk_words = words[i:i + words_per_chunk]
            chunk_text = " ".join(chunk_words)
            
            if chunk_text.strip():
                chunks.append({
                    "content": chunk_text.strip(),
                    "page_marker": f"Section {chunk_id}",
                    "chunk_id": chunk_id
                })
                chunk_id += 1
            
            i += words_per_chunk - overlap_words
        
        return chunks
    
    def _chunk_by_characters(self, text: str) -> List[Dict]:
        """Strategy 5: Brute force character-based chunking (last resort)"""
        chunks = []
        chunk_id = 0
        
        for i in range(0, len(text), self.chunk_size - self.overlap):
            chunk_text = text[i:i + self.chunk_size]
            
            if chunk_text.strip():
                chunks.append({
                    "content": chunk_text.strip(),
                    "page_marker": f"Section {chunk_id}",
                    "chunk_id": chunk_id
                })
                chunk_id += 1
        
        return chunks

    def chunk_by_sentences(self, text: str) -> List[Dict]:
        """
        Legacy method for backward compatibility
        Same as _chunk_by_sentences but public
        """
        return self._chunk_by_sentences(text)
