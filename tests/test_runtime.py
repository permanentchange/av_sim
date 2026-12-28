import json
import subprocess
import unittest
from unittest.mock import patch

from av_sim.runtime import images, inventory


IMAGE = json.dumps([{
    "Id": "sha256:abc",
    "RepoDigests": ["example@sha256:test"],
    "Config": {"Cmd": ["help"], "Env": ["PRIVATE=not-for-report"], "User": "1234"},
}])


class DockerTests(unittest.TestCase):
    @patch("av_sim.runtime.docker", return_value=IMAGE)
    def test_default_only_inspects_declared_images(self, docker):
        refs = images()
        result = inventory(refs)
        self.assertEqual(result["errors"], {})
        self.assertEqual([c.args for c in docker.call_args_list],
                         [("image", "inspect", ref) for ref in refs.values()])
        self.assertNotIn("PRIVATE", json.dumps(result))
        self.assertEqual(result["images"]["isaac"]["user"], "1234")

    @patch("av_sim.runtime.docker", side_effect=[IMAGE, "GPU-test, Device, 123, 2048 MiB"])
    def test_only_explicit_gpu_uses_temporary_container(self, docker):
        result = inventory({"cuda": "test"}, 3)
        self.assertEqual(result["gpu"]["host_index"], 3)
        args = docker.call_args.args
        self.assertEqual(args[0], "run")
        for flag in ("--pull=never", "--rm", "--network=none", "device=3", "sha256:abc"):
            self.assertIn(flag, args)

    @patch("av_sim.runtime.docker")
    def test_missing_cuda_skips_probe_but_reports_other_images(self, docker):
        docker.side_effect = [RuntimeError("missing"), IMAGE]
        result = inventory({"cuda": "missing", "isaac": "test"}, 0)
        self.assertEqual(result["errors"], {"cuda": "missing"})
        self.assertIn("isaac", result["images"])
        self.assertEqual(docker.call_count, 2)

    @patch("av_sim.runtime.docker")
    def test_invalid_index_does_not_touch_docker(self, docker):
        with self.assertRaises(ValueError):
            inventory(images(), -1)
        docker.assert_not_called()

    @patch("av_sim.runtime.docker")
    def test_probe_errors(self, docker):
        for output in ("", "GPU-a\nGPU-b", subprocess.TimeoutExpired("docker", 45)):
            with self.subTest(output=output):
                docker.side_effect = [IMAGE, output]
                self.assertIn("gpu", inventory({"cuda": "test"}, 1)["errors"])
