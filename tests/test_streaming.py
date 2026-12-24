"""Streaming, tool-call reconstruction and task-deadline regressions."""

import dataclasses
import json
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from llm_bench.agents import builtin, streaming
from llm_bench.agents.base import Limits
from llm_bench.models import ModelDef
from llm_bench.runs import invalid_reason
from llm_bench.sandbox import Workspace
from tests.test_builtin import Recorder


def chunk(delta, finish=None):
    return {"choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}


class StreamingTest(unittest.TestCase):
    def endpoint(self, frames, delay=0, stall=0, reject_usage=False, content_type=True):
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                requests.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
                if reject_usage and "stream_options" in requests[-1]:
                    self.send_response(400)
                    self.end_headers()
                    self.wfile.write(b'{"error":"stream_options is unsupported"}')
                    return
                self.send_response(200)
                if content_type:
                    self.send_header('Content-Type', 'text/event-stream; charset=utf-8')
                self.end_headers()
                try:
                    for frame in frames:
                        if delay:
                            time.sleep(delay)
                        payload = frame if isinstance(frame, str) else json.dumps(frame)
                        self.wfile.write(f'data: {payload}\n\n'.encode())
                        self.wfile.flush()
                    if stall:
                        time.sleep(stall)
                except OSError:
                    pass

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return ModelDef('fake', f'http://127.0.0.1:{server.server_port}/v1', 'fake'), requests

    def test_chat_keeps_active_stream_alive_and_assembles_tool_call(self):
        frames = [
            chunk({'reasoning_content': 'Think '}),
            chunk({'reasoning_content': 'carefully.'}),
            chunk({'tool_calls': [{'index': 0, 'id': 'call_1', 'type': 'function', 'function': {'name': 'finish', 'arguments': '{'}}]}),
            chunk({'tool_calls': [{'index': 0, 'function': {'arguments': '"summary":"ok"}'}}]}),
            chunk({}, 'tool_calls'),
            {'choices': [], 'usage': {'prompt_tokens': 100, 'completion_tokens': 12}, 'timings': {'predicted_ms': 1000}},
            '[DONE]',
        ]
        model, requests = self.endpoint(frames, delay=.04)
        deltas = []
        with patch.object(streaming, 'IDLE_TIMEOUT_S', .15):
            reply = builtin.chat(model, [], deadline=time.monotonic() + 2, on_delta=lambda k, v: deltas.append((k, v)))
        self.assertTrue(requests[0]['stream'])
        self.assertEqual(requests[0]['stream_options'], {'include_usage': True})
        message = reply['choices'][0]['message']
        self.assertEqual(message['reasoning_content'], 'Think carefully.')
        self.assertEqual(message['tool_calls'], [{'id': 'call_1', 'type': 'function', 'function': {'name': 'finish', 'arguments': '{"summary":"ok"}'}}])
        self.assertEqual(reply['usage']['completion_tokens'], 12)
        self.assertEqual(reply['timings']['predicted_ms'], 1000)
        self.assertIn(('reasoning_content', 'Think '), deltas)

    def test_stream_usage_option_is_optional(self):
        model, requests = self.endpoint([chunk({'content': 'answer'}, 'stop'), '[DONE]'], reject_usage=True)
        reply = builtin.chat(model, [], deadline=time.monotonic() + 2, on_delta=lambda *_: None)
        self.assertEqual(len(requests), 2)
        self.assertIn('stream_options', requests[0])
        self.assertNotIn('stream_options', requests[1])
        self.assertEqual(reply['choices'][0]['message']['content'], 'answer')

    def test_responses_stream_preserves_missing_usage_counts(self):
        final = {"output": [], "usage": {"input_tokens": 10}}
        model, _ = self.endpoint([{"type": "response.completed", "response": final}])
        model = dataclasses.replace(model, api="responses")
        reply = builtin.chat(model, [], on_delta=lambda *_: None)
        self.assertEqual(reply["usage"], {"prompt_tokens": 10})

    def test_responses_stream_uses_final_output_and_usage(self):
        final = {'output': [{'type': 'function_call', 'call_id': 'c1', 'name': 'finish', 'arguments': '{}'}],
                 'usage': {'input_tokens': 10, 'output_tokens': 20}}
        model, requests = self.endpoint([
            {'type': 'response.reasoning_summary_text.delta', 'delta': 'reason'},
            {'type': 'response.function_call_arguments.delta', 'delta': '{}'},
            {'type': 'response.completed', 'response': final},
        ])
        model = dataclasses.replace(model, api='responses')
        deltas = []
        reply = builtin.chat(model, [], deadline=time.monotonic() + 2, on_delta=lambda k, v: deltas.append((k, v)))
        self.assertTrue(requests[0]['stream'])
        self.assertEqual(reply['usage'], {'prompt_tokens': 10, 'completion_tokens': 20})
        self.assertEqual(reply['choices'][0]['message']['tool_calls'][0]['id'], 'c1')
        self.assertIn(('reasoning_content', 'reason'), deltas)

    def test_codex_login_requires_stream_and_instructions_without_progress_callback(self):
        final = {"output": [{"type": "function_call", "call_id": "c1", "name": "finish", "arguments": "{}"}],
                 "usage": {"input_tokens": 10, "output_tokens": 20}}
        model, requests = self.endpoint([{"type": "response.completed", "response": final}], content_type=False)
        model = dataclasses.replace(model, api="responses", codex_login="~/.codex")
        messages = [{"role": "system", "content": "Use tools."},
                    {"role": "user", "content": "Finish."}]
        reply = builtin.chat(model, messages)
        self.assertTrue(requests[0]["stream"])
        self.assertEqual(requests[0]["instructions"], "Use tools.")
        self.assertEqual([item["role"] for item in requests[0]["input"]], ["user"])
        self.assertEqual(reply["usage"], {"prompt_tokens": 10, "completion_tokens": 20})
        self.assertEqual(reply["choices"][0]["message"]["tool_calls"][0]["id"], "c1")

    def test_task_deadline_interrupts_silent_stream_and_keeps_partial_reasoning(self):
        model, _ = self.endpoint([chunk({'reasoning_content': 'ongoing reasoning'})], stall=2)
        with tempfile.TemporaryDirectory() as tmp:
            transcript = Path(tmp) / 'transcript.jsonl'
            recorder = Recorder()
            start = time.monotonic()
            stats = builtin.run_agent(Workspace(Path(tmp)), model, Limits(80, .005, 32768), transcript, recorder)
            elapsed = time.monotonic() - start
            self.assertLess(elapsed, 1.5)
            self.assertEqual(stats.stop_reason, 'time_limit')
            self.assertEqual(stats.api_errors, 0)
            self.assertEqual(stats.steps, 0)
            self.assertTrue(stats.partial_reply)
            self.assertEqual(invalid_reason(stats, 1, 32768), '')
            records = [json.loads(line) for line in transcript.read_text().splitlines()]
            self.assertEqual(records[0]['delta'], 'ongoing reasoning')
            self.assertTrue(any('ongoing reasoning' in event[1] for event in recorder.events))

    def test_deadline_interrupts_continuously_active_stream(self):
        model, _ = self.endpoint([chunk({'reasoning_content': 'working'})] * 100, delay=.02)
        start = time.monotonic()
        with self.assertRaises(streaming.TaskDeadline):
            builtin.chat(model, [], deadline=start + .25, on_delta=lambda *_: None)
        self.assertLess(time.monotonic() - start, 1.5)

    def test_truncated_reply_does_not_execute_partial_tool_call(self):
        model, _ = self.endpoint([chunk({'tool_calls': [{'index': 0, 'id': 'c1', 'function': {'name': 'finish', 'arguments': '{'}}]})])
        with self.assertRaisesRegex(ValueError, 'stream ended'):
            builtin.chat(model, [], deadline=time.monotonic() + 2, on_delta=lambda *_: None)


if __name__ == '__main__':
    unittest.main()
