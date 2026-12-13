"""Unit coverage for the optional 26.4 server smoke-test probe."""

from __future__ import annotations

import unittest

from tools.audit import audit_build
from tools.loot import clear_tables, register_tables
from tools.server_smoke import SMOKE_TABLE, build_probe


class ServerSmokeProbeTests(unittest.TestCase):
    def setUp(self) -> None:
        register_tables([SMOKE_TABLE])

    def tearDown(self) -> None:
        clear_tables()

    def test_probe_contains_supported_decorations(self) -> None:
        probe = build_probe()
        self.assertEqual(probe.name, "smoke_probe")
        self.assertEqual(probe.entity_count, 11)
        ids = {entity.entity_id for entity in probe.entities}
        self.assertEqual(
            ids,
            {
                "minecraft:item_frame",
                "minecraft:glow_item_frame",
                "minecraft:armor_stand",
                "minecraft:item_display",
                "minecraft:text_display",
                "minecraft:block_display",
                "minecraft:painting",
                "minecraft:cushion",
                "minecraft:mannequin",
            },
        )
        self.assertTrue(
            all(
                "block_pos" in entity.nbt
                for entity in probe.entities
                if entity.entity_id
                in {
                    "minecraft:item_frame",
                    "minecraft:glow_item_frame",
                    "minecraft:painting",
                    "minecraft:cushion",
                }
            )
        )

    def test_probe_passes_structural_audit(self) -> None:
        report = audit_build(build_probe())
        self.assertTrue(report.passed, [issue.message for issue in report.errors])
        self.assertEqual(report.stats["entities"], 11)


if __name__ == "__main__":
    unittest.main()
