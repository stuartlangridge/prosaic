#!/usr/bin/env python3

import http.client
import json
import os
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

OLLAMA_URL = os.environ.get(
    "OLLAMA_URL", "http://host.docker.internal:11434"
).rstrip("/")
DEFAULT_NUM_CTX = int(os.environ.get("PROSAIC_NUM_CTX", "8192"))
ADAPTER_PORT = int(os.environ.get("PROSAIC_ADAPTER_PORT", "18473"))
UPSTREAM = urlsplit(OLLAMA_URL)

def log_event(request_id, event, **fields):
    from datetime import datetime, timezone
    timestamp = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    fields = {"timestamp": timestamp, **fields}
    details = " ".join(
        f"{key}={json.dumps(value, default=str)}"
        for key, value in fields.items()
    )
    print(
        f"[{request_id}] {event} {details}",
        flush=True,
    )

if UPSTREAM.scheme != "http":
    raise RuntimeError("This prototype currently supports HTTP upstreams only")

HOP_BY_HOP = {
    "connection", "keep-alive", "proxy-authenticate",
    "proxy-authorization", "te", "trailers",
    "transfer-encoding", "upgrade", "host",
}


def open_upstream(method, path, body=None, headers=None):
    connection = http.client.HTTPConnection(
        UPSTREAM.hostname,
        UPSTREAM.port or 80,
        timeout=600,
    )
    upstream_headers = {
        k: v for k, v in (headers or {}).items()
        if k.lower() not in HOP_BY_HOP
        and k.lower() not in ("content-length", "accept-encoding")
    }
    upstream_headers["Accept-Encoding"] = "identity"
    if body is not None:
        upstream_headers["Content-Length"] = str(len(body))

    connection.request(method, path, body=body, headers=upstream_headers)
    return connection, connection.getresponse()


def convert_messages(messages):
    """Convert OpenAI chat history to Ollama native chat messages."""
    converted = []
    pending_tool_names = {}

    for message in messages:
        role = message.get("role")

        if role == "assistant":
            native = {
                "role": "assistant",
                "content": message.get("content") or "",
            }

            tool_calls = message.get("tool_calls", [])
            if tool_calls:
                native["tool_calls"] = []

                for call in tool_calls:
                    function = call.get("function", {})
                    name = function.get("name")

                    pending_tool_names[call.get("id")] = name

                    arguments = function.get("arguments", {})
                    if isinstance(arguments, str):
                        try:
                            arguments = json.loads(arguments)
                        except json.JSONDecodeError:
                            arguments = {"raw": arguments}

                    native["tool_calls"].append({
                        "function": {
                            "name": name,
                            "arguments": arguments,
                        }
                    })

            converted.append(native)

        elif role == "tool":
            call_id = message.get("tool_call_id")
            tool_name = pending_tool_names.pop(call_id, None)

            if not tool_name:
                raise ValueError(
                    f"No matching assistant tool call for tool_call_id={call_id!r}"
                )

            converted.append({
                "role": "tool",
                "tool_name": tool_name,
                "content": message.get("content", ""),
            })

        else:
            converted.append({
                "role": role,
                "content": message.get("content") or "",
            })

    return converted


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.client_address[0], fmt % args), flush=True)

    def send_json(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.handle_request()

    def do_HEAD(self):
        self.handle_request()

    def do_POST(self):
        self.handle_request()

    def do_PUT(self):
        self.handle_request()

    def do_PATCH(self):
        self.handle_request()

    def do_DELETE(self):
        self.handle_request()

    def do_OPTIONS(self):
        self.handle_request()

    def handle_request(self):
        self.request_id = uuid.uuid4().hex[:8]
        started = time.monotonic()

        log_event(
            self.request_id,
            "REQUEST",
            method=self.command,
            path=self.path,
            content_length=self.headers.get("Content-Length", "0"),
        )
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length) if length else None
        log_event(
            self.request_id,
            "REQUEST_BODY",
            bytes=len(body or b""),
        )
        log_event(
            self.request_id,
            "REQUEST_BODY_CONTENT",
            body=(body or b"").decode("utf-8", errors="replace"),
        )
        request_path = self.path.split("?", 1)[0]

        # Liveness check: this confirms the adapter process is responding.
        # Ollama connectivity and model availability are checked separately.
        if request_path == "/health":
            if self.command == "GET":
                self.send_json(200, {"status": "ok", "service": "prosaic-adapter"})
            else:
                self.send_json(405, {"error": "Method not allowed"})
            return

        # OpenAI-compatible chat translated to Ollama native chat.
        if request_path == "/v1/chat/completions":
            self.handle_openai_chat(body or b"")
            return

        # Everything else is transparently proxied to Ollama.
        self.proxy_passthrough(body)

    def proxy_passthrough(self, body):
        connection = None
        try:
            connection, response = open_upstream(
                self.command,
                self.path,
                body,
                dict(self.headers.items()),
            )

            self.send_response(response.status, response.reason)
            for key, value in response.getheaders():
                if key.lower() not in HOP_BY_HOP and key.lower() != "content-length":
                    self.send_header(key, value)

            # Stream the upstream response without buffering it all.
            self.send_header("Connection", "close")
            self.end_headers()

            while True:
                chunk = response.read(65536)
                if not chunk:
                    break
                self.wfile.write(chunk)
                self.wfile.flush()

            self.close_connection = True

        except Exception as exc:
            print("Proxy error:", repr(exc), flush=True)
            if not self.wfile.closed:
                try:
                    self.send_json(502, {"error": str(exc)})
                except Exception:
                    pass
        finally:
            if connection:
                connection.close()


    def handle_openai_chat(self, body):
        connection = None
        started = time.monotonic()
        request_id = getattr(self, "request_id", "unknown")

        try:
            incoming = json.loads(body)

            requested_ctx = self.headers.get("X-Prosaic-Num-Ctx")
            num_ctx = int(requested_ctx) if requested_ctx else DEFAULT_NUM_CTX

            messages = incoming.get("messages", [])
            tools = incoming.get("tools", [])

            log_event(
                request_id,
                "CHAT_REQUEST",
                model=incoming.get("model"),
                num_ctx=num_ctx,
                requested_ctx=requested_ctx,
                stream=bool(incoming.get("stream", False)),
                message_count=len(messages),
                message_roles=[m.get("role") for m in messages],
                message_content_types=[
                    type(m.get("content")).__name__ for m in messages
                ],
                tool_names=[
                    t.get("function", {}).get("name")
                    for t in tools
                ],
                tool_choice=incoming.get("tool_choice"),
                request_keys=sorted(incoming.keys()),
                request=incoming,
            )

            log_event(
                request_id,
                "CHAT_REQUEST_WITHOUT_FULL_REQUEST",
                model=incoming.get("model"),
                all_headers=str(self.headers),
                num_ctx=num_ctx,
                requested_ctx=requested_ctx,
                stream=bool(incoming.get("stream", False)),
                message_count=len(messages),
                message_roles=[m.get("role") for m in messages],
                message_content_types=[
                    type(m.get("content")).__name__ for m in messages
                ],
                tool_names=[
                    t.get("function", {}).get("name")
                    for t in tools
                ],
                tool_choice=incoming.get("tool_choice"),
                request_keys=sorted(incoming.keys())
            )

            if not 1 <= num_ctx <= 262144:
                log_event(
                    request_id,
                    "REJECTED",
                    reason="Invalid context length",
                    num_ctx=num_ctx,
                )
                self.send_json(
                    400,
                    {"error": {"message": "Invalid context length"}},
                )
                return

            options = dict(incoming.get("options", {}))
            options["num_ctx"] = num_ctx

            for source, target in (
                ("temperature", "temperature"),
                ("top_p", "top_p"),
                ("top_k", "top_k"),
                ("seed", "seed"),
                ("max_tokens", "num_predict"),
            ):
                if source in incoming:
                    options[target] = incoming[source]

            payload = {
                "model": incoming["model"],
                "messages": convert_messages(incoming["messages"]),
                "stream": bool(incoming.get("stream", False)),
                "options": options,
            }

            for key in ("tools", "tool_choice", "format", "think", "keep_alive"):
                if key in incoming:
                    payload[key] = incoming[key]
            native_body = json.dumps(payload).encode()

            log_event(
                request_id,
                "UPSTREAM_REQUEST",
                method="POST",
                url=OLLAMA_URL + "/api/chat",
                payload_bytes=len(native_body),
                num_ctx=options["num_ctx"],
                stream=payload["stream"],
                message_count=len(payload["messages"]),
                tool_count=len(payload.get("tools", [])),
                payload_keys=sorted(payload.keys()),
                payload=payload,
            )

            connection, response = open_upstream(
                "POST",
                "/api/chat",
                native_body,
                {"Content-Type": "application/json"},
            )

            log_event(
                request_id,
                "UPSTREAM_RESPONSE",
                status=response.status,
                reason=response.reason,
                content_type=response.getheader("Content-Type"),
            )

            if response.status >= 400:
                error_body = response.read()
                error_text = error_body.decode("utf-8", errors="replace")

                log_event(
                    request_id,
                    "UPSTREAM_ERROR",
                    status=response.status,
                    body=error_text,
                )

                self.send_response(response.status)
                self.send_header(
                    "Content-Type",
                    response.getheader("Content-Type", "application/json"),
                )
                self.send_header("Content-Length", str(len(error_body)))
                self.send_header("X-Prosaic-Request-ID", request_id)
                self.end_headers()
                self.wfile.write(error_body)
                return

            if payload["stream"]:
                self.stream_chat(
                    response, incoming["model"], request_id
                )
            else:
                response_body = response.read()
                result = json.loads(response_body)

                log_event(
                    request_id,
                    "CHAT_RESULT",
                    response_bytes=len(response_body),
                    done=result.get("done"),
                    prompt_tokens=result.get("prompt_eval_count"),
                    completion_tokens=result.get("eval_count"),
                    tool_calls=len(
                        result.get("message", {}).get("tool_calls", [])
                    ),
                    response=result,
                )

                self.send_json(
                    200,
                    self.convert_response(result, incoming["model"]),
                )

            log_event(
                request_id,
                "CHAT_COMPLETE",
                elapsed_seconds=round(time.monotonic() - started, 3),
            )

        except Exception as exc:
            log_event(
                request_id,
                "CHAT_EXCEPTION",
                exception=repr(exc),
            )

            try:
                self.send_json(
                    502,
                    {
                        "error": {
                            "message": str(exc),
                            "type": "server_error",
                        }
                    },
                )
            except Exception:
                pass

        finally:
            if connection:
                connection.close()

    def convert_response(self, result, requested_model):
        message = result.get("message", {})
        calls = message.get("tool_calls", [])

        output_message = {
            "role": "assistant",
            "content": message.get("content") or None,
        }

        if calls:
            output_message["tool_calls"] = [
                {
                    "id": "call_" + uuid.uuid4().hex,
                    "type": "function",
                    "function": {
                        "name": call["function"]["name"],
                        "arguments": json.dumps(call["function"].get("arguments", {})),
                    },
                }
                for call in calls
            ]

        prompt = result.get("prompt_eval_count", 0)
        completion = result.get("eval_count", 0)

        return {
            "id": "chatcmpl-" + uuid.uuid4().hex,
            "object": "chat.completion",
            "created": int(time.time()),
            "model": result.get("model", requested_model),
            "choices": [{
                "index": 0,
                "message": output_message,
                "finish_reason": "tool_calls" if calls else "stop",
            }],
            "usage": {
                "prompt_tokens": prompt,
                "completion_tokens": completion,
                "total_tokens": prompt + completion,
            },
        }

    def send_sse(self, data):
        self.wfile.write(("data: " + json.dumps(data) + "\n\n").encode())
        self.wfile.flush()

    def stream_chat(self, response, model, request_id="unknown"):
        completion_id = "chatcmpl-" + uuid.uuid4().hex
        created = int(time.time())
        tool_index = 0

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()

        def chunk(delta, finish=None, choices=True):
            self.send_sse({
                "id": completion_id,
                "object": "chat.completion.chunk",
                "created": created,
                "model": model,
                "choices": [{
                    "index": 0,
                    "delta": delta,
                    "finish_reason": finish,
                }] if choices else [],
            })

        chunk({"role": "assistant"})

        for line in response:
            if not line.strip():
                continue

            result = json.loads(line)
            log_event(
                request_id,
                "OLLAMA_STREAM_CHUNK",
                response=result,
            )
            message = result.get("message", {})
            content = message.get("content", "")

            if content:
                chunk({"content": content})

            for call in message.get("tool_calls", []):
                function = call["function"]
                index = tool_index
                tool_index += 1

                chunk({
                    "tool_calls": [{
                        "index": index,
                        "id": "call_" + uuid.uuid4().hex,
                        "type": "function",
                        "function": {
                            "name": function["name"],
                            "arguments": json.dumps(function.get("arguments", {})),
                        },
                    }]
                })

            if result.get("done"):
                chunk({}, "tool_calls" if tool_index else "stop")
                prompt = result.get("prompt_eval_count", 0)
                completion = result.get("eval_count", 0)
                self.send_sse({
                    "id": completion_id,
                    "object": "chat.completion.chunk",
                    "created": created,
                    "model": model,
                    "choices": [],
                    "usage": {
                        "prompt_tokens": prompt,
                        "completion_tokens": completion,
                        "total_tokens": prompt + completion,
                    },
                })
                break

        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()
        self.close_connection = True


server = ThreadingHTTPServer(("0.0.0.0", ADAPTER_PORT), Handler)
server.daemon_threads = True
print(f"Prosaic adapter listening on 0.0.0.0:{ADAPTER_PORT}", flush=True)
server.serve_forever()
