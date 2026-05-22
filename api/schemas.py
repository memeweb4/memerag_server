from ninja import Schema, ModelSchema
from typing import List, Dict, Optional, Any
from .models import LLMConfig

class CollectionSchema(Schema):
    name: str
    metadata: Optional[Dict[str, Any]] = None

class CreateCollectionSchema(Schema):
    name: str
    metadata: Optional[Dict[str, Any]] = None

class AddDocumentsSchema(Schema):
    documents: List[str]
    metadatas: Optional[List[Dict[str, Any]]] = None
    ids: Optional[List[str]] = None

class QuerySchema(Schema):
    query_texts: List[str]
    n_results: int = 5
    where: Optional[Dict[str, Any]] = None

class UpdateDocumentSchema(Schema):
    document: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None

class DocumentResponseSchema(Schema):
    id: str
    document: Optional[str]
    metadata: Optional[Dict[str, Any]]

class DocumentListResponseSchema(Schema):
    ids: List[str]
    documents: List[Optional[str]]
    metadatas: List[Optional[Dict[str, Any]]]
    total: int

class ChatRequestSchema(Schema):
    collection_name: Optional[str] = None
    message: str
    image: Optional[str] = None # Base64 encoded image string (e.g., "data:image/jpeg;base64,...")
    model_config_id: Optional[int] = None # Override default active config if provided
    history: Optional[List[Dict[str, str]]] = None # [{"role": "user", "content": "..."}]

class ChatResponseSchema(Schema):
    response: str
    sources: List[Dict[str, Any]]

class LLMConfigSchema(ModelSchema):
    class Meta:
        model = LLMConfig
        fields = ['id', 'name', 'provider', 'model_name', 'base_url', 'api_key', 'system_prompt', 'is_active', 'created_at']

class CreateLLMConfigSchema(Schema):
    name: str
    provider: str = 'openai'
    model_name: str
    base_url: str
    api_key: str
    system_prompt: str
    is_active: bool = False

class UpdateLLMConfigSchema(Schema):
    name: Optional[str] = None
    provider: Optional[str] = None
    model_name: Optional[str] = None
    base_url: Optional[str] = None
    api_key: Optional[str] = None
    system_prompt: Optional[str] = None
    is_active: Optional[bool] = None

class FileUploadResponseSchema(Schema):
    filename: str
    file_type: str
    total_chunks: int
    chunk_ids: List[str]
    status: str

class FileUploadBatchResponseSchema(Schema):
    files: List[FileUploadResponseSchema]
    total_files: int
    total_chunks: int
