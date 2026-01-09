"""
Embeddings Module
Converts text to semantic vectors using sentence-transformers
"""
import logging
import numpy as np
from sentence_transformers import SentenceTransformer
from .. import config

logger = logging.getLogger(__name__)


class EmbeddingsManager:
    """Manages embeddings using sentence-transformers"""

    def __init__(self, model_name: str = config.EMBEDDING_MODEL):
        """
        Initialize embeddings model
        
        Args:
            model_name: sentence-transformers model name
        """
        self.model_name = model_name
        logger.info(f"Loading embedding model: {model_name}")
        self.model = SentenceTransformer(model_name)
        logger.info(f"Model loaded. Embedding dimension: {self.model.get_sentence_embedding_dimension()}")

    def encode(self, texts: list[str]) -> np.ndarray:
        """
        Convert texts to embeddings
        
        Args:
            texts: List of text strings
            
        Returns:
            Numpy array of shape (n_texts, embedding_dim)
        """
        embeddings = self.model.encode(texts, convert_to_numpy=True)
        logger.debug(f"Encoded {len(texts)} texts to shape {embeddings.shape}")
        return embeddings

    def encode_single(self, text: str) -> np.ndarray:
        """
        Encode a single text
        
        Args:
            text: Single text string
            
        Returns:
            1D embedding vector
        """
        embedding = self.model.encode(text, convert_to_numpy=True)
        return embedding

    def get_dimension(self) -> int:
        """Get embedding dimension"""
        return self.model.get_sentence_embedding_dimension()
