"""Behavior tests for the pilot. These fixtures never count as GPU evidence."""
import http.server
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

import pilot
import policy
import probe


class Checks(unittest.TestCase):
    def test_machine_and_budget(self):
        valid = ["Darwin", "arm64", "Apple M1 Max", 64 << 30, "26.4", 55 << 30]
        pilot.check_host(*valid)
        for index, value in enumerate(["Linux", "x86_64", "Apple M2 Max", 32 << 30, "26.3", 54 << 30]):
            other = valid.copy()
            other[index] = value
            with self.subTest(value=value), self.assertRaises(RuntimeError):
                pilot.check_host(*other)

    def test_runtime_device(self):
        device = dict(apple_gpu_family=7, device_name="Apple M1 Max", gpu_core_count=24,
                      physical_memory_bytes=64 << 30)
        plan = dict(device=device, model=dict(state_format="fp32"))
        self.assertEqual(probe.verify_host(dict(memory_plan=plan)), device)
        for key, value in (("apple_gpu_family", 8), ("gpu_core_count", 0)):
            with self.assertRaises(ValueError):
                probe.verify_host(dict(memory_plan=dict(plan, device={**device, key: value})))
        plan["model"]["state_format"] = "bf16"
        with self.assertRaises(ValueError):
            probe.verify_host(dict(memory_plan=plan))

    def test_pinned_pair(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "model.json"
            a, b = "a"*40, "b"*40
            path.write_text(json.dumps(dict(sources=dict(target=dict(repo=pilot.TARGET, revision=a),
                                                         draft=dict(repo=pilot.DRAFT, revision=b)))))
            self.assertEqual(pilot.verify_sources(path, a, b), pilot.digest(path))
            with self.assertRaises(ValueError):
                pilot.verify_sources(path, a, a)

    def test_no_false_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for name, code in (("exit", "print('PASS');exit(2)"), ("missing", "print('ok')"),
                               ("skip", "print('SKIP case');print('PASS')")):
                receipt = dict(status="INCOMPLETE", steps=[])
                with self.subTest(name=name), self.assertRaises(RuntimeError):
                    pilot.run(work, receipt, name, [sys.executable, "-c", code], 10, "PASS")
                self.assertEqual(receipt["steps"][0]["status"], "FAILED")
                self.assertTrue((work/(name+".log")).is_file())
            with self.assertRaises(subprocess.TimeoutExpired):
                pilot.run(work, receipt, "timeout", [sys.executable, "-c", "import time;time.sleep(5)"], .1)
            self.assertEqual(receipt["steps"][-1]["status"], "INTERRUPTED")
            self.assertEqual(json.loads((work/"receipt.json").read_text())["status"], "INCOMPLETE")

    def test_mutated_fixture(self):
        rows = (policy.ROOT / "dev/tests/engine/kernel_selection_golden.txt").read_bytes()
        for mutation in (rows.replace(b"9,", b"99,", 1), rows.replace(b"7,24 ", b"7,23 ")):
            with self.assertRaises(ValueError):
                policy.check_rows(mutation)

    def test_tool_contract(self):
        fn = dict(name="record_probe", arguments='{"value":"ok"}')
        call = dict(type="function", function=fn)
        body = lambda calls: dict(choices=[dict(message=dict(tool_calls=calls))])
        probe.check_call(200, body([call]))
        for calls in ([], [call, call], [dict(call, function=dict(fn, name="write"))],
                      [dict(call, function=dict(fn, arguments="{}"))]):
            with self.assertRaises(ValueError):
                probe.check_call(200, body(calls))

    def test_stream_contract(self):
        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                self.send_response(200)
                self.end_headers()
                if payload["sample"] != "empty":
                    self.wfile.write(b'data: {"choices":[{"delta":{"content":"ok"}}]}\n\n')
                if payload["sample"] != "no-usage":
                    self.wfile.write(b'data: {"usage":{"completion_tokens":2},"choices":[]}\n\n')
                if payload["sample"] != "truncated":
                    self.wfile.write(b'data: [DONE]\n\n')

        with http.server.HTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                stats = probe.generate(server.server_port, {}, dict(sample="ok"))
                self.assertEqual(stats["output_tokens"], 2)
                for sample in ("empty", "truncated", "no-usage"):
                    with self.assertRaises(ValueError):
                        probe.generate(server.server_port, {}, dict(sample=sample))
            finally:
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    unittest.main()
