"""
FAISS Vector Store for semantic search
"""
import os
import json
import logging
import pickle
from typing import List, Dict, Any, Optional, Tuple
import numpy as np

# FAISS
try:
    import faiss
    FAISS_AVAILABLE = True
except ImportError:
    FAISS_AVAILABLE = False
    logging.warning("FAISS not installed. Vector search will not be available.")

from core.config import settings
from core.document_processor import document_processor

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Service for generating text embeddings"""
    
    def __init__(self):
        self.model = settings.EMBEDDING_MODEL
        self.api_key = settings.OPENAI_API_KEY
        self._use_mock = not self.api_key
        
        if not self._use_mock:
            try:
                from openai import OpenAI
                self.client = OpenAI(api_key=self.api_key)
                logger.info("OpenAI embedding service initialized")
            except Exception as e:
                logger.warning(f"Failed to initialize OpenAI client: {e}")
                self._use_mock = True
    
    def get_embedding(self, text: str) -> List[float]:
        """Get embedding for a single text"""
        if self._use_mock:
            return self._mock_embedding(text)
        
        try:
            response = self.client.embeddings.create(
                model=self.model,
                input=text[:8000]  # OpenAI has token limits
            )
            return response.data[0].embedding
        except Exception as e:
            logger.error(f"Error getting embedding: {e}")
            return self._mock_embedding(text)
    
    def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Get embeddings for multiple texts"""
        if self._use_mock:
            return [self._mock_embedding(text) for text in texts]
        
        try:
            # Batch processing
            batch_size = 100
            all_embeddings = []
            
            for i in range(0, len(texts), batch_size):
                batch = texts[i:i + batch_size]
                response = self.client.embeddings.create(
                    model=self.model,
                    input=[t[:8000] for t in batch]
                )
                batch_embeddings = [item.embedding for item in response.data]
                all_embeddings.extend(batch_embeddings)
            
            return all_embeddings
            
        except Exception as e:
            logger.error(f"Error getting embeddings batch: {e}")
            return [self._mock_embedding(text) for text in texts]
    
    def _mock_embedding(self, text: str) -> List[float]:
        """Generate a deterministic mock embedding for testing"""
        # Create a deterministic hash-based embedding
        import hashlib
        hash_obj = hashlib.md5(text.encode())
        hash_bytes = hash_obj.digest()
        
        # Generate vector from hash
        np.random.seed(int.from_bytes(hash_bytes[:4], 'little'))
        embedding = np.random.randn(settings.VECTOR_DIMENSION)
        embedding = embedding / np.linalg.norm(embedding)  # Normalize
        
        return embedding.tolist()


class VectorStore:
    """FAISS-based vector store for document retrieval"""
    
    def __init__(self):
        self.index_path = settings.FAISS_INDEX_PATH
        self.dimension = settings.VECTOR_DIMENSION
        self.embedding_service = EmbeddingService()
        
        # Document metadata storage
        self.documents: Dict[str, Dict[str, Any]] = {}
        self.id_to_doc: Dict[int, str] = {}  # FAISS id -> document id
        self.next_id = 0
        
        # FAISS index
        self.index = None
        
        self._initialize_index()
    
    def _initialize_index(self):
        """Initialize or load FAISS index"""
        if not FAISS_AVAILABLE:
            logger.warning("FAISS not available. Vector store will not function.")
            return
        
        index_file = os.path.join(self.index_path, "index.faiss")
        metadata_file = os.path.join(self.index_path, "metadata.pkl")
        
        if os.path.exists(index_file) and os.path.exists(metadata_file):
            try:
                # Load existing index
                self.index = faiss.read_index(index_file)
                with open(metadata_file, 'rb') as f:
                    data = pickle.load(f)
                    self.documents = data.get('documents', {})
                    self.id_to_doc = data.get('id_to_doc', {})
                    self.next_id = data.get('next_id', 0)
                logger.info(f"Loaded FAISS index with {self.index.ntotal} vectors")
            except Exception as e:
                logger.error(f"Error loading FAISS index: {e}")
                self._create_new_index()
        else:
            self._create_new_index()
    
    def _create_new_index(self):
        """Create a new FAISS index"""
        if not FAISS_AVAILABLE:
            return
        
        # Create directory
        os.makedirs(self.index_path, exist_ok=True)
        
        # Create index - using IndexFlatIP for cosine similarity
        self.index = faiss.IndexFlatIP(self.dimension)
        
        # Wrap with ID map for custom IDs
        self.index = faiss.IndexIDMap(self.index)
        
        logger.info("Created new FAISS index")
    
    def save_index(self):
        """Save FAISS index and metadata to disk"""
        if not FAISS_AVAILABLE or self.index is None:
            return
        
        try:
            os.makedirs(self.index_path, exist_ok=True)
            
            index_file = os.path.join(self.index_path, "index.faiss")
            metadata_file = os.path.join(self.index_path, "metadata.pkl")
            
            faiss.write_index(self.index, index_file)
            
            with open(metadata_file, 'wb') as f:
                pickle.dump({
                    'documents': self.documents,
                    'id_to_doc': self.id_to_doc,
                    'next_id': self.next_id
                }, f)
            
            logger.info(f"Saved FAISS index with {self.index.ntotal} vectors")
            
        except Exception as e:
            logger.error(f"Error saving FAISS index: {e}")
    
    def add_document(self, doc_id: str, chunks: List[str], 
                     metadata: Optional[Dict[str, Any]] = None) -> bool:
        """
        Add document chunks to vector store
        
        Args:
            doc_id: Unique document identifier
            chunks: List of text chunks
            metadata: Optional metadata for the document
            
        Returns:
            True if successful
        """
        if not FAISS_AVAILABLE or self.index is None:
            logger.warning("FAISS not available, cannot add document")
            return False
        
        if not chunks:
            logger.warning(f"No chunks to add for document {doc_id}")
            return False
        
        try:
            # Get embeddings for chunks
            embeddings = self.embedding_service.get_embeddings(chunks)
            
            # Convert to numpy array
            embeddings_array = np.array(embeddings).astype('float32')
            
            # Normalize for cosine similarity
            faiss.normalize_L2(embeddings_array)
            
            # Generate IDs for chunks
            chunk_ids = np.array(range(self.next_id, self.next_id + len(chunks)))
            
            # Add to index
            self.index.add_with_ids(embeddings_array, chunk_ids)
            
            # Store metadata
            for i, chunk_id in enumerate(chunk_ids):
                self.id_to_doc[int(chunk_id)] = doc_id
            
            self.documents[doc_id] = {
                'chunks': chunks,
                'chunk_ids': chunk_ids.tolist(),
                'metadata': metadata or {}
            }
            
            self.next_id += len(chunks)
            
            # Save index
            self.save_index()
            
            logger.info(f"Added document {doc_id} with {len(chunks)} chunks")
            return True
            
        except Exception as e:
            logger.error(f"Error adding document {doc_id}: {e}")
            return False
    
    def remove_document(self, doc_id: str) -> bool:
        """
        Remove a document from the vector store
        
        Args:
            doc_id: Document identifier
            
        Returns:
            True if successful
        """
        if not FAISS_AVAILABLE or self.index is None:
            return False
        
        if doc_id not in self.documents:
            logger.warning(f"Document {doc_id} not found in vector store")
            return False
        
        try:
            # Get chunk IDs to remove
            chunk_ids = self.documents[doc_id]['chunk_ids']
            
            # Remove from index
            # Note: FAISS doesn't support direct removal, so we mark as removed
            # In production, you'd rebuild the index periodically
            for chunk_id in chunk_ids:
                if chunk_id in self.id_to_doc:
                    del self.id_to_doc[chunk_id]
            
            del self.documents[doc_id]
            
            self.save_index()
            
            logger.info(f"Removed document {doc_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error removing document {doc_id}: {e}")
            return False
    
    def search(self, query: str, top_k: int = 5, 
               filter_doc_ids: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        Search for similar documents
        
        Args:
            query: Search query
            top_k: Number of results to return
            filter_doc_ids: Optional list of document IDs to filter by
            
        Returns:
            List of results with text, score, and metadata
        """
        if not FAISS_AVAILABLE or self.index is None or self.index.ntotal == 0:
            logger.warning("FAISS index not available or empty")
            return []
        
        try:
            # Get query embedding
            query_embedding = self.embedding_service.get_embedding(query)
            query_array = np.array([query_embedding]).astype('float32')
            
            # Normalize
            faiss.normalize_L2(query_array)
            
            # Search
            scores, indices = self.index.search(query_array, min(top_k * 2, self.index.ntotal))
            
            results = []
            seen_docs = set()
            
            for score, idx in zip(scores[0], indices[0]):
                if idx == -1:
                    continue
                
                doc_id = self.id_to_doc.get(int(idx))
                if not doc_id or doc_id not in self.documents:
                    continue
                
                # Apply filter if specified
                if filter_doc_ids and doc_id not in filter_doc_ids:
                    continue
                
                # Get chunk index
                chunk_ids = self.documents[doc_id]['chunk_ids']
                chunk_idx = chunk_ids.index(int(idx)) if int(idx) in chunk_ids else 0
                
                # Get chunk text
                chunks = self.documents[doc_id]['chunks']
                chunk_text = chunks[chunk_idx] if chunk_idx < len(chunks) else ""
                
                # Build result
                result = {
                    'doc_id': doc_id,
                    'text': chunk_text,
                    'score': float(score),
                    'metadata': self.documents[doc_id].get('metadata', {})
                }
                
                results.append(result)
                seen_docs.add(doc_id)
                
                if len(results) >= top_k:
                    break
            
            return results
            
        except Exception as e:
            logger.error(f"Error searching vector store: {e}")
            return []
    
    def get_document_count(self) -> int:
        """Get number of documents in the store"""
        return len(self.documents)
    
    def get_total_vectors(self) -> int:
        """Get total number of vectors in the index"""
        if self.index is None:
            return 0
        return self.index.ntotal
    
    def clear(self):
        """Clear all documents from the store"""
        if FAISS_AVAILABLE:
            self._create_new_index()
        self.documents = {}
        self.id_to_doc = {}
        self.next_id = 0
        self.save_index()
        logger.info("Cleared vector store")


# Global vector store instance
vector_store = VectorStore()
