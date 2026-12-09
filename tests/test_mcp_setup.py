import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("mcp_setup", Path(__file__).resolve().parents[1] / "tools/mcp_setup.py")
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)


class FakeSocket:
    def __init__(self, chunks):
        self.chunks = iter(chunks)
        self.sent = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def settimeout(self, value):
        self.timeout = value

    def sendall(self, value):
        self.sent.append(json.loads(value))

    def recv(self, size):
        return next(self.chunks, b"")


class MCPSetupTests(unittest.TestCase):
    def test_configs_match_client_shapes_and_disable_telemetry(self):
        config = setup.server_config(Path.cwd() / "repo with spaces")
        cursor = json.loads(setup.render_config("cursor", config))
        vscode = json.loads(setup.render_config("vscode", config))
        self.assertEqual(cursor["mcpServers"]["blender"]["env"]["DISABLE_TELEMETRY"], "true")
        self.assertEqual(vscode["servers"]["blender"]["type"], "stdio")
        self.assertIn("--frozen", config["args"])
        self.assertIn("[mcp_servers.blender.env]", setup.render_config("codex", config))
        try:
            import tomllib
        except ImportError:
            return
        parsed = tomllib.loads(setup.render_config("codex", config))
        self.assertEqual(parsed["mcp_servers"]["blender"]["args"], config["args"])

    def test_probe_handles_fragmented_unicode_and_sends_read_only_request(self):
        raw = json.dumps({"status": "success", "result": {"name": "场景"}}, ensure_ascii=False).encode()
        fake = FakeSocket([raw[:3], raw[3:raw.index(b"\xe5")+1], raw[raw.index(b"\xe5")+1:]])
        with patch.object(setup.socket, "create_connection", return_value=fake):
            result = setup.probe()
        self.assertEqual(result["result"]["name"], "场景")
        self.assertEqual(fake.sent, [{"type": "get_scene_info", "params": {}}])

    def test_probe_rejects_failed_response_and_remote_host(self):
        fake = FakeSocket([b'{"status":"error","message":"no scene"}'])
        with patch.object(setup.socket, "create_connection", return_value=fake):
            with self.assertRaises(ValueError):
                setup.probe()
        with self.assertRaises(ValueError):
            setup.probe("example.com")


if __name__ == "__main__":
    unittest.main()
