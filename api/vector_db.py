import chromadb
from chromadb.config import Settings
import os
from typing import List, Dict, Optional, Any

# Set HF Mirror for China
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"

# Initialize ChromaDB client
# Using persistent storage
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "chroma_db")

class VectorDBService:
    def __init__(self):
        self.client = chromadb.PersistentClient(path=DB_PATH)

    def create_collection(self, name: str, metadata: Optional[Dict] = None):
        # Always use base64 encoding for the internal collection name to ensure compatibility
        # and store the original name in metadata for display
        import base64
        safe_name = base64.urlsafe_b64encode(name.encode()).decode().rstrip("=")
        if metadata is None:
            metadata = {}
        metadata["display_name"] = name
        return self.client.create_collection(name=safe_name, metadata=metadata)

    def list_collections(self) -> List[Dict[str, Any]]:
        collections = self.client.list_collections()
        result = []
        for c in collections:
            # Always return the display_name as 'name' for frontend usage
            display_name = c.metadata.get("display_name", c.name) if c.metadata else c.name
            
            # Get document count
            count = c.count()
            
            # Update metadata with current count if needed, or just return it in the response
            # It's better to return it in metadata so frontend logic stays simple
            metadata = c.metadata if c.metadata else {}
            metadata["count"] = count
            
            result.append({"name": display_name, "metadata": metadata})
        return result

    def get_collection(self, name: str):
        import logging
        logger = logging.getLogger(__name__)
        
        # Strategy:
        # 1. Try to find by raw name (Direct) - This should be prioritized for existing collections or if name is already safe
        # 2. Try to find by base64 encoded name (Standard way for new collections with special chars)
        
        import base64
        
        # Try direct first
        try:
            return self.client.get_collection(name=name)
        except Exception as e_direct:
            # Fallback to base64
            try:
                safe_name = base64.urlsafe_b64encode(name.encode()).decode().rstrip("=")
                logger.debug(f"Direct get failed for {name}, trying safe_name: {safe_name}")
                return self.client.get_collection(name=safe_name)
            except Exception as e_b64:
                logger.error(f"Failed to get collection {name}. Direct: {e_direct}, Base64: {e_b64}")
                raise e_direct # Raise the original direct error or a generic one

    def delete_collection(self, name: str):
        try:
            self.client.delete_collection(name=name)
        except Exception:
            import base64
            safe_name = base64.urlsafe_b64encode(name.encode()).decode().rstrip("=")
            self.client.delete_collection(name=safe_name)

    def add_documents(
        self, 
        collection_name: str, 
        documents: List[str], 
        metadatas: Optional[List[Dict]] = None, 
        ids: Optional[List[str]] = None
    ):
        import logging
        logger = logging.getLogger(__name__)
        try:
            logger.info(f"Adding documents to collection: {collection_name}")
            collection = self.get_collection(collection_name)
            # If ids are not provided, generate them
            if not ids:
                import uuid
                ids = [str(uuid.uuid4()) for _ in range(len(documents))]
            
            logger.info(f"Generated IDs: {ids}")
            
            collection.add(
                documents=documents,
                metadatas=metadatas,
                ids=ids
            )
            logger.info("Documents added successfully")
            return {"ids": ids}
        except Exception as e:
            logger.error(f"Error adding documents: {e}", exc_info=True)
            raise e

    def query(
        self, 
        collection_name: str, 
        query_texts: List[str], 
        n_results: int = 5,
        where: Optional[Dict] = None
    ):
        collection = self.get_collection(collection_name)
        results = collection.query(
            query_texts=query_texts,
            n_results=n_results,
            where=where
        )
        return results

    def get_documents(self, collection_name: str, limit: int = 10, offset: int = 0):
        collection = self.get_collection(collection_name)
        # Chroma doesn't support offset/limit directly in get() efficiently without ids
        # But we can get all and slice, or use peek
        # peek is deprecated in newer versions, use get
        count = collection.count()
        results = collection.get(limit=limit, offset=offset)
        return {
            "ids": results["ids"],
            "documents": results["documents"],
            "metadatas": results["metadatas"],
            "total": count
        }

    def delete_documents(self, collection_name: str, ids: List[str]):
        collection = self.get_collection(collection_name)
        collection.delete(ids=ids)
        return {"deleted": len(ids)}

    def update_document(
        self, 
        collection_name: str, 
        id: str, 
        document: Optional[str] = None, 
        metadata: Optional[Dict] = None
    ):
        collection = self.get_collection(collection_name)
        collection.update(
            ids=[id],
            documents=[document] if document else None,
            metadatas=[metadata] if metadata else None
        )
        return {"updated": id}

# Singleton instance
db_service = VectorDBService()
