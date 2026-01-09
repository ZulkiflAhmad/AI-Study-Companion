"""
RAG Pipeline Module
Complete Retrieval-Augmented Generation pipeline with quality controls
"""
import asyncio
import logging
import requests
import json
import time
import re
from pathlib import Path
from typing import Dict, List
from functools import lru_cache

import numpy as np
import httpx
from sklearn.metrics.pairwise import cosine_similarity

from backend import config
from backend.core.pdf_processor import PDFProcessor
from backend.core.text_chunker import TextChunker
from backend.core.embeddings import EmbeddingsManager
from backend.core.vector_store import VectorStore
from backend.core.demo_data import load_demo_data

logger = logging.getLogger(__name__)

# Quality control thresholds
CONFIDENCE_THRESHOLD = 0.35   # Legacy threshold (now intent-aware, see answer_question)
WARNING_THRESHOLD = 0.60      # Warning threshold for borderline answers
GROUNDING_THRESHOLD = 0.75    # Minimum embedding similarity for grounding check
MAX_DISTANCE = 1.2            # Maximum acceptable L2 distance (for stable confidence)
SHORT_CONTENT_THRESHOLD = 600 # Character count threshold for short-content mode


class RAGPipeline:
    """Complete RAG system orchestration"""
    
    # Intent-aware LLM options for optimal quality
    LLM_OPTIONS = {
        "FACT_QA": {"temperature": 0.2, "top_p": 0.9},      # Low temp for factual accuracy
        "SHORT_ANSWER": {"temperature": 0.3, "top_p": 0.9},
        "SUMMARY": {"temperature": 0.4, "top_p": 0.9},      # Moderate for synthesis
        "EXAM_ANSWER": {"temperature": 0.6, "top_p": 0.9},
        "MCQ_GENERATION": {"temperature": 0.7, "top_p": 0.9},  # Higher for creativity
        "IMPORTANT_TOPICS": {"temperature": 0.5, "top_p": 0.9}
    }

    def __init__(self):
        """Initialize all components"""
        self.pdf_processor = PDFProcessor()
        self.chunker = TextChunker(
            chunk_size=config.CHUNK_SIZE,
            overlap=config.CHUNK_OVERLAP
        )
        self._embeddings_manager = None
        self._vector_store = None
        
        # Prompt registry for extensibility
        self.prompt_builders = {
            "FACT_QA": self._build_factqa_prompt,
            "SHORT_ANSWER": self._build_factqa_prompt,  # Reuse fact QA
            "SUMMARY": self._build_summary_prompt,
            "EXAM_ANSWER": self._build_exam_prompt,
            "MCQ_GENERATION": self._build_mcq_prompt,
            "IMPORTANT_TOPICS": self._build_factqa_prompt  # Reuse fact QA
        }
        
        logger.info("RAG Pipeline initialized")

    @property
    def embeddings_manager(self) -> EmbeddingsManager:
        """Lazy load embeddings manager"""
        if self._embeddings_manager is None:
            logger.info("Loading embeddings manager...")
            self._embeddings_manager = EmbeddingsManager()
            logger.info("Embeddings manager loaded")
        return self._embeddings_manager

    @property
    def vector_store(self) -> VectorStore:
        """Lazy load vector store"""
        if self._vector_store is None:
            logger.info("Loading vector store...")
            self._vector_store = VectorStore(
                embedding_dim=config.EMBEDDING_DIMENSION
            )
            # Try to load existing index from disk
            self._vector_store.load("default")
            logger.info(f"Vector store loaded with {self._vector_store.index.ntotal} vectors")
        return self._vector_store

    def load_demo_content(self) -> Dict:
        """
        Load demo content for testing without PDF
        Returns: dict with success status and message
        """
        try:
            logger.info("Loading demo content...")
            
            # CLEAR EXISTING CONTENT - Fresh start for demo
            logger.info("Clearing existing vector store for demo content...")
            self.vector_store.clear()
            
            # Get demo content
            text = load_demo_data()
            logger.info(f"Loaded demo text: {len(text)} characters")
            
            # Chunk text
            chunks = self.chunker.chunk_text(text)
            logger.info(f"Created {len(chunks)} chunks from demo text")
            
            if not chunks or len(chunks) == 0:
                logger.error("Demo chunking returned no chunks")
                return {
                    "success": False,
                    "message": "Failed to chunk demo content"
                }
            
            # Extract content from chunks
            chunk_texts = [chunk['content'] for chunk in chunks]
            
            # Generate embeddings
            logger.info("Generating embeddings for demo chunks...")
            embeddings = self.embeddings_manager.encode(chunk_texts)
            logger.info(f"Generated {len(embeddings)} embeddings")
            
            # Store in vector DB
            self.vector_store.add(embeddings, chunks)
            self.vector_store.save()
            
            logger.info(f"Demo content loaded: {len(chunks)} chunks")
            
            return {
                "success": True,
                "message": f"Loaded demo content with {len(chunks)} chunks",
                "chunks_count": len(chunks)
            }
            
        except Exception as e:
            logger.error(f"Error loading demo content: {str(e)}", exc_info=True)
            return {
                "success": False,
                "message": f"Error loading demo: {str(e)}"
            }

    def process_pdf(self, pdf_path: str, pdf_name: str = "default") -> Dict:
        """
        Process PDF and store in vector database
        
        Args:
            pdf_path: Path to PDF file
            pdf_name: Name for this PDF index
            
        Returns:
            dict with success status and details
        """
        try:
            logger.info(f"Processing PDF: {pdf_path}")
            
            # CLEAR EXISTING CONTENT - Fresh start for new PDF
            logger.info("Clearing existing vector store for fresh PDF upload...")
            self.vector_store.clear()
            
            # Extract text and structure from PDF
            text, structure = self.pdf_processor.extract_text(pdf_path)
            logger.info(f"Extracted {len(text)} characters and {len(structure)} sections from PDF")
            
            if not text or len(text.strip()) < 50:
                logger.error(f"PDF extraction failed or insufficient text: {len(text)} chars")
                return {
                    "success": False,
                    "message": "Could not extract sufficient text from PDF"
                }
            
            # Chunk text with structure metadata
            chunks = self.chunker.chunk_text(text, structure=structure)
            logger.info(f"Created {len(chunks)} chunks from PDF text with section metadata")
            
            if not chunks or len(chunks) == 0:
                logger.error("PDF chunking returned no chunks")
                return {
                    "success": False,
                    "message": "Failed to chunk PDF content - text might be too short or poorly formatted"
                }
            
            # Extract content from chunks
            chunk_texts = [chunk['content'] for chunk in chunks]
            
            # Generate embeddings
            logger.info("Generating embeddings for PDF chunks...")
            embeddings = self.embeddings_manager.encode(chunk_texts)
            logger.info(f"Generated {len(embeddings)} embeddings")
            
            # Store in vector DB
            self.vector_store.add(embeddings, chunks)
            self.vector_store.save()
            
            logger.info(f"PDF processed successfully: {len(chunks)} chunks")
            
            return {
                "success": True,
                "message": f"Successfully processed PDF with {len(chunks)} chunks",
                "chunks_count": len(chunks),
                "pdf_name": pdf_name
            }
            
        except Exception as e:
            logger.error(f"Error processing PDF: {str(e)}", exc_info=True)
            return {
                "success": False,
                "message": f"Error processing PDF: {str(e)}"
            }

    def answer_question(self, question: str, top_k: int = config.TOP_K) -> Dict:
        """
        Answer question using RAG with multi-intent support
        
        Args:
            question: User's question or task
            top_k: Number of chunks to retrieve (overridden by intent)
            
        Returns:
            dict with answer and sources
        """
        try:
            logger.info(f"Processing request: {question[:100]}...")
            
            # 1. DETECT INTENT
            intent = self._detect_intent(question)
            logger.info(f"Detected intent: {intent}")
            
            # 2. SELECT RETRIEVAL STRATEGY
            top_k = self._get_top_k_for_intent(intent)
            logger.info(f"Using top_k={top_k} for {intent}")
            
            # Generate embedding for question
            question_embedding = self.embeddings_manager.encode([question])[0]
            
            # Search vector store with intent-specific k
            logger.info(f"Searching vector store with k={top_k}")
            results = self.vector_store.search(question_embedding, k=top_k)
            logger.info(f"Search returned {len(results)} results")
            
            # 3. APPLY DIVERSITY FILTER (critical for MCQs)
            if intent in ["MCQ_GENERATION", "SUMMARY"]:
                results = self._diverse_chunks(results)
                logger.info(f"After diversity filter: {len(results)} unique chunks")
            
            if results:
                for i, r in enumerate(results[:3]):  # Log top 3
                    logger.info(f"Result {i+1}: distance={r.get('distance', 'N/A'):.4f}, content preview: {r.get('content', '')[:100]}...")
            
            # Improved confidence calculation using min-max normalization
            # Formula: 1 - ((avg_distance - min_distance) / (max_distance - min_distance + epsilon))
            # This provides more stable and interpretable confidence scores
            if results:
                top_n = min(3, len(results))
                distances = [results[i].get('distance', 999.0) for i in range(top_n)]
                
                min_dist = min(distances)
                max_dist = max(distances)
                avg_dist = sum(distances) / top_n
                
                # Normalized confidence (0-1 range)
                if max_dist - min_dist < 1e-6:  # All distances very similar
                    confidence = 1.0 - (avg_dist / MAX_DISTANCE)  # Fallback to simple formula
                else:
                    confidence = 1.0 - ((avg_dist - min_dist) / (max_dist - min_dist + 1e-6))
                
                confidence = max(0.0, min(1.0, confidence))  # Clamp to [0, 1]
                
                # Log comprehensive confidence metrics
                logger.info(f" Confidence={confidence:.2f}, intent={intent}, min={min_dist:.4f}, max={max_dist:.4f}, avg={avg_dist:.4f}")
                logger.info(f" Top-{top_n} distances: {[f'{d:.4f}' for d in distances]}")
            else:
                confidence = 0.0
                logger.info(f" Confidence={confidence:.2f}, intent={intent} (no results)")
            
            if not results:
                logger.warning("No relevant content found")
                return {
                    "success": True,
                    "answer": "I couldn't find relevant information in the provided material to answer this question.",
                    "sources": [],
                    "confidence": 0.0
                }
            
            #  HARD RELEVANCE CUTOFF: Prune low-quality chunks
            RELEVANCE_CUTOFF = 0.35
            filtered_results = []
            
            for r in results:
                relevance = max(0.0, 1.0 - (r.get('distance', 999.0) / MAX_DISTANCE))
                if relevance >= RELEVANCE_CUTOFF:
                    filtered_results.append(r)
                else:
                    logger.debug(f"Pruned low-relevance chunk: relevance={relevance:.2f} < {RELEVANCE_CUTOFF}")
            
            # Fallback: keep top 2 if everything was filtered
            if filtered_results:
                results = filtered_results
                logger.info(f"Context pruning: {len(results)} chunks after relevance cutoff (>={RELEVANCE_CUTOFF})")
            else:
                results = results[:2]
                logger.warning(f"All chunks below relevance cutoff, keeping top 2 as fallback")
            
            # Sort results by section level and page for better context flow
            # This ensures hierarchical document structure is preserved
            try:
                results = sorted(
                    results,
                    key=lambda r: (
                        r.get('section_level', 999),  # Primary: section hierarchy
                        r.get('page', 0)              # Secondary: page number
                    )
                )
                logger.info(f"Results sorted by section hierarchy")
            except Exception as e:
                logger.warning(f"Could not sort by section: {str(e)}")
            
            # Build context from retrieved chunks
            context_parts = []
            sources = []
            
            for i, result in enumerate(results):
                chunk_text = result.get('content', result.get('text', ''))
                distance = result.get('distance', 1.0)
                chunk_id = result.get('chunk_id', i)
                page_marker = result.get('page_marker', f'Section {chunk_id}')
                section = result.get('section', page_marker)  # Use section if available
                page = result.get('page', 0)
                
                # 4. CONTEXT EXPANSION with section-aware formatting
                if intent in ["MCQ_GENERATION", "SUMMARY"]:
                    # Enhanced format with section path
                    section_prefix = f"[{section} | Page {page}]" if section != page_marker else f"[Page {page}]"
                    context_parts.append(f"{section_prefix}\n{chunk_text}")
                else:
                    context_parts.append(f"[{i+1}] {chunk_text}")
                
                sources.append({
                    "chunk_id": chunk_id,
                    "content": chunk_text[:200] + "..." if len(chunk_text) > 200 else chunk_text,
                    "relevance": max(0.0, 1.0 - (distance / MAX_DISTANCE)),  # Stable similarity formula
                    "page_marker": page_marker,
                    "section": section  # Add section metadata for UI display
                })
            
            # 🔥 SMART CONTEXT LENGTH CAP: Truncate by chunks, not characters
            # This prevents cutting sentences/tables/explanations mid-way
            MAX_CONTEXT_CHARS = 2500
            
            # Iteratively remove last chunks until under limit
            while len("\n\n".join(context_parts)) > MAX_CONTEXT_CHARS and len(context_parts) > 1:
                removed_chunk = context_parts.pop()
                logger.debug(f"Removed chunk to fit context limit: {removed_chunk[:50]}...")
            
            context = "\n\n".join(context_parts)
            
            if len(context) > MAX_CONTEXT_CHARS:
                logger.info(f"Context size: {len(context)} chars (using {len(context_parts)} chunks)")
            else:
                logger.info(f"Context size: {len(context)} chars (all {len(context_parts)} chunks fit)")
            
            # 🔥 SHORT-CONTENT MODE DETECTION
            # Detect short PDFs/notes (1-2 pages, definitions, slides) to avoid aggressive refusals
            short_content_mode = (len(results) <= 2 or len(context) < 600)
            
            if short_content_mode:
                logger.info(f"📌 SHORT-CONTENT MODE activated: chunks={len(results)}, context_len={len(context)}")
                logger.info("   → Using lenient thresholds, trusting top-1/top-2 matches, preferring extractive answers")
            
            # 🔥 INTENT-AWARE CONFIDENCE THRESHOLD CHECK
            # Different intents require different quality bars
            # Short-content mode reduces thresholds to avoid false refusals
            
            # Tier 1: Refuse if confidence too low
            # Intent-specific base thresholds for optimal quality
            # Intent-aware base thresholds (production-grade quality bars)
            intent_thresholds = {
                "FACT_QA": 0.45,
                "SHORT_ANSWER": 0.42,
                "EXAM_ANSWER": 0.40,
                "SUMMARY": 0.30,
                "MCQ_GENERATION": 0.32,
                "IMPORTANT_TOPICS": 0.45
            }
            
            base_threshold = intent_thresholds.get(intent, 0.45)
            
            # Adjustment for low recall (< 3 chunks retrieved)
            if len(results) < 3:
                threshold_adjustment = -0.10  # Reduce threshold when few chunks
            else:
                threshold_adjustment = 0.0
            
            # Short-content mode: further reduce threshold for short PDFs
            if short_content_mode:
                threshold_adjustment -= 0.10  # Additional -0.10 for short content
            
            # Apply adjustments but never go below 0.25 (absolute minimum)
            min_threshold = max(0.25, base_threshold + threshold_adjustment)
            
            logger.info(f"Threshold: intent={intent}, base={base_threshold:.2f}, adj={threshold_adjustment:+.2f}, final={min_threshold:.2f}, short_mode={short_content_mode}")
            
            # 🔥 SHORT-CONTENT OVERRIDE: Always answer if confidence ≥ 0.25 in short-content mode
            if short_content_mode and confidence >= 0.25:
                logger.info(f"SHORT-CONTENT OVERRIDE: confidence {confidence:.2f} >= 0.25, allowing answer with note")
                needs_warning = True  # Add informational note
                # Skip refusal logic - jump to answer generation
            elif confidence < min_threshold:
                logger.warning(f"Confidence {confidence:.2f} below minimum threshold {min_threshold} (base={base_threshold}, adj=+{threshold_adjustment})")
                logger.info(f"Low-confidence refusal: intent={intent}, confidence={confidence:.2f}, threshold={min_threshold}")
                
                if intent in ["MCQ_GENERATION", "SUMMARY"]:
                    message = f"**Insufficient Material for {intent.replace('_', ' ').title()}**\n\nRetrieval quality: {confidence:.0%} (threshold: {min_threshold:.0%})\nRetrieved chunks: {len(results)}\n\n**What to do:**\n- Upload more detailed study material on this topic\n- For MCQs, ensure PDF has varied concepts (not just definitions)\n- Try asking about specific sections that exist in your material"
                else:
                    message = f"**Question Not Covered in Material**\n\nSimilarity score: {confidence:.0%} (threshold: {min_threshold:.0%})\nRetrieved chunks: {len(results)}\n\n**Suggestions:**\n- Check if this topic is actually in your uploaded PDF\n- Rephrase using terms from your study material\n- Break complex questions into smaller parts\n- Upload additional material covering this topic"
                
                return {
                    "success": True,
                    "answer": message,
                    "sources": sources[:2],  # Show top 2 anyway
                    "confidence": confidence,
                    "intent": intent,
                    "quality_flag": "low_confidence"
                }
            
            # Tier 2: Answer but warn if confidence borderline or short-content mode
            # Warning range: between min_threshold and 0.60 (or always in short-content mode)
            if not short_content_mode:
                needs_warning = min_threshold <= confidence < 0.60
            else:
                needs_warning = True  # Always warn in short-content mode
            
            if needs_warning:
                logger.info(f"📋 Will add informational note: confidence={confidence:.2f}, short_mode={short_content_mode}")
            
            # 5. GENERATE ANSWER WITH TASK-SPECIFIC PROMPT
            # Short-content mode: prefer extractive fallback for better grounding
            # EXCEPT when user asks for explanations, comparisons, examples (use Ollama for these)
            logger.info(f"Generating {intent} response with Ollama...")
            
            # Track if we already added a short-content note (to avoid duplicates)
            short_content_note_added = False
            
            # Check if question requires generative answer (explanation, comparison, examples)
            requires_generation = any(keyword in question.lower() for keyword in [
                'explain', 'describe', 'compare', 'difference between', 'distinguish',
                'example', 'elaborate', 'discuss', 'analyze', 'why', 'how does'
            ])
            
            if short_content_mode and intent in ["FACT_QA", "SHORT_ANSWER"] and not requires_generation:
                logger.info("📌 SHORT-CONTENT MODE: Preferring extractive answer for better grounding")
                answer = self._generate_answer_fallback(question, context, add_ollama_note=False)
                
                # Add short-content note
                if answer and "Error" not in answer:
                    answer += f"\n\n---\n📌 *Note: This answer is extracted from limited study material ({len(results)} chunk(s), {len(context)} chars). For comprehensive answers, upload detailed textbook content.*"
                    short_content_note_added = True
            else:
                answer = self._generate_answer_by_intent(question, context, intent)
            
            if not answer or "Error:" in answer:
                logger.warning("Ollama failed, using fallback extraction")
                answer = self._generate_answer_fallback(question, context, add_ollama_note=True)
                # Note will be added below if needed
            else:
                # 🔥 ANSWER GROUNDING CHECK (prevents hallucinations)
                # Only check grounding for borderline confidence answers (not in short-content mode)
                if not short_content_mode and intent == "FACT_QA" and confidence < 0.60:
                    is_grounded = self._verify_answer_grounding(answer, context)
                    if not is_grounded:
                        logger.warning("⚠️ Answer failed grounding check - may contain hallucinations")
                        answer += "\n\n⚠️ *Note: This answer may not be fully grounded in the study material. Please verify.*"
                
                logger.info("✅ Ollama successfully generated answer")
            
            # Add informational notes (consolidated to avoid duplicates)
            if needs_warning and intent not in ["MCQ_GENERATION", "SUMMARY"] and not short_content_note_added:
                if short_content_mode:
                    # Short-content specific message
                    answer += f"\n\n---\n📌 *Note: This answer is based on limited study material ({len(results)} chunk(s), {len(context)} chars). For comprehensive coverage, upload detailed textbook content.*"
                else:
                    # Standard moderate confidence message
                    answer += f"\n\n---\n💡 *Note: Confidence score is moderate ({confidence:.0%}). This answer is based on available material but may benefit from additional context.*"
            
            logger.info(f"✅ Answer generated with confidence: {confidence:.2f}")
            logger.info(f"📊 Query complete: intent={intent}, confidence={confidence:.2f}, chunks_used={len(results)}, warning={needs_warning}")
            
            return {
                "success": True,
                "answer": answer,
                "sources": sources,
                "confidence": confidence,
                "intent": intent
            }
            
        except Exception as e:
            logger.error(f"Error answering question: {str(e)}", exc_info=True)
            return {
                "success": False,
                "answer": f"Error generating answer: {str(e)}",
                "sources": [],
                "confidence": 0.0
            }
    
    def _verify_answer_grounding(self, answer: str, context: str) -> bool:
        """
        Verify answer grounding using embedding similarity (more robust than word overlap)
        
        Returns: True if answer has sufficient semantic overlap with context
        """
        try:
            if not answer or not context:
                logger.warning("Empty answer or context for grounding check")
                return True
            
            # Generate embeddings for answer and context
            answer_embedding = self.embeddings_manager.encode([answer])[0]
            context_embedding = self.embeddings_manager.encode([context])[0]
            
            # Ensure numpy arrays
            if not isinstance(answer_embedding, np.ndarray):
                answer_embedding = np.array(answer_embedding)
            if not isinstance(context_embedding, np.ndarray):
                context_embedding = np.array(context_embedding)
            
            # Calculate cosine similarity
            similarity = cosine_similarity(
                answer_embedding.reshape(1, -1), 
                context_embedding.reshape(1, -1)
            )[0][0]
            
            # Threshold: 0.75 for strong grounding
            grounding_threshold = 0.75
            is_grounded = similarity >= grounding_threshold
            
            logger.info(f"🔍 Embedding-based grounding: similarity={similarity:.2%} (threshold={grounding_threshold:.0%})")
            
            return is_grounded
            
        except Exception as e:
            logger.error(f"Grounding check failed: {str(e)}", exc_info=True)
            return True  # Don't block on error
    
    def _detect_intent(self, query: str) -> str:
        """
        Detect user intent from query
        Intent detection ordered from SPECIFIC to GENERAL to avoid misclassification
        
        Returns: Intent type (FACT_QA, MCQ_GENERATION, SUMMARY, EXAM_ANSWER, SHORT_ANSWER, IMPORTANT_TOPICS)
        """
        q = query.lower()
        
        # 1. IMPORTANT_TOPICS (most specific - check first)
        if any(keyword in q for keyword in ["important", "exam question", "previous year", "frequently asked"]):
            return "IMPORTANT_TOPICS"
        
        # 2. Exam Answer patterns (specific mark questions)
        if any(keyword in q for keyword in ["5 mark", "10 mark", "15 mark", "long answer", "explain in detail", "elaborate"]):
            return "EXAM_ANSWER"
        
        # 3. Short Answer patterns
        if any(keyword in q for keyword in ["short answer", "2 mark", "3 mark", "briefly", "in short"]):
            return "SHORT_ANSWER"
        
        # 4. MCQ Generation (can overlap with "important" so check after)
        if any(keyword in q for keyword in ["mcq", "multiple choice", "quiz", "test question", "generate question"]):
            return "MCQ_GENERATION"
        
        # 5. Summary (general)
        if any(keyword in q for keyword in ["summary", "summarize", "revision", "brief", "key point", "overview"]):
            return "SUMMARY"
        
        # 6. Default: Fact-based Q&A (most general)
        return "FACT_QA"
    
    def _get_top_k_for_intent(self, intent: str) -> int:
        """Get optimal top_k based on intent"""
        return {
            "FACT_QA": 3,
            "SHORT_ANSWER": 2,
            "MCQ_GENERATION": 10,
            "SUMMARY": 8,
            "EXAM_ANSWER": 5,
            "IMPORTANT_TOPICS": 6
        }.get(intent, 3)
    
    def _diverse_chunks(self, results: list, threshold: float = 0.85) -> list:
        """
        Filter for diverse chunks using embedding-based cosine similarity
        More accurate than lexical overlap for detecting semantic duplicates
        """
        if not results:
            return results
        
        try:
            selected = []
            selected_embeddings = []
            
            for r in results:
                content = r.get('content', '')
                
                if not content or len(content.strip()) < 10:
                    logger.warning("Empty/short content in chunk, adding without diversity check")
                    selected.append(r)
                    continue
                
                # Generate embedding for this chunk
                chunk_embedding = self.embeddings_manager.encode([content])[0]
                
                # Ensure it's a numpy array
                if not isinstance(chunk_embedding, np.ndarray):
                    chunk_embedding = np.array(chunk_embedding)
                
                if not selected_embeddings:
                    selected.append(r)
                    selected_embeddings.append(chunk_embedding)
                    continue
                
                # Stack embeddings for cosine similarity
                selected_embeddings_matrix = np.vstack(selected_embeddings)
                
                # Calculate cosine similarity with already selected chunks
                similarities = cosine_similarity(
                    chunk_embedding.reshape(1, -1), 
                    selected_embeddings_matrix
                )[0]
                max_similarity = max(similarities) if len(similarities) > 0 else 0.0
                
                # Only add if sufficiently different from existing chunks
                if max_similarity < threshold:
                    selected.append(r)
                    selected_embeddings.append(chunk_embedding)
                else:
                    logger.debug(f"Filtered duplicate chunk (similarity={max_similarity:.2f})")
            
            logger.info(f"Embedding-based diversity filter: {len(results)} → {len(selected)} unique chunks")
            return selected
            
        except Exception as e:
            logger.error(f"Diversity filter failed: {str(e)}, returning all results", exc_info=True)
            return results
    
    async def _call_ollama_async(self, prompt: str, timeout: int = 30, intent: str = "FACT_QA", max_retries: int = 3) -> str:
        """
        Async Ollama API caller with retry logic and intent-aware options
        
        Args:
            prompt: The prompt to send
            timeout: Request timeout in seconds
            intent: Intent type for optimal temperature/top_p settings
            max_retries: Number of retry attempts
            
        Returns:
            Generated response text or empty string on failure
        """
        # Get intent-specific LLM options for optimal quality
        llm_options = self.LLM_OPTIONS.get(intent, {"temperature": 0.6, "top_p": 0.9})
        
        for attempt in range(max_retries):
            try:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    response = await client.post(
                        f"{config.OLLAMA_BASE_URL}/api/generate",
                        json={
                            "model": config.OLLAMA_MODEL,
                            "prompt": prompt,
                            "stream": False,
                            "options": llm_options
                        }
                    )
                
                if response.status_code == 200:
                    result = response.json()
                    answer = result.get("response", "").strip()
                    
                    if answer:
                        logger.info(f"✅ Ollama async call succeeded on attempt {attempt + 1} (temp={llm_options['temperature']})")
                        return answer
                
                logger.warning(f"Attempt {attempt + 1} failed with status {response.status_code}")
                
            except (httpx.RequestError, httpx.HTTPError) as e:
                logger.warning(f"Attempt {attempt + 1} failed: {str(e)}")
            
            if attempt < max_retries - 1:
                await asyncio.sleep(1)
        
        logger.error(f"All Ollama attempts failed after {max_retries} retries")
        return ""
    
    def _call_ollama(self, prompt: str, timeout: int = 30, intent: str = "FACT_QA", max_retries: int = 3) -> str:
        """
        Synchronous Ollama caller using httpx.Client (not async)
        Simpler and avoids event loop conflicts
        """
        llm_options = self.LLM_OPTIONS.get(intent, {"temperature": 0.6, "top_p": 0.9})
        
        for attempt in range(max_retries):
            try:
                with httpx.Client(timeout=timeout) as client:
                    response = client.post(
                        f"{config.OLLAMA_BASE_URL}/api/generate",
                        json={
                            "model": config.OLLAMA_MODEL,
                            "prompt": prompt,
                            "stream": False,
                            "options": llm_options
                        }
                    )
                    
                    if response.status_code == 200:
                        answer = response.json().get("response", "").strip()
                        
                        if answer:
                            logger.info(f"✅ Ollama call succeeded on attempt {attempt + 1} (temp={llm_options['temperature']})")
                            return answer
                    
                    logger.warning(f"Attempt {attempt + 1} failed with status {response.status_code}")
                    
            except (httpx.RequestError, httpx.HTTPError) as e:
                logger.warning(f"Attempt {attempt + 1} failed: {str(e)}")
            
            if attempt < max_retries - 1:
                import time
                time.sleep(1)
        
        logger.error(f"All Ollama attempts failed after {max_retries} retries")
        return ""
    
    def _generate_answer_by_intent(self, question: str, context: str, intent: str) -> str:
        """
        Generate answer using intent-specific prompts with quality controls
        Uses prompt registry and intent-aware LLM options
        """
        # 🔥 TWO-PASS MCQ GENERATION (extracts concepts first)
        if intent == "MCQ_GENERATION":
            return self._generate_mcqs_two_pass(question, context)
        
        # Get prompt builder from registry
        prompt_builder = self.prompt_builders.get(intent, self._build_factqa_prompt)
        prompt = prompt_builder(question, context)
        
        # Intent-specific timeouts
        timeout_map = {
            "SUMMARY": 90,      # Summaries need more time
            "EXAM_ANSWER": 40,  # Detailed answers
            "FACT_QA": 30,
            "SHORT_ANSWER": 25,
            "IMPORTANT_TOPICS": 35
        }
        timeout = timeout_map.get(intent, 30)
        
        # Use unified Ollama caller with intent-aware options
        answer = self._call_ollama(prompt, timeout=timeout, intent=intent)
        
        if answer:
            logger.info(f"✅ Generated {intent} answer")
        else:
            logger.error(f"Failed to generate {intent} answer")
        
        return answer
    
    def _generate_mcqs_two_pass(self, question: str, context: str) -> str:
        """
        🔥 TWO-PASS MCQ GENERATION for better quality
        Pass 1: Extract key concepts
        Pass 2: Generate MCQs from concepts
        """
        try:
            # 🔥 FIX: Only extract count from explicit phrasing like "generate 10 mcqs"
            # Avoid matching random numbers like "chapter 5"
            count_match = re.search(r'(?:generate|create|make)\s+(\d+)\s+mcq', question.lower())
            num_mcqs = int(count_match.group(1)) if count_match else 5
            
            logger.info(f"🧠 Pass 1: Extracting {num_mcqs} key concepts...")
            
            # PASS 1: Extract concepts
            concept_prompt = f"""Extract the {num_mcqs} most important concepts from this study material.

Study Material:
{context}

List ONLY the key concepts (one per line):
1. [Concept]
2. [Concept]
..."""

            # Use lower temperature for concept extraction (factual)
            concepts = self._call_ollama(concept_prompt, timeout=30, intent="FACT_QA")
            
            if not concepts:
                logger.warning("Concept extraction failed, falling back to single-pass")
                return self._generate_mcqs_single_pass(question, context)
            logger.info(f"📝 Raw extracted concepts:\n{concepts[:200]}...")
            
            # 🔥 GROUND CONCEPTS: Filter out hallucinated concepts
            concepts_list = [line.strip() for line in concepts.split('\n') if line.strip()]
            grounded_concepts = []
            
            for concept in concepts_list:
                # Remove numbering ("1. ", "2. ", etc.)
                clean_concept = re.sub(r'^\d+\.?\s*', '', concept).strip()
                
                # Check if concept appears in context (case-insensitive)
                # Extract key words from concept (4+ chars)
                concept_words = set(re.findall(r'\b\w{4,}\b', clean_concept.lower()))
                context_words = set(re.findall(r'\b\w{4,}\b', context.lower()))
                
                # Require at least 40% word overlap
                if concept_words:
                    overlap = len(concept_words & context_words) / len(concept_words)
                    if overlap >= 0.4:
                        grounded_concepts.append(clean_concept)
                        logger.info(f"✅ Grounded concept: {clean_concept[:80]} ({overlap:.0%} match)")
                    else:
                        logger.warning(f"❌ Rejected hallucinated concept: {clean_concept[:80]} ({overlap:.0%} match)")
            
            # Check if we have enough grounded concepts
            survival_rate = len(grounded_concepts) / max(len(concepts_list), 1)
            logger.info(f"🔍 Concept grounding: {len(grounded_concepts)}/{len(concepts_list)} survived ({survival_rate:.0%})")
            
            if survival_rate < 0.5 or len(grounded_concepts) < 3:
                logger.warning("Too many hallucinated concepts, falling back to single-pass")
                return self._generate_mcqs_single_pass(question, context)
            
            # Use grounded concepts for MCQ generation
            grounded_concepts_text = '\n'.join(f"{i+1}. {c}" for i, c in enumerate(grounded_concepts[:num_mcqs]))
            logger.info(f"📝 Using {len(grounded_concepts[:num_mcqs])} grounded concepts")
            
            # PASS 2: Generate MCQs from concepts
            logger.info("🧠 Pass 2: Generating MCQs from grounded concepts...")
            
            mcq_prompt = f"""You are an exam paper setter. Generate EXACTLY ONE MCQ for EACH concept below.

Key Concepts (use the SAME ORDER):
{grounded_concepts_text}

Reference Material:
{context[:2000]}

STRICT RULES:
1. Generate EXACTLY ONE MCQ per concept
2. Use the SAME ORDER as concepts listed above
3. Base ONLY on the reference material
4. Make options distinct and clear
5. Ensure correct answer appears in material

FORMAT (strict):
Q1: [Question about concept 1]
A) [Option]
B) [Option]
C) [Option]
D) [Option]
Correct: [A/B/C/D]
Explanation: [Why this is correct - must mention the correct option text]

Q2: [Question about concept 2]
...

Generate {len(grounded_concepts[:num_mcqs])} MCQs now:"""

            # Try multiple times with validation
            max_retries = 3
            for attempt in range(max_retries):
                # Use MCQ intent for higher creativity
                mcq_text = self._call_ollama(mcq_prompt, timeout=60, intent="MCQ_GENERATION", max_retries=1)
                
                if mcq_text:
                    # 🔥 VALIDATE MCQ FORMAT (structural + semantic)
                    expected_count = len(grounded_concepts[:num_mcqs])
                    if self._validate_mcq_format(mcq_text, expected_count) and self._validate_mcq_semantics(mcq_text, context):
                        logger.info(f"✅ Two-pass MCQ generation succeeded on attempt {attempt + 1}")
                        return mcq_text
                    else:
                        logger.warning(f"⚠️ MCQ validation failed on attempt {attempt + 1}")
                
                if attempt < max_retries - 1:
                    time.sleep(1)
            
            logger.warning("Two-pass MCQ generation failed validation, using fallback")
            return self._generate_mcqs_single_pass(question, context)
            
        except Exception as e:
            logger.error(f"Two-pass MCQ generation error: {str(e)}")
            return self._generate_mcqs_single_pass(question, context)
    
    def _generate_mcqs_single_pass(self, question: str, context: str) -> str:
        """Single-pass MCQ generation (fallback)"""
        prompt = self._build_mcq_prompt(question, context)
        return self._call_ollama(prompt, timeout=60, intent="MCQ_GENERATION")
    
    def _validate_mcq_format(self, mcq_text: str, expected_count: int) -> bool:
        """
        🔥 VALIDATE MCQ OUTPUT FORMAT
        Checks for proper structure: Q, A/B/C/D, Correct, Explanation
        """
        try:
            # Count questions
            q_count = len(re.findall(r'Q\d+:', mcq_text, re.IGNORECASE))
            
            # Count options (should have 4 per question)
            option_count = len(re.findall(r'^[A-D]\)', mcq_text, re.MULTILINE))
            
            # Count correct answers
            correct_count = len(re.findall(r'Correct:', mcq_text, re.IGNORECASE))
            
            logger.info(f"🔍 MCQ Validation: Q={q_count}, Options={option_count}, Correct={correct_count}")
            
            # Must have at least expected_count-1 questions (allow 1 missing)
            # Must have 4 options per question (±2 tolerance)
            # Must have correct answers marked
            has_questions = q_count >= max(1, expected_count - 1)
            has_options = option_count >= (q_count * 4 - 2)
            has_correct = correct_count >= max(1, q_count - 1)
            
            is_valid = has_questions and has_options and has_correct
            
            if not is_valid:
                logger.warning(f"❌ MCQ validation failed: questions={has_questions}, options={has_options}, correct={has_correct}")
            
            return is_valid
            
        except Exception as e:
            logger.error(f"MCQ validation error: {str(e)}")
            return False  # Fail safe on error
    
    def _validate_mcq_semantics(self, mcq_text: str, context: str) -> bool:
        """
        🔥 SEMANTIC VALIDATION for MCQ quality
        Checks:
        1. Correct option text appears in explanation
        2. Correct option words appear in context
        3. Options are distinct
        """
        try:
            # Extract all MCQs
            mcq_blocks = re.split(r'Q\d+:', mcq_text)[1:]  # Split by Q1:, Q2:, etc.
            
            semantic_pass_count = 0
            total_checks = 0
            
            for block in mcq_blocks:
                # Extract correct answer
                correct_match = re.search(r'Correct:\s*([A-D])', block, re.IGNORECASE)
                if not correct_match:
                    continue
                
                correct_letter = correct_match.group(1).upper()
                
                # Extract explanation
                explanation_match = re.search(r'Explanation:\s*(.+?)(?=Q\d+:|$)', block, re.IGNORECASE | re.DOTALL)
                if not explanation_match:
                    continue
                
                explanation = explanation_match.group(1).strip()
                
                # Extract the correct option text
                correct_option_match = re.search(rf'{correct_letter}\)\s*(.+?)(?=[A-D]\)|Correct:|Explanation:|$)', block, re.DOTALL)
                if not correct_option_match:
                    continue
                
                correct_option_text = correct_option_match.group(1).strip().split('\n')[0]
                
                # Check 1: Correct option appears in explanation
                # Extract key words from correct option
                option_words = set(re.findall(r'\b\w{4,}\b', correct_option_text.lower()))
                explanation_words = set(re.findall(r'\b\w{4,}\b', explanation.lower()))
                
                explanation_overlap = len(option_words & explanation_words) / max(len(option_words), 1)
                
                # Check 2: Correct option words appear in context
                context_words = set(re.findall(r'\b\w{4,}\b', context.lower()))
                context_overlap = len(option_words & context_words) / max(len(option_words), 1)
                
                total_checks += 1
                
                # Pass if either check succeeds (30% threshold)
                if explanation_overlap >= 0.3 or context_overlap >= 0.3:
                    semantic_pass_count += 1
                    logger.debug(f"✅ MCQ semantic check passed: exp={explanation_overlap:.0%}, ctx={context_overlap:.0%}")
                else:
                    logger.warning(f"❌ MCQ semantic check failed: exp={explanation_overlap:.0%}, ctx={context_overlap:.0%}")
            
            # Require at least 60% of MCQs to pass semantic checks
            if total_checks == 0:
                logger.warning("⚠️ No MCQs found for semantic validation")
                return True  # Don't block if parsing fails
            
            pass_rate = semantic_pass_count / total_checks
            logger.info(f"🔍 MCQ semantic validation: {semantic_pass_count}/{total_checks} passed ({pass_rate:.0%})")
            
            return pass_rate >= 0.6
            
        except Exception as e:
            logger.error(f"Semantic validation error: {str(e)}")
            return True  # Don't block on error
    
    def _build_mcq_prompt(self, question: str, context: str) -> str:
        """Build MCQ generation prompt with cleaner structure"""
        count_match = re.search(r'(?:generate|create|make)\s+(\d+)\s+mcq', question.lower())
        num_mcqs = int(count_match.group(1)) if count_match else 5
        
        return f"""You are an exam question generator.
Generate MCQs STRICTLY from the material below.

Material:
{context}

Rules:
- Exactly {num_mcqs} questions
- One question per concept
- 4 options (A/B/C/D)
- Mark correct answer
- Provide explanation

Format:
Q1: [Question]
A) [Option]
B) [Option]
C) [Option]
D) [Option]
Correct: [A/B/C/D]
Explanation: [Brief explanation]
"""
    
    def _build_summary_prompt(self, question: str, context: str) -> str:
        """Build summary prompt"""
        return f"""Create structured revision notes from the material.

Material:
{context}

Format with bullet points and headings.
"""
    
    def _build_exam_prompt(self, question: str, context: str) -> str:
        """Build exam-style answer prompt"""
        return f"""Answer like a university exam (headings + explanation).

Question: {question}

Material:
{context}
"""
    
    def _build_factqa_prompt(self, question: str, context: str) -> str:
        """Build fact-based Q&A prompt"""
        return f"""Answer ONLY from the material.

Question: {question}

Material:
{context}

Be clear and concise.
"""

    def _generate_answer_fallback(self, question: str, context: str, add_ollama_note: bool = True) -> str:
        """
        Fallback answer generation - extracts content from context
        Used when: Ollama is unavailable OR short-content mode prefers extraction
        
        Args:
            question: User's question
            context: Retrieved context
            add_ollama_note: If True, adds "Ollama unavailable" note (default: True)
            
        Returns:
            Formatted answer from context
        """
        try:
            # Remove the [1], [2], [3] markers from context
            cleaned_context = re.sub(r'\[\d+\]\s*', '', context)
            
            # Split by sections and take first meaningful one
            sections = cleaned_context.split('\n\n')
            
            # Find the most relevant section (usually the first non-empty one)
            main_content = []
            for section in sections:
                section = section.strip()
                if section and len(section) > 50:  # Meaningful content
                    # Remove duplicate "--- Page X ---" headers
                    section = re.sub(r'---\s*Page\s+\d+\s*---\s*', '', section)
                    if section not in main_content:
                        main_content.append(section)
                if len(main_content) >= 2:  # Get top 2 unique sections
                    break
            
            if not main_content:
                return "I found relevant content but couldn't extract a clear answer. Please try asking more specifically."
            
            # Format answer nicely
            answer = "\n\n".join(main_content)
            
            # Only add Ollama unavailable note if requested (not in short-content mode)
            if add_ollama_note:
                note = "\n\n---\n⚠️ *Ollama LLM is unavailable. This is extracted directly from your study material without AI processing.*"
                return answer + note
            
            return answer
            
        except Exception as e:
            logger.error(f"Fallback generation failed: {str(e)}")
            return "I found relevant content but encountered an error formatting the answer. Please try again."