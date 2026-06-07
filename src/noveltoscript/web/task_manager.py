"""
Async task manager for web-based conversion.

Manages background conversion tasks with real-time progress tracking
via asyncio queues. Each task runs the full 6-stage pipeline and
emits progress events that are streamed to the frontend via SSE.
"""

from __future__ import annotations

import asyncio
import logging
import tempfile
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, AsyncIterator, Optional

from noveltoscript.config.settings import Settings, get_settings
from noveltoscript.pipeline.orchestrator import PipelineOrchestrator, PipelineResult
from noveltoscript.parsing.text_cleaner import clean_text
from noveltoscript.parsing.chapter_splitter import detect_chapters
from noveltoscript.parsing.chunker import estimate_tokens
from noveltoscript.schema.models import ChapterBoundary
from noveltoscript.utils.file_io import write_file

logger = logging.getLogger("noveltoscript.web.task_manager")


# =============================================================================
# Progress event types
# =============================================================================


@dataclass
class ProgressEvent:
    """A progress update emitted during pipeline execution."""

    event: str  # "stage_start", "stage_progress", "stage_complete", "pipeline_complete", "error"
    data: dict[str, Any] = field(default_factory=dict)


@dataclass
class TaskState:
    """The state of a single conversion task."""

    task_id: str
    status: str = "queued"  # queued → running → completed | failed
    title: str = ""
    author: str = ""
    progress_events: list[ProgressEvent] = field(default_factory=list)
    result: Optional[PipelineResult] = None
    error: Optional[str] = None
    output_path: Optional[Path] = None
    report_path: Optional[Path] = None
    # Queue for streaming progress to SSE clients
    queue: asyncio.Queue[ProgressEvent] = field(default_factory=asyncio.Queue)


class TaskManager:
    """Manages async conversion tasks with progress tracking.

    Tasks are submitted via submit_file() or submit_text() and run
    as background asyncio tasks. Progress events are pushed to a
    queue that SSE endpoints consume.
    """

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.tasks: dict[str, TaskState] = {}
        self._output_dir = Path(self.settings.output.output_dir)

    async def submit_file(
        self,
        content: bytes,
        filename: str,
        title: str = "",
        author: str = "",
    ) -> str:
        """Submit a file upload for conversion.

        Args:
            content: Raw file bytes.
            filename: Original filename.
            title: Optional script title.
            author: Optional author name.

        Returns:
            task_id for tracking progress and retrieving results.
        """
        task_id = str(uuid.uuid4())[:8]

        # Decode content
        text = content.decode("utf-8", errors="replace")

        # Save to temp file for the pipeline
        tmp_path = Path(tempfile.gettempdir()) / f"noveltoscript_{task_id}.txt"
        write_file(tmp_path, text)

        task = TaskState(task_id=task_id, title=title or filename, author=author)
        self.tasks[task_id] = task

        # Start background processing
        asyncio.create_task(self._run_pipeline(task_id, tmp_path, title, author))

        return task_id

    async def submit_text(
        self,
        text: str,
        title: str = "",
        author: str = "",
    ) -> str:
        """Submit pasted text for conversion.

        Args:
            text: The novel text content.
            title: Optional script title.
            author: Optional author name.

        Returns:
            task_id for tracking progress and retrieving results.
        """
        task_id = str(uuid.uuid4())[:8]

        # Save to temp file for the pipeline
        tmp_path = Path(tempfile.gettempdir()) / f"noveltoscript_{task_id}.txt"
        write_file(tmp_path, text)

        task = TaskState(task_id=task_id, title=title or "Pasted Text", author=author)
        self.tasks[task_id] = task

        # Start background processing
        asyncio.create_task(self._run_pipeline(task_id, tmp_path, title, author))

        return task_id

    async def _run_pipeline(
        self,
        task_id: str,
        input_path: Path,
        title: str,
        author: str,
    ) -> None:
        """Run the conversion pipeline in the background."""
        task = self.tasks.get(task_id)
        if task is None:
            return

        task.status = "running"

        try:
            # Emit initial progress
            await self._emit(task, "stage_start", {
                "stage": 0,
                "name": "Starting pipeline...",
                "total_stages": 6,
            })

            # Run quick local analysis first (no LLM)
            raw_text = input_path.read_text(encoding="utf-8")
            cleaned = clean_text(raw_text)
            chapters = detect_chapters(cleaned)
            token_count = estimate_tokens(cleaned)

            await self._emit(task, "stage_complete", {
                "stage": 0,
                "name": "Input Analysis",
                "result": f"Detected {len(chapters)} chapters, ~{token_count:,} tokens",
            })

            # 如果没有检测到章节，自动创建一个默认章节
            if len(chapters) == 0:
                chapters = [ChapterBoundary(chapter_number=1, title="第一章", start_line=0)]
            elif len(chapters) == 1:
                await self._emit(task, "warning", {
                    "stage": 0,
                    "message": f"Only 1 chapter detected. Proceeding with single chapter conversion.",
                })

            # Run the pipeline with progress hooks
            # The PipelineOrchestrator has built-in progress, so we wrap it
            orchestrator = _ProgressTrackingOrchestrator(
                settings=self.settings,
                task=task,
                emit_fn=self._emit,
            )

            result = await orchestrator.run(
                input_path=input_path,
                title=title or "Untitled",
                author=author or "Unknown",
            )

            # Save output
            self._output_dir.mkdir(parents=True, exist_ok=True)
            output_path = self._output_dir / f"script_{task_id}.yaml"
            report_path = self._output_dir / f"script_{task_id}_report.txt"

            from noveltoscript.output.yaml_writer import write_script_yaml, write_processing_report

            write_script_yaml(result.script, output_path)
            write_processing_report(
                output_path=report_path,
                script=result.script,
                processing_time_seconds=result.processing_time_seconds,
                cache_stats=result.cache_stats,
                warnings=result.warnings,
            )

            task.result = result
            task.output_path = output_path
            task.report_path = report_path
            task.status = "completed"

            await self._emit(task, "pipeline_complete", {
                "task_id": task_id,
                "acts": result.script.metadata.total_acts,
                "scenes": result.script.metadata.total_scenes,
                "characters": len(result.script.characters),
                "settings": len(result.script.settings),
                "time": round(result.processing_time_seconds, 1),
            })

        except Exception as e:
            logger.exception(f"Task {task_id} failed")
            task.status = "failed"
            task.error = str(e)
            await self._emit(task, "error", {
                "stage": -1,
                "message": f"Pipeline failed: {e}",
            })

        finally:
            # Clean up temp file
            try:
                input_path.unlink(missing_ok=True)
            except OSError:
                pass

    async def _emit(self, task: TaskState, event: str, data: dict[str, Any]) -> None:
        """Emit a progress event to the task's queue."""
        pe = ProgressEvent(event=event, data=data)
        task.progress_events.append(pe)
        await task.queue.put(pe)

    async def get_progress_stream(
        self, task_id: str
    ) -> AsyncIterator[ProgressEvent]:
        """Get an async iterator of progress events for a task.

        Replays past events, then yields new ones as they arrive.
        """
        task = self.tasks.get(task_id)
        if task is None:
            yield ProgressEvent(event="error", data={"message": "Task not found"})
            return

        # Replay all past events
        for event in task.progress_events:
            yield event

        # Stream new events
        while task.status in ("queued", "running"):
            try:
                event = await asyncio.wait_for(task.queue.get(), timeout=30.0)
                yield event
            except asyncio.TimeoutError:
                # Send a heartbeat to keep the connection alive
                yield ProgressEvent(event="heartbeat", data={})

        # Send any final events that arrived after completion
        while not task.queue.empty():
            yield await task.queue.get()

    def get_task(self, task_id: str) -> TaskState | None:
        """Get a task by ID."""
        return self.tasks.get(task_id)

    def cleanup_old_tasks(self, max_age_seconds: float = 3600.0) -> int:
        """Remove completed/failed tasks older than max_age_seconds."""
        import time
        # Simple cleanup: remove all completed tasks
        # In production, track timestamps per task
        to_remove = [
            tid for tid, t in self.tasks.items()
            if t.status in ("completed", "failed")
        ]
        for tid in to_remove:
            del self.tasks[tid]
        return len(to_remove)


# =============================================================================
# Progress-tracking orchestrator wrapper
# =============================================================================


class _ProgressTrackingOrchestrator(PipelineOrchestrator):
    """Orchestrator subclass that emits progress events during execution."""

    def __init__(self, settings, task: TaskState, emit_fn):
        super().__init__(settings)
        self._task = task
        self._emit_fn = emit_fn
        self._stage_map = {
            "parse": 1,
            "characters": 2,
            "settings": 3,
            "scenes": 4,
            "script": 5,
            "assemble": 6,
        }

    async def run(self, input_path, title, author):
        """Run pipeline with progress tracking."""
        # This mirrors PipelineOrchestrator.run() but emits SSE events
        import time
        start_time = time.time()
        processing_notes: list[str] = []
        warnings: list[str] = []

        # Stage 1: Parse
        await self._emit_fn(self._task, "stage_start", {
            "stage": 1, "name": "Parsing & Chapter Detection", "total_stages": 6,
        })
        parse_result = await self._run_stage_1(input_path)
        processing_notes.extend(parse_result.warnings)
        await self._emit_fn(self._task, "stage_complete", {
            "stage": 1, "name": "Parsing",
            "result": f"Detected {parse_result.total_chapters} chapters",
        })

        # Stage 2: Character Extraction
        await self._emit_fn(self._task, "stage_start", {
            "stage": 2, "name": "Character Extraction", "total_stages": 6,
        })
        from noveltoscript.pipeline.stage_02_characters import run_stage_characters
        char_result = await run_stage_characters(
            chapters=parse_result.chapters,
            llm_client=self.llm_client,
            concurrency=self.settings.concurrency,
        )
        await self._emit_fn(self._task, "stage_complete", {
            "stage": 2, "name": "Characters",
            "result": f"Extracted {len(char_result.characters)} characters",
        })

        # Stage 3: Setting Extraction
        await self._emit_fn(self._task, "stage_start", {
            "stage": 3, "name": "Setting Extraction", "total_stages": 6,
        })
        from noveltoscript.pipeline.stage_03_settings import run_stage_settings
        setting_result = await run_stage_settings(
            chapters=parse_result.chapters,
            characters=char_result.characters,
            llm_client=self.llm_client,
            concurrency=self.settings.concurrency,
        )
        await self._emit_fn(self._task, "stage_complete", {
            "stage": 3, "name": "Settings",
            "result": f"Identified {len(setting_result.settings)} settings",
        })

        # Stage 4: Scene Breakdown
        await self._emit_fn(self._task, "stage_start", {
            "stage": 4, "name": "Scene Breakdown", "total_stages": 6,
        })
        from noveltoscript.pipeline.stage_04_scenes import run_stage_scenes
        scene_bd_result = await run_stage_scenes(
            chapters=parse_result.chapters,
            characters=char_result.characters,
            settings=setting_result.settings,
            llm_client=self.llm_client,
            concurrency=self.settings.concurrency,
        )
        await self._emit_fn(self._task, "stage_complete", {
            "stage": 4, "name": "Scenes",
            "result": f"Broke into {scene_bd_result.total_scenes} scenes",
        })

        # Stage 5: Script Generation
        await self._emit_fn(self._task, "stage_start", {
            "stage": 5, "name": "Script Generation", "total_stages": 6,
        })
        from noveltoscript.pipeline.stage_05_script import run_stage_script
        script_result = await run_stage_script(
            chapters=parse_result.chapters,
            scenes_breakdown=scene_bd_result.scenes_by_chapter,
            characters=char_result.characters,
            settings=setting_result.settings,
            llm_client=self.llm_client,
            concurrency=self.settings.concurrency,
        )
        await self._emit_fn(self._task, "stage_complete", {
            "stage": 5, "name": "Generation",
            "result": f"Generated {script_result.total_scenes} scene scripts",
        })

        # Stage 6: Assembly
        await self._emit_fn(self._task, "stage_start", {
            "stage": 6, "name": "Assembly & Validation", "total_stages": 6,
        })
        from noveltoscript.pipeline.stage_06_assemble import run_stage_assemble
        assembly_result = await run_stage_assemble(
            title=title,
            author=author,
            source=None,
            chapters=parse_result.chapters,
            characters=char_result.characters,
            settings=setting_result.settings,
            scenes_by_chapter=script_result.scenes_by_chapter,
            uncertainty_flags=script_result.uncertainty_flags,
            processing_notes=processing_notes,
        )
        await self._emit_fn(self._task, "stage_complete", {
            "stage": 6, "name": "Assembly",
            "result": f"Assembled {assembly_result.script.metadata.total_scenes} scenes",
        })

        elapsed = time.time() - start_time
        from noveltoscript.pipeline.orchestrator import PipelineResult as PR
        return PR(
            script=assembly_result.script,
            processing_time_seconds=elapsed,
            token_usage={},
            cache_stats=self.llm_client.get_cache_stats(),
            warnings=warnings,
        )

    async def _run_stage_1(self, input_path):
        """Local parse stage — no LLM."""
        from noveltoscript.pipeline.stage_01_parse import run_stage_parse
        return await run_stage_parse(input_path, self.settings)


# Global task manager instance
_task_manager: Optional[TaskManager] = None


def get_task_manager() -> TaskManager:
    """Get the global task manager singleton."""
    global _task_manager
    if _task_manager is None:
        _task_manager = TaskManager()
    return _task_manager
