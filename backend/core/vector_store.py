"""
Vector Store Module
Manages FAISS vector database for similarity search
"""
import logging
import json
import pickle
from pathlib import Path
import numpy as np
import faiss
from .. import config

logger = logging.getLogger(__name__)


class VectorStore:
    """FAISS-based vector store for semantic search"""

    def __init__(self, embedding_dim: int = config.EMBEDDING_DIM):
        """
        Initialize FAISS vector store
        
        Args:
            embedding_dim: Dimension of embeddings
        """
        self.embedding_dim = embedding_dim
        self.index = faiss.IndexFlatL2(embedding_dim)  # L2 distance
        self.metadata = []  # Store chunk metadata
        self.vectors_dir = config.VECTORS_DIR

    def add(self, embeddings: np.ndarray, metadata: list[dict]):
        """
        Add embeddings to index
        
        Args:
            embeddings: Numpy array of shape (n, embedding_dim)
            metadata: List of metadata dicts for each embedding
        """
        if embeddings.shape[0] != len(metadata):
            raise ValueError("Embeddings and metadata length mismatch")

        # Ensure embeddings are float32 (FAISS requirement)
        embeddings = embeddings.astype('float32')
        
        self.index.add(embeddings)
        self.metadata.extend(metadata)
        
        logger.info(f"Added {len(embeddings)} vectors. Total: {self.index.ntotal}")

    def search(self, query_embedding: np.ndarray, k: int = 5) -> list[dict]:
        """
        Search for similar chunks
        
        Args:
            query_embedding: Query embedding vector
            k: Number of results to return
            
        Returns:
            List of dicts with 'content', 'page_marker', 'distance'
        """
        if self.index.ntotal == 0:
            logger.warning("No vectors in index for search")
            return []
        
        query_embedding = query_embedding.astype('float32').reshape(1, -1)
        
        distances, indices = self.index.search(query_embedding, k)
        
        results = []
        for i, idx in enumerate(indices[0]):
            # FAISS can return invalid indices (-1) when k is larger than available vectors
            if idx >= 0 and idx < len(self.metadata):
                result = self.metadata[idx].copy()
                result['distance'] = float(distances[0][i])
                results.append(result)
            elif idx < 0:
                logger.debug(f"Skipping invalid FAISS index: {idx}")
        
        logger.debug(f"Search returned {len(results)} results")
        return results

    def save(self, name: str = "default"):
        """
        Save index and metadata to disk
        
        Args:
            name: Name of the saved index
        """
        index_path = self.vectors_dir / f"{name}_index.faiss"
        metadata_path = self.vectors_dir / f"{name}_metadata.pkl"
        
        faiss.write_index(self.index, str(index_path))
        with open(metadata_path, 'wb') as f:
            pickle.dump(self.metadata, f)
        
        logger.info(f"Saved index to {index_path}")

    def load(self, name: str = "default"):
        """
        Load index and metadata from disk
        
        Args:
            name: Name of the saved index
        """
        index_path = self.vectors_dir / f"{name}_index.faiss"
        metadata_path = self.vectors_dir / f"{name}_metadata.pkl"
        
        if not index_path.exists() or not metadata_path.exists():
            logger.warning(f"Index {name} not found")
            return False
        
        self.index = faiss.read_index(str(index_path))
        with open(metadata_path, 'rb') as f:
            self.metadata = pickle.load(f)
        
        logger.info(f"Loaded index from {index_path}")
        return True

    def clear(self):
        """Clear all vectors and metadata"""
        self.index = faiss.IndexFlatL2(self.embedding_dim)
        self.metadata = []
        logger.info("Vector store cleared")
