#!/usr/bin/env python
"""Quick test of RAG pipeline"""
from backend.core.rag_pipeline import RAGPipeline

print("Creating RAG pipeline...")
rag = RAGPipeline()

print(f"Vector store metadata count: {len(rag.vector_store.metadata)}")
print(f"Vector store index total: {rag.vector_store.index.ntotal}")

if rag.vector_store.index.ntotal > 0:
    print("Vectors found, answering question...")
    result = rag.answer_question("What is paging?")
    print(f"Result: {result}")
else:
    print("No vectors, loading demo...")
    demo_result = rag.load_demo_content()
    print(f"Demo result: {demo_result}")
    
    print("\nAsking question...")
    try:
        result = rag.answer_question("What is paging?")
        print(f"Answer result: {result}")
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
