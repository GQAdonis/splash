"""Local HTTP behavior check. No real tool is registered or executed."""
import http.client
import json
import sys
import time
from pathlib import Path


def generate(port, headers, body):
    client = http.client.HTTPConnection("127.0.0.1", port, timeout=180)
    start = time.monotonic()
    first = None
    pieces, tokens, done = [], 0, False
    try:
        client.request("POST", "/v1/chat/completions", json.dumps(
            dict(body, stream=True, stream_options={"include_usage": True})), headers)
        response = client.getresponse()
        if response.status != 200:
            raise ValueError(f"HTTP {response.status}")
        for line in response:
            if not line.startswith(b"data:"):
                continue
            data = line[5:].strip()
            if data == b"[DONE]":
                done = True
                break
            event = json.loads(data)
            if "error" in event:
                raise ValueError("stream error")
            if event.get("usage"):
                tokens = event["usage"]["completion_tokens"]
            for choice in event.get("choices", []):
                piece = choice.get("delta", {}).get("content")
                if piece:
                    if first is None:
                        first = time.monotonic()
                    pieces.append(piece)
    finally:
        client.close()
    elapsed = time.monotonic() - start
    if not done or not "".join(pieces).strip() or tokens <= 0:
        raise ValueError("incomplete stream, empty output or missing usage")
    return dict(first_content_s=first-start, wall_s=elapsed, output_tokens=tokens,
                end_to_end_output_tps=tokens/elapsed)


def check_call(code, result):
    calls = result["choices"][0]["message"].get("tool_calls", [])
    if code != 200 or len(calls) != 1 or calls[0]["type"] != "function":
        raise ValueError("expected one tool call")
    fn = calls[0]["function"]
    if fn["name"] != "record_probe" or json.loads(fn["arguments"]) != {"value": "ok"}:
        raise ValueError("wrong tool or arguments")


def verify_host(status):
    plan = status["memory_plan"]
    device = plan["device"]
    if (device["apple_gpu_family"] != 7 or "M1 Max" not in device["device_name"]
            or device["gpu_core_count"] not in (24, 32)
            or device["physical_memory_bytes"] != 64 << 30
            or plan["model"]["state_format"] != "fp32"):
        raise ValueError("unexpected hardware or state format")
    return device


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from dev.tests import smoke_real as smoke
    options = smoke.parse_args(sys.argv[2:])
    smoke.hold_model_root(options)
    with smoke.serving(options) as server:
        port, model = server.port, options.model
        original = smoke.runtime_status(port)
        device = verify_host(original)
        prompt = smoke.chat_body(model, "Write a small Python function for a stable merge "
                                  "of two sorted integer lists, with two tests.", max_completion_tokens=256)
        samples = [generate(port, smoke.request_headers(True), prompt) for _ in range(2)]
        code, result = smoke.request(port, "POST", "/v1/chat/completions",
            smoke.chat_body(model, "Call record_probe with value ok.", tools=[smoke.PROBE_TOOL],
                tool_choice={"type": "function", "function": {"name": "record_probe"}},
                max_completion_tokens=96), timeout=180)
        check_call(code, result)
        status = smoke.runtime_status(port)
        smoke.validate_status(status, "int8")
        verify_host(status)
        if status["requests"]["failed"] > original["requests"]["failed"]:
            raise ValueError("request failure during pilot")
        record = dict(device=device, identity=status["identity"], state_format="fp32",
                      context=status["maximum_context_tokens"], tool_call="PASS",
                      first=samples[0], repeat=samples[1], memory_pressure=status["memory_pressure"],
                      thermal=status["thermal_state"], model_timing=status["model_timing"])
    Path(sys.argv[1]).write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    main()
