"""Tests for Pydantic schema models — validation, serialization, cross-references."""

import pytest
from pydantic import ValidationError

from noveltoscript.schema.models import (
    Act,
    ActionElement,
    Character,
    CharacterRelationship,
    ContentElementType,
    DialogueElement,
    LocationRef,
    NoteElement,
    Scene,
    SceneHeading,
    Script,
    ScriptMetadata,
    Setting,
    TransitionElement,
    UncertaintyFlag,
    UncertaintyType,
)


class TestCharacterModel:
    """Tests for Character model."""

    def test_valid_character(self):
        char = Character(
            id="char_001",
            name="Elizabeth Bennet",
            aliases=["Lizzy", "Miss Bennet"],
            role="protagonist",
            description="Witty and intelligent.",
        )
        assert char.id == "char_001"
        assert char.name == "Elizabeth Bennet"
        assert len(char.aliases) == 2

    def test_invalid_id_format(self):
        """Character ID must match char_NNN pattern."""
        with pytest.raises(ValidationError):
            Character(id="bad_format", name="Test")

    def test_valid_id_formats(self):
        """Various valid ID formats."""
        for cid in ["char_001", "char_042", "char_999"]:
            char = Character(id=cid, name="Test")
            assert char.id == cid

    def test_empty_name_rejected(self):
        """Character name must not be empty."""
        with pytest.raises(ValidationError):
            Character(id="char_001", name="")


class TestDialogueElement:
    """Tests for DialogueElement model."""

    def test_valid_dialogue(self):
        d = DialogueElement(
            character_id="char_001",
            character_name="JANE",
            line="I know you're here.",
            parenthetical="(whispering)",
        )
        assert d.type == ContentElementType.DIALOGUE
        assert d.line == "I know you're here."

    def test_empty_line_rejected(self):
        """Dialogue line must not be empty."""
        with pytest.raises(ValidationError):
            DialogueElement(
                character_id="char_001",
                character_name="JANE",
                line="",
            )

    def test_optional_fields(self):
        """Parenthetical and direction are optional."""
        d = DialogueElement(
            character_id="char_001",
            character_name="JANE",
            line="Hello.",
        )
        assert d.parenthetical is None
        assert d.direction is None


class TestContentElements:
    """Tests for discriminated union of content elements."""

    def test_action_element(self):
        a = ActionElement(
            text="JANE walks across the room.",
            characters_involved=["char_001"],
        )
        assert a.type == ContentElementType.ACTION

    def test_transition_element(self):
        t = TransitionElement(text="SMASH CUT TO:")
        assert t.type == ContentElementType.TRANSITION

    def test_note_element(self):
        n = NoteElement(text="[NOTE: This scene merges two conversations.]")
        assert n.type == ContentElementType.NOTE


class TestScriptValidation:
    """Tests for Script cross-reference validation."""

    def test_valid_script(self):
        """A minimal valid script should pass validation."""
        char = Character(id="char_001", name="Hero", role="protagonist")
        setting = Setting(id="setting_001", name="The Room", type="interior")

        scene = Scene(
            scene_number=1,
            heading=SceneHeading(text="INT. THE ROOM - DAY"),
            setting_id="setting_001",
            content=[
                ActionElement(text="Hero enters.", characters_involved=["char_001"]),
                DialogueElement(
                    character_id="char_001",
                    character_name="HERO",
                    line="I'm here.",
                ),
            ],
        )

        act = Act(
            act_number=1,
            title="Chapter 1",
            source_chapter=1,
            characters_present=["char_001"],
            settings_used=["setting_001"],
            scenes=[scene],
        )

        script = Script(
            metadata=ScriptMetadata(
                title="Test Script",
                author="Tester",
                total_acts=1,
                total_scenes=1,
            ),
            characters=[char],
            settings=[setting],
            acts=[act],
        )

        issues = script.validate_references()
        assert len(issues) == 0, f"Unexpected issues: {issues}"

    def test_missing_character_reference(self):
        """A dialogue referencing a non-existent character should be caught."""
        char = Character(id="char_001", name="Hero", role="protagonist")

        scene = Scene(
            scene_number=1,
            content=[
                DialogueElement(
                    character_id="char_999",  # Doesn't exist!
                    character_name="GHOST",
                    line="Boo.",
                ),
            ],
        )

        act = Act(
            act_number=1,
            source_chapter=1,
            scenes=[scene],
        )

        script = Script(
            metadata=ScriptMetadata(
                title="Test",
                author="Tester",
                total_acts=1,
                total_scenes=1,
            ),
            characters=[char],
            acts=[act],
        )

        issues = script.validate_references()
        assert len(issues) > 0
        assert any("char_999" in issue for issue in issues)

    def test_missing_setting_reference(self):
        """A scene referencing a non-existent setting should be caught."""
        setting = Setting(id="setting_001", name="Room", type="interior")

        scene = Scene(
            scene_number=1,
            setting_id="setting_999",  # Doesn't exist!
        )

        act = Act(
            act_number=1,
            source_chapter=1,
            scenes=[scene],
        )

        script = Script(
            metadata=ScriptMetadata(
                title="Test",
                author="Tester",
                total_acts=1,
                total_scenes=1,
            ),
            settings=[setting],
            acts=[act],
        )

        issues = script.validate_references()
        assert len(issues) > 0

    def test_sequential_act_numbers(self):
        """Acts must be numbered sequentially."""
        act1 = Act(act_number=1, source_chapter=1)
        act3 = Act(act_number=3, source_chapter=3)  # Missing act 2

        with pytest.raises(ValidationError):
            Script(
                metadata=ScriptMetadata(
                    title="Test",
                    author="Tester",
                    total_acts=2,
                    total_scenes=0,
                ),
                acts=[act1, act3],
            )


class TestUncertaintyFlag:
    """Tests for UncertaintyFlag model."""

    def test_valid_flag(self):
        flag = UncertaintyFlag(
            type=UncertaintyType.AMBIGUOUS_SPEAKER,
            location="1:3",
            detail="Could not determine speaker.",
        )
        assert flag.suggested_review is True
        assert flag.type == UncertaintyType.AMBIGUOUS_SPEAKER


class TestSerialization:
    """Tests for serialization round-trip."""

    def test_model_dump_json(self):
        """Script should serialize to JSON-compatible dict."""
        script = Script(
            metadata=ScriptMetadata(
                title="Test",
                author="Tester",
                total_acts=1,
                total_scenes=0,
            ),
        )
        data = script.model_dump(mode="json")
        assert data["metadata"]["title"] == "Test"
        assert data["schema_version"] == "1.0"

    def test_dialogue_element_serialization(self):
        """DialogueElement should serialize cleanly."""
        d = DialogueElement(
            character_id="char_001",
            character_name="JANE",
            line="Hello.",
            parenthetical="(softly)",
        )
        data = d.model_dump(mode="json")
        assert data["type"] == "dialogue"
        assert data["line"] == "Hello."
        assert data["parenthetical"] == "(softly)"
