from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional
import os
from .core_engine import SmartHollowEngine

app = FastAPI(title="Smart-Hollow Editing API")
engine = SmartHollowEngine()

class ReadRequest(BaseModel):
    filepath: str
    query: Optional[str] = None

class ExpandRequest(BaseModel):
    filepath: str
    block_id: str

class EditItem(BaseModel):
    filepath: str
    block_id: str
    new_code: str

class BatchEditRequest(BaseModel):
    edits: list[EditItem]

class SearchRequest(BaseModel):
    query: str
    top_k: Optional[int] = 5

class IndexRequest(BaseModel):
    directory_path: str

@app.post("/read_file", summary="Read file with semantic hollowing", description="Reads a file and returns a Smart Hollow view where relevant code blocks are expanded based on the query and others are hidden.")
async def read_file(req: ReadRequest):
    view = engine.render_smart_view(req.filepath, req.query)
    
    # Calculate efficiency stats
    original_size = len(engine.file_contents.get(req.filepath, ""))
    hollowed_size = len(view)
    reduction = ((original_size - hollowed_size) / original_size * 100) if original_size > 0 else 0
    
    return {
        "smart_content": view,
        "efficiency": {
            "original_chars": original_size,
            "hollowed_chars": hollowed_size,
            "reduction_percent": round(reduction, 1)
        }
    }
@app.post("/search_project", summary="Search across the entire project", description="Ranks all indexed code blocks across all files against the query and returns the most relevant ones.")
async def search_project(req: SearchRequest):
    results = engine.search_project(req.query, req.top_k)
    return {"search_results": results}

@app.post("/index_project", summary="Index all files in a directory", description="Recursively indexes all Python files in the specified directory.")
async def index_project(req: IndexRequest):
    count = engine.index_project(req.directory_path)
    return {"message": f"Successfully indexed {count} files."}

@app.post("/expand_block", summary="Manually expand a code block", description="Explicitly expands a specific block by its ID, bypassing the semantic auto-expansion logic.")
async def expand_block(req: ExpandRequest):
    view = engine.expand_block(req.filepath, req.block_id)
    return {"smart_content": view}

@app.post("/dependency_view", summary="Get dependency-sliced view", description="Uses semantic search to find the target, then applies dataflow analysis to show only lines that are dependencies of or depend on the target.")
async def dependency_view(req: ReadRequest):
    if not req.query:
        raise HTTPException(status_code=400, detail="Query is required for dependency view")
    result = engine.render_dependency_view(req.filepath, req.query)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    
    # Add efficiency stats
    original_size = len(engine.file_contents.get(req.filepath, ""))
    sliced_size = len(result.get("sliced_content", ""))
    reduction = ((original_size - sliced_size) / original_size * 100) if original_size > 0 else 0
    
    result["efficiency"] = {
        "original_chars": original_size,
        "sliced_chars": sliced_size,
        "reduction_percent": round(reduction, 1)
    }
    return result
@app.post("/edit_blocks", summary="edit_blocks", description="Surgically replaces the content of multiple code blocks across multiple files in a single tool call. Supports 'Recursive Stitching' placeholder tags.")
async def edit_blocks(req: BatchEditRequest):
    # Convert Pydantic models to dicts for the engine
    edit_dicts = [e.dict() for e in req.edits]
    success, message = engine.apply_edits(edit_dicts)
    if not success:
        raise HTTPException(status_code=400, detail=message)
    return {"message": message}

@app.get("/health")
async def health():
    return {"status": "ok"}
