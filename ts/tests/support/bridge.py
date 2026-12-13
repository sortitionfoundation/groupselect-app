"""Run the real engine as a stdio JSON-lines server, for the TypeScript tests.

Stands in for the Pyodide worker: same dispatcher, same registry, a fresh
`EngineContext` per process (so terminating the process and starting another
behaves like the page terminating and re-booting its worker). Bytes travel as
``{"$b64": "..."}``.

    stdin : one request envelope per line
    stdout: ``{"notice": ...}`` once ready, then ``evt`` / ``res`` envelopes
"""

import base64
import json
import sys

from base_app.rpc.dispatch import dispatch
from base_app.rpc.marshal import marshal
from groupselect_engine import __version__
from groupselect_engine.api import make_context, registry


def encode(value):
    if isinstance(value, (bytes, bytearray)):
        return {"$b64": base64.b64encode(bytes(value)).decode("ascii")}
    if isinstance(value, dict):
        return {k: encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(v) for v in value]
    return value


def decode(value):
    if isinstance(value, dict):
        if set(value) == {"$b64"}:
            return base64.b64decode(value["$b64"])
        return {k: decode(v) for k, v in value.items()}
    if isinstance(value, list):
        return [decode(v) for v in value]
    return value


def send(message):
    # The Pyodide worker marshals every message the same way.
    sys.stdout.write(json.dumps(encode(marshal(message).value)) + "\n")
    sys.stdout.flush()


def main():
    ctx = make_context()
    send(
        {
            "v": 1,
            "t": "note",
            "kind": "ready",
            "data": {
                "appVersion": __version__,
                "pyodideVersion": "cpython",
                "packages": {},
                "capabilities": {
                    "sharedArrayBuffer": False,
                    "fileSystemAccess": False,
                },
            },
        }
    )
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        envelope = decode(json.loads(line))
        send(dispatch(registry, ctx, envelope, send))


if __name__ == "__main__":
    main()
