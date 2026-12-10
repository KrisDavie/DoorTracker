"""Replaces the grpc package in the browser. Calls SNI over gRPC-Web, which SNI serves on port 8190.

Implements only what sni_tracker.py uses. install() must run before sni_tracker is imported.
"""

import sys
import types
from urllib.parse import unquote

from pyodide.ffi import JsException, to_js


class AioRpcError(Exception):
    def details(self) -> str:
        return str(self)


class Channel:
    def __init__(self, target: str):
        self.target = target

    def unary_unary(self, path, request_serializer, response_deserializer, **_options):
        async def call(request):
            return response_deserializer(await self._post(path, request_serializer(request)))

        return call

    def stream_stream(self, *_args, **_options):
        return None  # the generated stubs create these, but sni_tracker.py never calls them

    async def _post(self, path: str, message: bytes) -> bytes:
        from js import Object, fetch  # not at module level: see preload.py

        options = {
            "method": "POST",
            "headers": {"Content-Type": "application/grpc-web+proto", "X-Grpc-Web": "1"},
            "body": b"\0" + len(message).to_bytes(4, "big") + message,
        }
        try:
            response = await fetch(f"http://{self.target}{path}", to_js(options, dict_converter=Object.fromEntries))
            body = (await response.arrayBuffer()).to_bytes()
        except JsException as error:
            raise AioRpcError(f"SNI cannot be reached: {error}") from error
        # The gRPC status is in the HTTP headers if the response has no body, otherwise in the trailer frame
        status = {name: response.headers.get(name) for name in ("grpc-status", "grpc-message")}
        reply = b""
        while body:
            flags, size = body[0], int.from_bytes(body[1:5], "big")
            frame, body = body[5 : 5 + size], body[5 + size :]
            if flags & 0x80:
                for line in frame.decode().splitlines():
                    name, _, value = line.partition(":")
                    status[name.strip().lower()] = value.strip()
            else:
                reply = frame
        if not response.ok or status["grpc-status"] != "0":
            raise AioRpcError(unquote(status["grpc-message"] or f"SNI answered {response.status}"))
        return reply

    async def close(self) -> None:
        pass


def install() -> None:
    grpc, aio = types.ModuleType("grpc"), types.ModuleType("grpc.aio")
    setattr(aio, "AioRpcError", AioRpcError)
    setattr(aio, "insecure_channel", Channel)
    setattr(grpc, "aio", aio)
    sys.modules["grpc"], sys.modules["grpc.aio"] = grpc, aio
