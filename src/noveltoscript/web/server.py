"""
FastAPI web server for NovelToScript AI.

Serves the web frontend and provides REST API endpoints for:
- File upload conversion
- Text paste conversion
- SSE progress streaming
- Result download
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import (
    FileResponse,
    HTMLResponse,
    PlainTextResponse,
    StreamingResponse,
)
from fastapi.staticfiles import StaticFiles

from noveltoscript import __version__
from noveltoscript.web.task_manager import get_task_manager

logger = logging.getLogger("noveltoscript.web.server")

# Template directory
TEMPLATES_DIR = Path(__file__).parent / "templates"
STATIC_DIR = Path(__file__).parent / "static"


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""

    app = FastAPI(
        title="NovelToScript AI",
        description="AI-powered novel-to-script conversion tool — Web Frontend",
        version=__version__,
    )

    # Mount static files if the directory exists
    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    # =====================================================================
    # Page routes
    # =====================================================================

    @app.get("/", response_class=HTMLResponse)
    async def index():
        """Serve the main frontend page."""
        html_path = TEMPLATES_DIR / "index.html"
        if html_path.exists():
            return html_path.read_text(encoding="utf-8")
        return _fallback_html()

    # =====================================================================
    # API: Convert file upload
    # =====================================================================

    @app.post("/api/convert/file")
    async def convert_file(
        file: UploadFile = File(...),
        title: str = Form(""),
        author: str = Form(""),
    ):
        """Upload a novel file and start conversion.

        Accepts .txt files. Returns a task_id for tracking progress.
        """
        # Validate file
        if not file.filename:
            raise HTTPException(status_code=400, detail="No file provided")

        filename = file.filename.lower()
        if not filename.endswith((".txt", ".text", ".md", ".rst")):
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type: {file.filename}. Please upload a .txt file.",
            )

        # Read content
        content = await file.read()
        if not content:
            raise HTTPException(status_code=400, detail="File is empty")

        # Check file size (max 10MB)
        max_size = 10 * 1024 * 1024
        if len(content) > max_size:
            raise HTTPException(
                status_code=400,
                detail=f"File too large ({len(content) / 1024 / 1024:.1f} MB). Maximum is 10 MB.",
            )

        # Submit to task manager
        tm = get_task_manager()
        task_id = await tm.submit_file(
            content=content,
            filename=file.filename,
            title=title or file.filename.replace(".txt", "").replace(".md", ""),
            author=author,
        )

        return {
            "task_id": task_id,
            "status": "queued",
            "filename": file.filename,
        }

    # =====================================================================
    # API: Convert text paste
    # =====================================================================

    @app.post("/api/convert/text")
    async def convert_text(request: Request):
        """Submit pasted text for conversion.

        Expects JSON body: {"text": "...", "title": "...", "author": "..."}
        """
        try:
            body = await request.json()
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid JSON body")

        text = body.get("text", "").strip()
        if not text:
            raise HTTPException(status_code=400, detail="No text provided")

        # Quick check: reasonable minimum length
        if len(text) < 500:
            raise HTTPException(
                status_code=400,
                detail=f"Text too short ({len(text)} characters). "
                       f"Please provide at least 500 characters (about one page).",
            )

        title = body.get("title", "")
        author = body.get("author", "")

        tm = get_task_manager()
        task_id = await tm.submit_text(
            text=text,
            title=title,
            author=author,
        )

        return {
            "task_id": task_id,
            "status": "queued",
        }

    # =====================================================================
    # API: Progress stream (SSE)
    # =====================================================================

    @app.get("/api/progress/{task_id}")
    async def progress_stream(task_id: str):
        """Server-Sent Events endpoint for real-time progress updates.

        The frontend connects to this endpoint to receive stage-by-stage
        progress events during conversion.
        """
        tm = get_task_manager()
        task = tm.get_task(task_id)

        if task is None:
            raise HTTPException(status_code=404, detail="Task not found")

        async def event_generator():
            async for event in tm.get_progress_stream(task_id):
                event_name = event.event
                data_json = json.dumps(event.data, ensure_ascii=False)
                yield f"event: {event_name}\ndata: {data_json}\n\n"

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    # =====================================================================
    # API: Download result
    # =====================================================================

    @app.get("/api/download/{task_id}")
    async def download_result(task_id: str):
        """Download the generated YAML script."""
        tm = get_task_manager()
        task = tm.get_task(task_id)

        if task is None:
            raise HTTPException(status_code=404, detail="Task not found")

        if task.status == "failed":
            raise HTTPException(
                status_code=400,
                detail=f"Task failed: {task.error}",
            )

        if task.status != "completed" or task.output_path is None:
            raise HTTPException(
                status_code=425,
                detail="Task still processing — check /api/progress/{task_id}",
            )

        if not task.output_path.exists():
            raise HTTPException(status_code=404, detail="Output file not found")

        return FileResponse(
            path=str(task.output_path),
            media_type="application/x-yaml",
            filename=f"script_{task_id}.yaml",
        )

    @app.get("/api/download/{task_id}/report")
    async def download_report(task_id: str):
        """Download the processing report."""
        tm = get_task_manager()
        task = tm.get_task(task_id)

        if task is None or task.report_path is None or not task.report_path.exists():
            raise HTTPException(status_code=404, detail="Report not found")

        return FileResponse(
            path=str(task.report_path),
            media_type="text/plain",
            filename=f"script_{task_id}_report.txt",
        )

    # =====================================================================
    # API: Get script content (for preview)
    # =====================================================================

    @app.get("/api/content/{task_id}")
    async def get_content(task_id: str):
        """Get the generated script content as JSON for frontend preview.

        Returns the complete Script as structured JSON with acts, scenes,
        characters, settings, and uncertainty flags.
        """
        tm = get_task_manager()
        task = tm.get_task(task_id)

        if task is None:
            raise HTTPException(status_code=404, detail="Task not found")

        if task.status == "failed":
            raise HTTPException(
                status_code=400,
                detail=f"Task failed: {task.error}",
            )

        if task.status != "completed" or task.result is None:
            raise HTTPException(
                status_code=425,
                detail="Task still processing — check /api/progress/{task_id}",
            )

        script = task.result.script
        return {
            "task_id": task_id,
            "title": script.metadata.title,
            "author": script.metadata.author,
            "acts": script.metadata.total_acts,
            "scenes": script.metadata.total_scenes,
            "characters": [
                {
                    "id": c.id,
                    "name": c.name,
                    "aliases": c.aliases,
                    "role": c.role.value if hasattr(c.role, 'value') else str(c.role),
                    "description": c.description,
                }
                for c in script.characters
            ],
            "settings": [
                {
                    "id": s.id,
                    "name": s.name,
                    "type": s.type.value if hasattr(s.type, 'value') else str(s.type),
                    "description": s.description,
                }
                for s in script.settings
            ],
            "act_list": [
                {
                    "act_number": act.act_number,
                    "title": act.title,
                    "source_chapter": act.source_chapter,
                    "characters_present": act.characters_present,
                    "scenes": [
                        {
                            "scene_number": scene.scene_number,
                            "heading": scene.heading.text if scene.heading else None,
                            "setting_id": scene.setting_id,
                            "description": scene.description,
                            "content": [
                                _element_to_dict(el) for el in scene.content
                            ],
                            "scene_notes": scene.scene_notes,
                        }
                        for scene in act.scenes
                    ],
                }
                for act in script.acts
            ],
        }

    # =====================================================================
    # API: Task status
    # =====================================================================

    @app.get("/api/status/{task_id}")
    async def task_status(task_id: str):
        """Get the current status of a task."""
        tm = get_task_manager()
        task = tm.get_task(task_id)

        if task is None:
            raise HTTPException(status_code=404, detail="Task not found")

        response = {
            "task_id": task.task_id,
            "status": task.status,
            "title": task.title,
            "author": task.author,
        }

        if task.status == "completed" and task.result:
            s = task.result.script
            response["result"] = {
                "acts": s.metadata.total_acts,
                "scenes": s.metadata.total_scenes,
                "characters": len(s.characters),
                "settings": len(s.settings),
                "review_items": len(s.uncertainty_flags),
                "time_seconds": round(task.result.processing_time_seconds, 1),
            }

        if task.status == "failed":
            response["error"] = task.error

        return response

    # =====================================================================
    # Health check
    # =====================================================================

    @app.get("/api/health")
    async def health():
        """Health check endpoint."""
        import os
        return {
            "status": "ok",
            "version": __version__,
            "provider": "deepseek",
            "api_key_configured": bool(
                os.environ.get("DEEPSEEK_API_KEY") or
                os.environ.get("ANTHROPIC_API_KEY") or
                os.environ.get("OPENAI_API_KEY")
            ),
        }

    return app


def _element_to_dict(element) -> dict:
    """Convert a ContentElement (Action/Dialogue/Transition/Note) to a dict."""
    result = {"type": str(element.type.value) if hasattr(element.type, 'value') else str(element.type)}
    if result["type"] == "dialogue":
        result["character_id"] = getattr(element, "character_id", "")
        result["character_name"] = getattr(element, "character_name", "")
        result["line"] = getattr(element, "line", "")
        parenthetical = getattr(element, "parenthetical", None)
        if parenthetical:
            result["parenthetical"] = parenthetical
        direction = getattr(element, "direction", None)
        if direction:
            result["direction"] = direction
    elif result["type"] in ("action", "transition", "note"):
        result["text"] = getattr(element, "text", "")
        if result["type"] == "action":
            result["characters_involved"] = getattr(element, "characters_involved", [])
    return result


def _fallback_html() -> str:
    """Minimal HTML fallback if template file is missing."""
    return """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>NovelToScript AI</title>
    <style>
        body { font-family: system-ui; max-width: 800px; margin: 2rem auto; padding: 0 1rem; }
        .error { background: #fff3cd; border: 1px solid #ffc107; padding: 1rem; border-radius: 8px; }
    </style>
</head>
<body>
    <h1>NovelToScript AI</h1>
    <div class="error">
        <strong>Template not found.</strong><br>
        The frontend template file (index.html) is missing.
        Please ensure the package is installed correctly.
    </div>
</body>
</html>"""


def run_server(host: str = "0.0.0.0", port: int = 8000, reload: bool = False) -> None:
    """Run the web server (synchronous entry point for CLI)."""
    import uvicorn

    app = create_app()
    uvicorn.run(app, host=host, port=port, reload=reload, log_level="info")
