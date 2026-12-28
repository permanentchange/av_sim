import ast
import json
import unittest
from pathlib import Path

from av_sim import workflows
from av_sim.adapters import BINDINGS
from av_sim.contracts import Step, validate
from av_sim.runtime import images

ROOT = Path(__file__).resolve().parents[1]


def spec(name):
    return json.loads((ROOT / "experiments" / f"{name}.json").read_text(encoding="utf-8"))


class PlanTests(unittest.TestCase):
    def test_examples_cover_bindings(self):
        refs = images()
        used = set()
        for name in workflows.RECIPES:
            for step in workflows.plan(spec(name)):
                used.add(step.operation)
                role = BINDINGS[step.operation].role
                if role:
                    self.assertIn(role, refs)
        self.assertEqual(used, set(BINDINGS))

    def test_reconstruction_splits_validation_and_rendering(self):
        steps = {s.name: s for s in workflows.plan(spec("real2sim"))}
        self.assertIn("projection_qa", steps["aux"].inputs)
        self.assertIn("checkpoint", steps["validate"].inputs)
        self.assertIn("resolved_config", steps["validate"].inputs)
        for modality in ("camera", "lidar"):
            self.assertEqual(steps[modality].inputs, ("scene", "scene_qa"))
        self.assertNotIn("isaac", {BINDINGS[s.operation].role for s in steps.values()})

    def test_comparison_locks_scene_and_separates_truth(self):
        steps = {s.name: s for s in workflows.plan(spec("sensor_ab"))}
        for v in ("a", "b"):
            self.assertEqual(steps[f"{v}/simulate"].inputs,
                             ("stage", "vehicle", "motion", "sensors_" + v))
            self.assertEqual(steps[f"{v}/prepare"].inputs, (f"{v}/observations", "model"))
            self.assertEqual(steps[f"{v}/infer"].inputs, (f"{v}/prepared", "model"))
            self.assertEqual(steps[f"{v}/score"].inputs,
                             (f"{v}/predictions", f"{v}/truth", "evaluation"))
        self.assertEqual(steps["compare"].inputs, ("a/metrics", "b/metrics", "evaluation"))
        self.assertEqual({BINDINGS[s.operation].role for s in steps.values()}, {"isaac", None})

    def test_missing_unknown_empty_and_duplicate_references(self):
        for change in ("missing", "unknown", "empty", "duplicate"):
            example = spec("sensor_ab")
            inputs = example["inputs"]
            if change == "missing":
                del inputs["motion"]
            elif change == "unknown":
                inputs["extra"] = "something"
            elif change == "empty":
                inputs["stage"] = " "
            else:
                inputs["sensors_a"] = inputs["sensors_b"]
            with self.subTest(change=change), self.assertRaises(ValueError):
                workflows.plan(example)

    def test_replay_needs_neither_scene_nor_truth(self):
        steps = workflows.plan(spec("replay"))
        self.assertEqual([s.operation for s in steps], ["prepare", "detect"])
        self.assertTrue(all(BINDINGS[s.operation].role is None for s in steps))

    def test_bad_edges_and_collisions(self):
        source = {"raw": "r"}
        step = Step("read", "ingest", ("raw",), ("ncore",), "")
        for first in (Step("consume", "project", ("ncore",), ("check",), ""),
                      Step("write", "ingest", ("raw",), ("raw",), ""),
                      Step("other", "ingest", ("raw",), ("ncore",), ""),
                      Step("read", "ingest", ("raw",), ("other",), "")):
            with self.subTest(first=first), self.assertRaises(ValueError):
                validate(source, (first, step))

    def test_import_boundaries(self):
        # Allow only declared dependencies, including standard library imports.
        allowed = {
            "contracts": {"dataclasses"},
            "workflows": {"contracts"},
            "adapters": {"dataclasses"},
            "runtime": {"json", "subprocess", "pathlib"},
        }
        for module, permitted in allowed.items():
            tree = ast.parse((ROOT / "av_sim" / f"{module}.py").read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    self.assertLessEqual({a.name for a in node.names}, permitted, module)
                if isinstance(node, ast.ImportFrom):
                    self.assertIn(node.module, permitted, module)
