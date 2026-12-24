"""Bound private-input JSON bodies before FastAPI parses them."""
from starlette.responses import JSONResponse


class ChatBodyLimitMiddleware:
    def __init__(self, app, max_bytes=65536):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if (scope["type"] != "http" or scope.get("method") != "POST" or
                scope.get("path") not in {"/chat", "/chat/stream", "/articles/search"}):
            return await self.app(scope, receive, send)

        for key, value in scope.get("headers", []):
            if key.lower() == b"content-length":
                try:
                    length = int(value)
                    if length < 0:
                        raise ValueError
                except ValueError:
                    return await JSONResponse({"detail": "Invalid request."}, status_code=400, headers={"Cache-Control": "no-store"})(scope, receive, send)
                if length > self.max_bytes:
                    return await JSONResponse({"detail": "Request too large."}, status_code=413, headers={"Cache-Control": "no-store"})(scope, receive, send)

        buffer = bytearray()
        size = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body = message.get("body", b"")
            size += len(body)
            if size > self.max_bytes:
                return await JSONResponse({"detail": "Request too large."}, status_code=413, headers={"Cache-Control": "no-store"})(scope, receive, send)
            buffer.extend(body)
            if not message.get("more_body", False):
                break

        replayed = False

        async def replay():
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": bytes(buffer), "more_body": False}
            return await receive()

        async def no_store_send(message):
            if message["type"] == "http.response.start":
                headers = [(key, value) for key, value in message.get("headers", [])
                           if key.lower() != b"cache-control"]
                message = {**message, "headers": headers + [(b"cache-control", b"no-store")]}
            await send(message)

        return await self.app(scope, replay, no_store_send)
