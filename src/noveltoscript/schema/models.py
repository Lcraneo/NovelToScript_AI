"""
Pydantic models defining the NovelToScript AI YAML output schema.

These models are the single source of truth for the script output format.
They serve three purposes:
1. Validate LLM structured output at each pipeline stage
2. Define the YAML serialization format for the final script
3. Auto-generate SCHEMA.md documentation via schema_doc.py

Schema Version: 1.0
"""

from __future__ import annotations

import logging
from datetime import datetime
from enum import Enum
from typing import Annotated, Any, Literal, Optional

from pydantic import (
    BaseModel,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

logger = logging.getLogger(__name__)


# =============================================================================
# Enums
# =============================================================================


class CharacterRole(str, Enum):
    """The narrative role of a character in the story."""

    PROTAGONIST = "protagonist"
    ANTAGONIST = "antagonist"
    SUPPORTING = "supporting"
    MINOR = "minor"
    CAMEO = "cameo"


class SettingType(str, Enum):
    """Whether a setting is interior, exterior, or abstract/non-physical."""

    INTERIOR = "interior"
    EXTERIOR = "exterior"
    ABSTRACT = "abstract"


class ContentElementType(str, Enum):
    """The type of a script content element — determines how it is rendered."""

    ACTION = "action"
    DIALOGUE = "dialogue"
    TRANSITION = "transition"
    NOTE = "note"


class UncertaintyType(str, Enum):
    """Types of uncertainty the LLM may flag for human review."""

    AMBIGUOUS_SPEAKER = "ambiguous_speaker"
    UNCLEAR_SETTING = "unclear_setting"
    UNCERTAIN_CHAPTER_BOUNDARY = "uncertain_chapter_boundary"
    MERGED_SCENE = "merged_scene"
    LOW_CONFIDENCE_ATTRIBUTION = "low_confidence_attribution"


class RelationshipType(str, Enum):
    """The type of relationship between two characters."""

    FRIEND = "friend"
    ENEMY = "enemy"
    FAMILY = "family"
    MENTOR = "mentor"
    ROMANTIC = "romantic"
    RIVAL = "rival"
    COLLEAGUE = "colleague"
    OTHER = "other"


# =============================================================================
# Helper / reference types
# =============================================================================


class CharacterRef(BaseModel):
    """A lightweight reference to a character within a scene."""

    character_id: str = Field(
        ...,
        pattern=r"^char_\d{3}$",
        description="Stable character ID (e.g. 'char_001')",
        examples=["char_001"],
    )
    display_name: str = Field(
        ...,
        description="Character name as it appears in dialogue headers for readability",
        examples=["JANE", "MARCUS"],
    )


class LocationRef(BaseModel):
    """A reference to a scene location (act:scene pair)."""

    act: int = Field(..., ge=1, description="Act number")
    scene: int = Field(..., ge=1, description="Scene number within the act")


# =============================================================================
# Script metadata
# =============================================================================


class ScriptMetadata(BaseModel):
    """Top-level metadata about the generated script."""

    title: str = Field(
        ..., description="Title of the script (derived from novel title or user-provided)"
    )
    author: str = Field("Unknown", description="Original novel author")
    source: Optional[str] = Field(
        None, description="Original novel title or identifier"
    )
    generated_by: str = Field(
        default="NovelToScript AI v0.1.0",
        description="Tool and version that generated this script",
    )
    generation_date: datetime = Field(
        default_factory=datetime.now,
        description="ISO 8601 datetime when the script was generated",
    )
    total_acts: int = Field(..., ge=1, description="Total number of acts in the script")
    total_scenes: int = Field(..., ge=1, description="Total number of scenes across all acts")
    processing_notes: list[str] = Field(
        default_factory=list,
        description="Warnings, assumptions, and notes from the processing pipeline",
    )


# =============================================================================
# Characters
# =============================================================================


class CharacterRelationship(BaseModel):
    """A directed relationship from one character to another."""

    character_id: str = Field(
        ...,
        pattern=r"^char_\d{3}$",
        description="The ID of the related character",
    )
    type: RelationshipType = Field(
        ..., description="The type of relationship"
    )
    description: str = Field(
        "", description="Brief description of the relationship dynamics"
    )


class Character(BaseModel):
    """A character profile extracted from the novel.

    Characters are identified once and referenced by stable ID throughout the script.
    This solves the problem of name variation — "the old man", "Grandfather", and
    "Mr. Chen" all resolve to the same char_003.
    """

    id: str = Field(
        ...,
        pattern=r"^char_\d{3}$",
        description="Unique stable identifier for this character across the entire script",
        examples=["char_001"],
    )
    name: str = Field(
        ...,
        description="Canonical/primary name for the character",
        examples=["Elizabeth Bennet"],
    )
    aliases: list[str] = Field(
        default_factory=list,
        description="Nicknames, titles, epithets used in the source text (e.g. 'Lizzy', 'Miss Bennet', 'my daughter')",
    )
    role: CharacterRole = Field(
        default=CharacterRole.SUPPORTING,
        description="Narrative role of this character",
    )
    description: str = Field(
        "",
        description="Physical description, personality traits, and key characteristics extracted from text",
    )
    first_appearance: Optional[LocationRef] = Field(
        None, description="Where this character first appears (act:scene)"
    )
    relationships: list[CharacterRelationship] = Field(
        default_factory=list,
        description="Known relationships to other characters",
    )
    arc_summary: str = Field(
        "",
        description="Summary of this character's arc across the novel",
    )

    @field_validator("name")
    @classmethod
    def name_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Character name must not be empty")
        return v.strip()


# =============================================================================
# Settings
# =============================================================================


class Setting(BaseModel):
    """A location/setting extracted from the novel.

    Settings are defined once at the script level and referenced by ID in scenes.
    This enables consistent stage design notes — a warehouse that appears across
    three acts is defined once, not three times.
    """

    id: str = Field(
        ...,
        pattern=r"^setting_\d{3}$",
        description="Unique stable identifier for this setting",
        examples=["setting_001"],
    )
    name: str = Field(
        ..., description="Short name for the setting (e.g. 'Darcy''s Study')"
    )
    description: str = Field(
        "",
        description="Atmosphere, mood, key visual/details extracted from text",
    )
    type: SettingType = Field(
        default=SettingType.INTERIOR,
        description="Interior, exterior, or abstract setting",
    )
    time_period: str = Field(
        "", description="Time period if specified (e.g. 'Victorian era', '1920s')"
    )
    appearances: list[LocationRef] = Field(
        default_factory=list,
        description="All act:scene references where this setting appears",
    )


# =============================================================================
# Content elements (the core script building blocks)
# =============================================================================


class ActionElement(BaseModel):
    """An action line — describes what is happening visually on screen.

    Corresponds to standard screenplay action/description paragraphs.
    """

    type: Literal[ContentElementType.ACTION] = Field(
        default=ContentElementType.ACTION,
        description="Element type discriminator",
    )
    text: str = Field(
        ...,
        description="Action/description text in present tense, as it would appear in a screenplay",
        examples=["JANE (30s, weathered coat) picks her way through debris. Her flashlight catches a glint of metal."],
    )
    characters_involved: list[str] = Field(
        default_factory=list,
        description="Character IDs present in this action (for cross-referencing)",
    )


class DialogueElement(BaseModel):
    """A line of dialogue spoken by a character.

    Includes optional parenthetical (delivery note) and stage direction.
    """

    type: Literal[ContentElementType.DIALOGUE] = Field(
        default=ContentElementType.DIALOGUE,
        description="Element type discriminator",
    )
    character_id: str = Field(
        default="char_000",
        pattern=r"^char_\d{3}$",
        description="Stable ID of the speaking character",
    )
    character_name: str = Field(
        default="UNKNOWN",
        description="Display name for the character in the dialogue header",
        examples=["JANE"],
    )
    line: str = Field(
        default="",
        description="The spoken dialogue text (without quotes)",
        examples=["I know you're here."],
    )
    parenthetical: Optional[str] = Field(
        None,
        description="Actor direction in parentheses — subtext, emotion, or delivery note",
        examples=["(whispering, tense)"],
    )
    direction: Optional[str] = Field(
        None,
        description="Stage direction attached to this line (e.g. 'stands abruptly')",
    )

    @model_validator(mode="before")
    @classmethod
    def accept_llm_variations(cls, data: Any) -> Any:
        """Normalize common LLM output variations for dialogue fields.

        DeepSeek and other models often use 'speaker'/'text' instead of
        'character_name'/'line', and may omit 'character_id'.
        """
        if not isinstance(data, dict):
            return data

        # Map 'speaker' → 'character_name'
        if "speaker" in data and "character_name" not in data:
            data["character_name"] = data.pop("speaker")

        # Map 'text' → 'line' (for dialogue elements)
        if "text" in data and "line" not in data:
            data["line"] = data.pop("text")

        # If no character_id, set a placeholder that will be fixed in post-processing
        if "character_id" not in data:
            data["character_id"] = "char_000"

        return data

    @field_validator("line")
    @classmethod
    def line_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Dialogue line must not be empty")
        return v.strip()


class TransitionElement(BaseModel):
    """A transition between scenes — pacing and editing cues."""

    type: Literal[ContentElementType.TRANSITION] = Field(
        default=ContentElementType.TRANSITION,
        description="Element type discriminator",
    )
    text: str = Field(
        ...,
        description="Transition text (e.g. 'SMASH CUT TO:', 'FADE TO BLACK.', 'DISSOLVE TO:')",
        examples=["SMASH CUT TO:"],
    )


class NoteElement(BaseModel):
    """An adaptation note — explains a creative choice to the human editor.

    Notes are not part of the screenplay itself; they are commentary from the AI
    about why a particular adaptation decision was made (e.g., merged scenes,
    changed dialogue attribution, restructured timeline).
    """

    type: Literal[ContentElementType.NOTE] = Field(
        default=ContentElementType.NOTE,
        description="Element type discriminator",
    )
    text: str = Field(
        ...,
        description="The adaptation note text — explains a creative or structural choice",
        examples=["[NOTE: This scene merges two separate conversations from Chapter 2 for pacing.]"],
    )


# Discriminated union of all content element types
ContentElement = Annotated[
    ActionElement | DialogueElement | TransitionElement | NoteElement,
    Field(discriminator="type"),
]


# =============================================================================
# Scenes and Acts
# =============================================================================


class SceneHeading(BaseModel):
    """A scene heading (slug line) — INT./EXT. LOCATION - TIME OF DAY."""

    type: str = Field(
        default="slug_line",
        description="Heading type indicator",
    )
    text: str = Field(
        ...,
        description="Standard slug line format: INT./EXT. LOCATION - TIME OF DAY",
        examples=["INT. ABANDONED WAREHOUSE - NIGHT"],
    )

    @model_validator(mode="before")
    @classmethod
    def accept_plain_string(cls, data: Any) -> Any:
        """Accept a plain string as heading text, converting to SceneHeading."""
        if isinstance(data, str):
            return {"type": "slug_line", "text": data}
        return data


class Scene(BaseModel):
    """A single scene — the atomic narrative unit in a script.

    Each scene occurs in one location at one time, and contains an ordered
    sequence of content elements (action, dialogue, transitions, notes).
    """

    scene_number: int = Field(
        ..., ge=1, description="Scene number within the act (1-based)"
    )
    heading: Optional[SceneHeading] = Field(
        None, description="Scene heading / slug line"
    )
    setting_id: Optional[str] = Field(
        None,
        pattern=r"^setting_\d{3}$",
        description="Reference to a setting in the script-level settings list",
    )
    description: str = Field(
        "",
        description="Brief prose description of what happens in this scene (for context)",
    )
    content: list[ContentElement] = Field(
        default_factory=list,
        description="Ordered list of script content elements — the actual screenplay content",
    )
    scene_notes: list[str] = Field(
        default_factory=list,
        description="Rationale for structural/adaptation choices made in this scene",
    )


class Act(BaseModel):
    """An act — maps to one novel chapter by default.

    Contains metadata about the chapter and the scenes that comprise it.
    """

    act_number: int = Field(..., ge=1, description="Act number (1-based)")
    title: str = Field(
        "", description="Act title — typically the original chapter title or a generated one"
    )
    source_chapter: int = Field(
        ..., ge=1, description="Which novel chapter this act maps to"
    )
    summary: str = Field(
        "", description="Compressed narrative summary of this act for context"
    )
    characters_present: list[str] = Field(
        default_factory=list,
        description="Character IDs of all characters appearing in this act",
    )
    settings_used: list[str] = Field(
        default_factory=list,
        description="Setting IDs of all locations used in this act",
    )
    scenes: list[Scene] = Field(
        default_factory=list, description="Scenes in this act, in order"
    )


# =============================================================================
# Uncertainty
# =============================================================================


class UncertaintyFlag(BaseModel):
    """A non-blocking marker for something the AI was unsure about.

    Instead of silently guessing wrong, the system surfaces uncertainty so the
    human author knows exactly what to review. This builds trust — the output
    is honest about its limitations.
    """

    type: UncertaintyType = Field(
        ..., description="Category of uncertainty"
    )
    location: str = Field(
        ...,
        description="Where in the script this uncertainty applies (e.g. '1:3' for Act 1, Scene 3)",
        examples=["1:3"],
    )
    detail: str = Field(
        ..., description="What was uncertain and how the system resolved it"
    )
    suggested_review: bool = Field(
        default=True,
        description="Whether the author should review this specific item",
    )


# =============================================================================
# Top-level Script
# =============================================================================


class Script(BaseModel):
    """The complete script output — the root of the YAML document.

    This is the top-level model that contains all script data: metadata,
    character profiles, setting definitions, acts with scenes, and any
    uncertainty flags for human review.

    The YAML output is a direct serialization of this model.
    """

    # Schema version for forward compatibility
    schema_version: str = Field(
        default="1.0",
        description="Schema version — allows parsers to handle future format changes",
    )

    # Top-level sections
    metadata: ScriptMetadata = Field(
        ..., description="Script-level metadata (title, author, generation info)"
    )
    characters: list[Character] = Field(
        default_factory=list,
        description="All characters identified in the novel, with stable IDs",
    )
    settings: list[Setting] = Field(
        default_factory=list,
        description="All settings/locations, deduplicated and referenced by ID",
    )
    acts: list[Act] = Field(
        default_factory=list,
        description="Acts in order — each maps to a novel chapter",
    )
    uncertainty_flags: list[UncertaintyFlag] = Field(
        default_factory=list,
        description="Items flagged for human review — the AI's honest accounting of what it wasn't sure about",
    )

    @field_validator("acts")
    @classmethod
    def act_numbers_sequential(cls, v: list[Act]) -> list[Act]:
        """Validate that act numbers are sequential starting from 1."""
        for i, act in enumerate(v, start=1):
            if act.act_number != i:
                raise ValueError(
                    f"Acts must be sequential: expected act_number={i}, got {act.act_number}"
                )
        return v

    @model_validator(mode="after")
    def characters_present_exist(self) -> "Script":
        """Validate that all character references in acts/scenes resolve.
        
        If any character IDs are missing from the characters list, auto-create
        placeholder characters to allow the script to be generated.
        """
        char_ids = {c.id for c in self.characters}
        missing_chars: list[Character] = []
        
        for act in self.acts:
            for char_id in act.characters_present:
                if char_id not in char_ids:
                    # Auto-create missing character
                    new_char = Character(
                        id=char_id,
                        name=f"Unknown Character ({char_id})",
                        role=CharacterRole.SUPPORTING,
                        description="",
                    )
                    missing_chars.append(new_char)
                    char_ids.add(char_id)
                    logger.warning(f"Auto-created missing character: {char_id}")
            
            for scene in act.scenes:
                for element in scene.content:
                    if hasattr(element, "character_id"):
                        eid = getattr(element, "character_id")
                        if eid and eid not in char_ids:
                            # Auto-create missing character
                            new_char = Character(
                                id=eid,
                                name=getattr(element, "character_name", f"Unknown ({eid})"),
                                role=CharacterRole.SUPPORTING,
                                description="",
                            )
                            if eid not in {c.id for c in missing_chars}:
                                missing_chars.append(new_char)
                                char_ids.add(eid)
                                logger.warning(f"Auto-created missing character from dialogue: {eid}")
        
        # Add missing characters to the list
        if missing_chars:
            self.characters.extend(missing_chars)
        
        return self

    @model_validator(mode="after")
    def settings_used_exist(self) -> "Script":
        """Validate that all setting references in scenes resolve.
        
        If any setting IDs are missing, auto-create placeholder settings
        to allow the script to be generated.
        """
        setting_ids = {s.id for s in self.settings}
        missing_settings: list[Setting] = []
        
        for act in self.acts:
            for sid in act.settings_used:
                if sid not in setting_ids:
                    # Auto-create missing setting
                    new_setting = Setting(
                        id=sid,
                        name=f"Unknown Location ({sid})",
                        type=SettingType.INTERIOR,
                        description="",
                    )
                    missing_settings.append(new_setting)
                    setting_ids.add(sid)
                    logger.warning(f"Auto-created missing setting: {sid}")
            
            for scene in act.scenes:
                if scene.setting_id and scene.setting_id not in setting_ids:
                    # Auto-create missing setting
                    new_setting = Setting(
                        id=scene.setting_id,
                        name=f"Unknown Location ({scene.setting_id})",
                        type=SettingType.INTERIOR,
                        description="",
                    )
                    if scene.setting_id not in {s.id for s in missing_settings}:
                        missing_settings.append(new_setting)
                        setting_ids.add(scene.setting_id)
                        logger.warning(f"Auto-created missing setting from scene: {scene.setting_id}")
        
        # Add missing settings to the list
        if missing_settings:
            self.settings.extend(missing_settings)
        
        return self

    def validate_references(self) -> list[str]:
        """Run all cross-reference validations and return a list of issues.

        Returns an empty list if the script is fully valid.
        """
        issues: list[str] = []
        char_ids = {c.id for c in self.characters}
        setting_ids = {s.id for s in self.settings}

        # Check character references
        for act in self.acts:
            for char_id in act.characters_present:
                if char_id not in char_ids:
                    issues.append(
                        f"Act {act.act_number}: unknown character '{char_id}' in characters_present"
                    )
            for scene in act.scenes:
                for element in scene.content:
                    if hasattr(element, "character_id"):
                        eid = getattr(element, "character_id")
                        if eid not in char_ids:
                            issues.append(
                                f"Act {act.act_number} Scene {scene.scene_number}: "
                                f"unknown character '{eid}' in dialogue"
                            )

        # Check setting references
        for act in self.acts:
            for sid in act.settings_used:
                if sid not in setting_ids:
                    issues.append(
                        f"Act {act.act_number}: unknown setting '{sid}' in settings_used"
                    )
            for scene in act.scenes:
                if scene.setting_id and scene.setting_id not in setting_ids:
                    issues.append(
                        f"Act {act.act_number} Scene {scene.scene_number}: "
                        f"unknown setting '{scene.setting_id}'"
                    )

        # Check scene numbering
        for act in self.acts:
            expected = 1
            for scene in act.scenes:
                if scene.scene_number != expected:
                    issues.append(
                        f"Act {act.act_number}: expected scene_number={expected}, "
                        f"got {scene.scene_number}"
                    )
                expected += 1

        return issues


# =============================================================================
# Pipeline intermediate models (used between stages)
# =============================================================================


class ChapterBoundary(BaseModel):
    """A detected chapter boundary in the input text."""

    chapter_number: int = Field(..., ge=1, description="Chapter number (1-based)")
    title: Optional[str] = Field(None, description="Chapter title if found in text")
    start_line: int = Field(..., ge=0, description="Line index where chapter starts")
    end_line: int = Field(..., ge=0, description="Line index where chapter ends")
    raw_text: str = Field(..., description="Full chapter text")


class SceneBoundary(BaseModel):
    """A detected scene boundary within a chapter."""

    scene_number: int = Field(..., ge=1, description="Scene number within the chapter")
    chapter_number: int = Field(..., ge=1)
    start_line: int = Field(..., ge=0)
    end_line: int = Field(..., ge=0)
    raw_text: str = Field(..., description="Full scene text")


class CharacterExtraction(BaseModel):
    """LLM structured output for character extraction (Stage 2)."""

    name: str = Field(default="Unnamed Character")
    aliases: list[str] = Field(default_factory=list)
    role: CharacterRole = CharacterRole.SUPPORTING
    description: str = ""
    relationships: list[CharacterRelationship] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def normalize_llm_output(cls, data: Any) -> Any:
        """Normalize common LLM output variations for character extraction."""
        if not isinstance(data, dict):
            return data
        # Handle missing name
        if not data.get("name") or not str(data.get("name")).strip():
            data["name"] = "Unnamed Character"
        return data


class CharacterExtractionList(BaseModel):
    """Wrapper model for LLM to return multiple character extractions."""

    characters: list[CharacterExtraction] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def normalize_llm_output(cls, data: Any) -> Any:
        """Handle LLM returning a bare list or single object instead of wrapped format."""
        if isinstance(data, list):
            return {"characters": data}
        if isinstance(data, dict) and "characters" not in data:
            # LLM returned a single character object — wrap it
            if "name" in data:
                return {"characters": [data]}
        return data


class SettingExtraction(BaseModel):
    """LLM structured output for setting extraction (Stage 3)."""

    name: str
    description: str = ""
    type: SettingType = SettingType.INTERIOR
    time_period: str = ""


class SettingExtractionList(BaseModel):
    """Wrapper model for LLM to return multiple setting extractions."""

    settings: list[SettingExtraction] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def normalize_llm_output(cls, data: Any) -> Any:
        """Handle LLM returning a bare list or single object instead of wrapped format."""
        if isinstance(data, list):
            return {"settings": data}
        if isinstance(data, dict) and "settings" not in data:
            if "name" in data:
                return {"settings": [data]}
        return data


class SceneBreakdown(BaseModel):
    """LLM structured output for scene breakdown (Stage 4)."""

    scene_number: int = Field(..., ge=1)
    heading_text: str = Field("", description="Proposed slug line")
    setting_name: str = Field("", description="Location name for dedup matching")
    characters_present_names: list[str] = Field(default_factory=list)
    summary: str = Field("", description="What happens in this scene")


class SceneBreakdownList(BaseModel):
    """Wrapper model for LLM to return multiple scene breakdowns."""

    scenes: list[SceneBreakdown] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def normalize_llm_output(cls, data: Any) -> Any:
        """Handle LLM returning a bare list or single object instead of wrapped format."""
        if isinstance(data, list):
            return {"scenes": data}
        if isinstance(data, dict) and "scenes" not in data:
            if "scene_number" in data or "heading_text" in data:
                return {"scenes": [data]}
        return data


class ScriptContentOutput(BaseModel):
    """LLM structured output for script generation (Stage 5)."""

    heading: Optional[SceneHeading] = None
    description: str = ""
    content: list[ContentElement] = Field(default_factory=list)
    scene_notes: list[str] = Field(default_factory=list)
    uncertainty_flags: list[UncertaintyFlag] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def normalize_llm_output(cls, data: Any) -> Any:
        """Normalize common LLM output variations to match the Pydantic schema.

        Handles:
        - heading as plain string → SceneHeading object
        - dialogue with speaker/text → character_name/line
        - standalone parenthetical elements → merged into preceding dialogue
        - uncertainty_flags with alternate field names
        """
        if not isinstance(data, dict):
            return data

        # Normalize heading: plain string → {type: "slug_line", text: string}
        if isinstance(data.get("heading"), str):
            data["heading"] = {"type": "slug_line", "text": data["heading"]}

        # Normalize content elements
        if "content" in data and isinstance(data["content"], list):
            normalized_content = []

            for elem in data["content"]:
                if not isinstance(elem, dict):
                    normalized_content.append(elem)
                    continue

                elem_type = elem.get("type", "")

                # Handle standalone parenthetical — merge into PREVIOUS dialogue
                if elem_type == "parenthetical":
                    parenthetical_text = elem.get("text", "")
                    # Find the most recent dialogue element and attach to it
                    for prev in reversed(normalized_content):
                        if isinstance(prev, dict) and prev.get("type") == "dialogue":
                            if "parenthetical" not in prev or not prev.get("parenthetical"):
                                prev["parenthetical"] = parenthetical_text
                            break
                    continue

                # Map dialogue field names
                if elem_type == "dialogue":
                    if "speaker" in elem and "character_name" not in elem:
                        elem["character_name"] = elem.pop("speaker")
                    if "text" in elem and "line" not in elem:
                        elem["line"] = elem.pop("text")
                    if "character_id" not in elem:
                        elem["character_id"] = "char_000"

                # Handle transition elements with alternate field names
                if elem_type == "transition":
                    if "text" not in elem and "description" in elem:
                        elem["text"] = elem.pop("description")

                normalized_content.append(elem)

            data["content"] = normalized_content

        # Normalize uncertainty_flags — common LLM variations
        if "uncertainty_flags" in data and isinstance(data["uncertainty_flags"], list):
            normalized_flags = []
            for flag in data["uncertainty_flags"]:
                if not isinstance(flag, dict):
                    continue
                # Map common field name variations
                if "type" not in flag and "category" in flag:
                    flag["type"] = flag.pop("category")
                if "location" not in flag and "element_index" in flag:
                    flag["location"] = str(flag.pop("element_index"))
                if "detail" not in flag and "reason" in flag:
                    flag["detail"] = flag.pop("reason")
                if "detail" not in flag and "note" in flag:
                    flag["detail"] = flag.pop("note")
                # Ensure required fields have defaults
                if "type" not in flag:
                    flag["type"] = "low_confidence_attribution"
                if "location" not in flag:
                    flag["location"] = "?"
                if "detail" not in flag:
                    flag["detail"] = "No detail provided"
                normalized_flags.append(flag)
            data["uncertainty_flags"] = normalized_flags

        return data
