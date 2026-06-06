"""
Custom validation logic for script output.

Validates cross-references, structural integrity, and content quality
of generated scripts before they are serialized to YAML.
"""

from __future__ import annotations

from noveltoscript.schema.models import Script


class ScriptValidator:
    """Validates a generated Script for structural integrity."""

    def __init__(self, script: Script):
        self.script = script
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def validate(self) -> tuple[list[str], list[str]]:
        """Run all validations.

        Returns:
            (errors, warnings) tuple. Errors indicate structural problems;
            warnings indicate potential quality issues worth reviewing.
        """
        self.errors = []
        self.warnings = []

        self._check_references()
        self._check_numbering()
        self._check_content_completeness()
        self._check_character_usage()
        self._check_setting_usage()

        return self.errors, self.warnings

    def _check_references(self) -> None:
        """Validate all cross-references resolve."""
        char_ids = {c.id for c in self.script.characters}
        setting_ids = {s.id for s in self.script.settings}

        for act in self.script.acts:
            act_ref = f"Act {act.act_number}"

            # Characters present
            for cid in act.characters_present:
                if cid not in char_ids:
                    self.warnings.append(
                        f"{act_ref}: character '{cid}' in characters_present not in script characters list"
                    )

            # Settings used
            for sid in act.settings_used:
                if sid not in setting_ids:
                    self.warnings.append(
                        f"{act_ref}: setting '{sid}' in settings_used not in script settings list"
                    )

            # Content elements
            for scene in act.scenes:
                scene_ref = f"{act_ref} Scene {scene.scene_number}"
                if scene.setting_id and scene.setting_id not in setting_ids:
                    self.warnings.append(
                        f"{scene_ref}: setting '{scene.setting_id}' not found"
                    )
                for element in scene.content:
                    if hasattr(element, "character_id"):
                        eid = getattr(element, "character_id")
                        if eid not in char_ids:
                            self.errors.append(
                                f"{scene_ref}: dialogue references unknown character '{eid}'"
                            )

    def _check_numbering(self) -> None:
        """Validate sequential scene numbering within acts."""
        for act in self.script.acts:
            for i, scene in enumerate(act.scenes, start=1):
                if scene.scene_number != i:
                    self.errors.append(
                        f"Act {act.act_number}: scene numbering mismatch — "
                        f"expected {i}, got {scene.scene_number}"
                    )

    def _check_content_completeness(self) -> None:
        """Warn about potentially incomplete content."""
        for act in self.script.acts:
            for scene in act.scenes:
                if not scene.content:
                    self.warnings.append(
                        f"Act {act.act_number} Scene {scene.scene_number}: no content elements"
                    )
                if not scene.heading:
                    self.warnings.append(
                        f"Act {act.act_number} Scene {scene.scene_number}: missing heading/slug line"
                    )

    def _check_character_usage(self) -> None:
        """Warn about characters that are defined but never appear."""
        char_ids = {c.id for c in self.script.characters}
        used_ids: set[str] = set()

        for act in self.script.acts:
            used_ids.update(act.characters_present)
            for scene in act.scenes:
                for element in scene.content:
                    if hasattr(element, "character_id"):
                        used_ids.add(getattr(element, "character_id"))

        unused = char_ids - used_ids
        for cid in unused:
            char = next(c for c in self.script.characters if c.id == cid)
            self.warnings.append(
                f"Character '{char.name}' ({cid}) is defined but never used in any scene"
            )

    def _check_setting_usage(self) -> None:
        """Warn about settings that are defined but never used."""
        setting_ids = {s.id for s in self.script.settings}
        used_ids: set[str] = set()

        for act in self.script.acts:
            used_ids.update(act.settings_used)
            for scene in act.scenes:
                if scene.setting_id:
                    used_ids.add(scene.setting_id)

        unused = setting_ids - used_ids
        for sid in unused:
            setting = next(s for s in self.script.settings if s.id == sid)
            self.warnings.append(
                f"Setting '{setting.name}' ({sid}) is defined but never used"
            )


def validate_script(script: Script) -> tuple[bool, list[str], list[str]]:
    """Convenience function: validate a script and return results.

    Returns:
        (is_valid, errors, warnings) tuple.
    """
    validator = ScriptValidator(script)
    errors, warnings = validator.validate()
    return len(errors) == 0, errors, warnings
