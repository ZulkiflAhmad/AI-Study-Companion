#!/usr/bin/env python
"""Test Ollama directly"""
from backend.core.rag_pipeline import RAGPipeline

rag = RAGPipeline()
print("Testing LLM generation...")
answer = rag._generate_answer_ollama(
    "What is paging?", 
    "Paging is a memory management technique that allows the operating system to retrieve processes from secondary storage."
)
print(f"\n=== LLM RESPONSE ===\n{answer}\n")
print("✓ Ollama is working!")
