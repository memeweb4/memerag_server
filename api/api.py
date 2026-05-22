import os
import tempfile
from ninja import NinjaAPI, Router, File
from ninja.files import UploadedFile
from .vector_db import db_service
from .models import LLMConfig
from .file_parser import process_file, SUPPORTED_EXTENSIONS
from django.shortcuts import get_object_or_404
from django.http import StreamingHttpResponse
from .schemas import (
    CollectionSchema, CreateCollectionSchema, AddDocumentsSchema,
    QuerySchema, UpdateDocumentSchema, DocumentListResponseSchema,
    ChatRequestSchema, ChatResponseSchema,
    LLMConfigSchema, CreateLLMConfigSchema, UpdateLLMConfigSchema,
    FileUploadResponseSchema, FileUploadBatchResponseSchema
)
from typing import List, Generator
import json
import requests
import logging

logger = logging.getLogger(__name__)

api = NinjaAPI(title="Zvec Manager API", description="API for managing vector database")

# --- Collections Router (combined) ---
collections_router = Router()

@collections_router.get("/", response=List[CollectionSchema])
def list_collections(request):
    return db_service.list_collections()

@collections_router.post("/")
def create_collection(request, payload: CreateCollectionSchema):
    try:
        db_service.create_collection(name=payload.name, metadata=payload.metadata)
        return {"success": True}
    except Exception as e:
        return api.create_response(request, {"error": str(e)}, status=400)

@collections_router.get("/{name}/documents", response=DocumentListResponseSchema)
def list_documents(request, name: str, limit: int = 10, offset: int = 0):
    try:
        return db_service.get_documents(name, limit, offset)
    except Exception as e:
        return api.create_response(request, {"error": str(e)}, status=400)

@collections_router.post("/{name}/documents")
def add_documents(request, name: str, payload: AddDocumentsSchema):
    try:
        return db_service.add_documents(name, payload.documents, payload.metadatas, payload.ids)
    except Exception as e:
        return api.create_response(request, {"error": str(e)}, status=400)

@collections_router.post("/{name}/documents/upload", response=FileUploadBatchResponseSchema)
def upload_files(request, name: str, files: List[UploadedFile] = File(...)):
    file_results = []
    total_chunks = 0

    for uploaded_file in files:
        filename = uploaded_file.name
        _, ext = os.path.splitext(filename.lower())

        if ext not in SUPPORTED_EXTENSIONS:
            file_results.append({
                'filename': filename,
                'file_type': ext,
                'total_chunks': 0,
                'chunk_ids': [],
                'status': f'error: unsupported file type {ext}'
            })
            continue

        try:
            suffix = ext if ext else '.tmp'
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                for chunk in uploaded_file.chunks():
                    tmp.write(chunk)
                tmp_path = tmp.name

            chunks = process_file(tmp_path, filename)
            os.unlink(tmp_path)

            if not chunks:
                file_results.append({
                    'filename': filename,
                    'file_type': ext,
                    'total_chunks': 0,
                    'chunk_ids': [],
                    'status': 'warning: no text extracted'
                })
                continue

            documents = [c['document'] for c in chunks]
            metadatas = [c['metadata'] for c in chunks]
            ids = [c['id'] for c in chunks]

            db_service.add_documents(name, documents, metadatas, ids)

            file_results.append({
                'filename': filename,
                'file_type': ext,
                'total_chunks': len(chunks),
                'chunk_ids': ids,
                'status': 'success'
            })
            total_chunks += len(chunks)

        except Exception as e:
            logger.error(f"Error processing file {filename}: {e}")
            file_results.append({
                'filename': filename,
                'file_type': ext,
                'total_chunks': 0,
                'chunk_ids': [],
                'status': f'error: {str(e)}'
            })

    return {
        'files': file_results,
        'total_files': len(files),
        'total_chunks': total_chunks
    }

@collections_router.delete("/{name}/documents/{doc_id}")
def delete_document(request, name: str, doc_id: str):
    try:
        db_service.delete_documents(name, [doc_id])
        return {"success": True}
    except Exception as e:
        return api.create_response(request, {"error": str(e)}, status=400)

@collections_router.put("/{name}/documents/{doc_id}")
def update_document(request, name: str, doc_id: str, payload: UpdateDocumentSchema):
    try:
        db_service.update_document(name, doc_id, payload.document, payload.metadata)
        return {"success": True}
    except Exception as e:
        return api.create_response(request, {"error": str(e)}, status=400)

@collections_router.get("/{name}")
def get_collection(request, name: str):
    try:
        col = db_service.get_collection(name)
        display_name = col.metadata.get("display_name", col.name) if col.metadata else col.name
        docs = db_service.get_documents(name)
        return {
            "name": display_name,
            "metadata": col.metadata,
            "ids": docs["ids"],
            "documents": docs["documents"],
            "metadatas": docs["metadatas"]
        }
    except Exception as e:
        logger.error(f"Error getting collection {name}: {e}")
        return api.create_response(request, {"error": str(e)}, status=404)

@collections_router.delete("/{name}")
def delete_collection(request, name: str):
    try:
        db_service.delete_collection(name)
        return {"success": True}
    except Exception as e:
        return api.create_response(request, {"error": str(e)}, status=400)

api.add_router("/collections", collections_router)


# --- LLM Config Router ---
llm_router = Router()

@llm_router.get("/", response=List[LLMConfigSchema])
def list_llm_configs(request):
    return list(LLMConfig.objects.all())

@llm_router.post("/", response=LLMConfigSchema)
def create_llm_config(request, payload: CreateLLMConfigSchema):
    config = LLMConfig.objects.create(**payload.dict())
    return config

@llm_router.put("/{config_id}", response=LLMConfigSchema)
def update_llm_config(request, config_id: int, payload: UpdateLLMConfigSchema):
    config = get_object_or_404(LLMConfig, id=config_id)
    for attr, value in payload.dict(exclude_unset=True).items():
        setattr(config, attr, value)
    config.save()
    return config

@llm_router.delete("/{config_id}")
def delete_llm_config(request, config_id: int):
    config = get_object_or_404(LLMConfig, id=config_id)
    config.delete()
    return {"success": True}

@llm_router.post("/{config_id}/activate", response=LLMConfigSchema)
def activate_llm_config(request, config_id: int):
    # Transactional update to ensure only one config is active
    from django.db import transaction
    
    with transaction.atomic():
        # Deactivate all configs
        LLMConfig.objects.all().update(is_active=False)
        
        # Activate the selected config
        config = get_object_or_404(LLMConfig, id=config_id)
        config.is_active = True
        config.save()
        
    return config

api.add_router("/llm-configs", llm_router)


# --- Chat Router ---
chat_router = Router()

def stream_generator(response, provider):
    """
    Generator that yields SSE-formatted data chunks.
    """
    try:
        if provider == 'openai':
            # Standard OpenAI-compatible format (including Deepseek)
            
            for line in response.iter_lines():
                if line:
                    line_text = line.decode('utf-8')
                    logger.debug(f"Stream Line: {line_text}")
                    if line_text.startswith("data:"):
                        data_str = line_text[5:].strip()
                        if data_str == "[DONE]":
                            break
                        try:
                            data_json = json.loads(data_str)
                            if not data_json.get('choices'):
                                continue
                            
                            choice = data_json['choices'][0]
                            delta = choice.get('delta', {})
                            
                            # Standard content field
                            content = delta.get('content', '')
                            if content:
                                yield content
                            
                            # Finish Reason
                            finish_reason = choice.get('finish_reason')
                            if finish_reason == 'refuse_answer':
                                yield "\n[Warning: The model refused to answer this question, possibly due to content safety policy.]\n"
                                  
                        except (json.JSONDecodeError, IndexError, AttributeError):
                            continue
                    elif line_text.strip().startswith("{"):
                        # Possible JSON response (error or non-stream fallback)
                        try:
                            data_json = json.loads(line_text)
                            if "error" in data_json:
                                yield f"[ERROR: {json.dumps(data_json['error'])}]"
                            elif "choices" in data_json:
                                # Non-stream response with choices
                                content = data_json['choices'][0].get('message', {}).get('content', '')
                                yield content
                        except:
                            pass
            
        elif provider == 'anthropic':
            # Standard Anthropic format
            for line in response.iter_lines():
                if line:
                    line_text = line.decode('utf-8')
                    logger.debug(f"Stream Line: {line_text}")
                    if line_text.startswith("data:"):
                        data_str = line_text[5:].strip()
                        try:
                            data_json = json.loads(data_str)
                            
                            event_type = data_json.get('type')
                            
                            # Log the event type for debugging
                            logger.debug(f"Anthropic Event Type: {event_type}, Content: {data_json}")

                            if event_type == 'content_block_delta':
                                # Anthropic delta structure: {"type":"text_delta","text":"..."}
                                delta = data_json.get('delta', {})
                                text = delta.get('text', '')
                                if text:
                                    logger.debug(f"Yielding Text: {text}")
                                    yield text
                            elif event_type == 'content_block_start':
                                # Some providers might put initial text here
                                text = data_json.get('content_block', {}).get('text', '')
                                if text:
                                    logger.debug(f"Yielding Start Text: {text}")
                                    yield text
                            elif event_type == 'message_stop':
                                break
                        except json.JSONDecodeError:
                            continue
                    elif line_text.startswith("event:"):
                        # Skip event lines in standard SSE from Anthropic
                        continue
                    elif line_text.strip().startswith("{"):
                        # Possible JSON response (error or non-stream)
                        try:
                            data_json = json.loads(line_text)
                            if "error" in data_json:
                                yield f"[ERROR: {json.dumps(data_json['error'])}]"
                            elif "content" in data_json:
                                # Handle non-stream response fallback
                                content = data_json.get("content", "")
                                if isinstance(content, list):
                                     for block in content:
                                         if block.get("type") == "text":
                                             yield block.get("text", "")
                                else:
                                     yield str(content)
                        except:
                            pass
    except Exception as e:
        logger.error(f"Stream processing error: {e}")
        yield f"[ERROR: {str(e)}]"

@chat_router.post("/")
def chat(request, payload: ChatRequestSchema):
    # 1. Retrieve Active LLM Config
    if payload.model_config_id:
        active_config = LLMConfig.objects.filter(id=payload.model_config_id).first()
        if not active_config:
             return api.create_response(request, {"error": f"LLM configuration with id {payload.model_config_id} not found."}, status=400)
    else:
        active_config = LLMConfig.objects.filter(is_active=True).first()
        if not active_config:
            # Fallback to any config if no active one found? Or error?
            # Let's try to find the first one as fallback if user didn't specify
            active_config = LLMConfig.objects.first()
            if not active_config:
                 return api.create_response(request, {"error": "No LLM configuration found. Please create one in settings."}, status=400)

    # 2. Retrieve Context from Vector DB
    context_text = ""
    if payload.collection_name:
        try:
            results = db_service.query(
                collection_name=payload.collection_name,
                query_texts=[payload.message],
                n_results=3
            )
            # Flatten documents list
            documents = results['documents'][0] if results['documents'] else []
            context_text = "\n\n".join(documents)
        except Exception as e:
            logger.error(f"Vector DB Query Error: {e}")
            context_text = "" # Proceed without context if DB fails? Or fail? Better to fail gracefully or warn.

    # 3. Construct System Prompt
    system_prompt = active_config.system_prompt
    
    if context_text:
        full_system_prompt = f"""{system_prompt}

Context information is below.
---------------------
{context_text}
---------------------
Instructions:
1. Use the context information above to answer the user's question if relevant.
2. If the context does not contain the answer, or only partially answers the question, YOU MUST use your own knowledge to provide a complete and helpful answer.
3. Do not mention that you are using your own knowledge or that the context was insufficient. Just answer the question directly.
4. IMPORTANT: Do NOT use phrases like "Based on the information provided", "According to the documents", "From the context", "Based on the materials you provided", "According to the context", or similar meta-references. Just state the facts directly as if you knew them."""
    else:
        full_system_prompt = system_prompt

    # 4. Call LLM API
    try:
        headers = {
            "Content-Type": "application/json",
        }
        
        # SPECIAL HANDLING FOR IMAGE INPUT (Vision Fallback)
        if payload.image:
            # Force use Qwen-VL-Max via qnaigc API for vision tasks
            logger.info("Image input detected. Switching to Qwen-VL-Max fallback.")
            
            headers["Authorization"] = "Bearer sk-4af09a825d2a3a97f67c93f6e32b3d3ab0042729e7e3f653bbda45465aff9012"
            url = "https://api.qnaigc.com/v1/chat/completions"
            
            user_content = [
                {"type": "text", "text": payload.message},
                {
                    "type": "image_url",
                    "image_url": {
                        "url": payload.image
                    }
                }
            ]
            
            # Use system prompt but adapted for vision model if needed
            messages = [
                {"role": "system", "content": full_system_prompt},
                {"role": "user", "content": user_content}
            ]
            
            data = {
                "model": "qwen-vl-max-2025-01-25",
                "messages": messages,
                "stream": True
            }
            
        elif active_config.provider == 'anthropic':
            # --- ANTHROPIC STANDARD API ---
            
            headers["x-api-key"] = active_config.api_key
            headers["anthropic-version"] = "2023-06-01"
            
            # Adjust URL if needed
            url = active_config.base_url
            if not url.endswith('/messages') and 'messages' not in url.split('/')[-1]:
                 url = url.rstrip('/') + '/messages'
            
            data = {
                "model": active_config.model_name,
                "messages": [
                    {"role": "user", "content": payload.message}
                ],
                "system": full_system_prompt,
                "max_tokens": 100000,
                "stream": True
            }

        else: 
            # --- OPENAI STANDARD API (including Deepseek) ---
            
            headers["Authorization"] = f"Bearer {active_config.api_key}"
            url = active_config.base_url
            if not url.endswith('/chat/completions') and 'chat/completions' not in url:
                url = url.rstrip('/') + '/chat/completions'
            
            # Standard OpenAI handling
            messages = [{"role": "system", "content": full_system_prompt}]
            if payload.history:
                messages.extend(payload.history)
            messages.append({"role": "user", "content": payload.message})

            data = {
                "model": active_config.model_name,
                "messages": messages,
                "stream": True
            }

        response = requests.post(url, headers=headers, json=data, stream=True)
        
        logger.info(f"LLM Response Status: {response.status_code}")
        logger.debug(f"LLM Response Headers: {response.headers}")

        if response.status_code != 200:
             # Try to read error message
            try:
                error_msg = response.json()
            except:
                error_msg = response.text
            logger.error(f"LLM API Error: {error_msg}")
            return api.create_response(request, {"error": f"LLM API Error ({response.status_code}): {error_msg}"}, status=400)

        # Return Streaming Response
        return StreamingHttpResponse(
            stream_generator(response, active_config.provider),
            content_type='text/event-stream'
        )

    except Exception as e:
        logger.error(f"LLM API Call Error: {e}")
        return api.create_response(request, {"error": str(e)}, status=500)

api.add_router("/chat", chat_router)
