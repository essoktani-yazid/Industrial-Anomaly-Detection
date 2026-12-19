"""Run Uvicorn HTTP/1.1 over local socket pairs on hosts without listening ports."""
import asyncio
import socket
from contextlib import contextmanager
from http.client import HTTPConnection
from threading import Thread

from httpx import Response
from uvicorn import Config
from uvicorn.server import ServerState


@contextmanager
def uvicorn_client(app, log_level="warning"):
    config = Config(app, http="h11", lifespan="on", log_level=log_level, access_log=False)
    config.load()
    lifespan = config.lifespan_class(config)
    state = ServerState()
    loop = asyncio.new_event_loop()
    thread = Thread(target=loop.run_forever, daemon=True)
    thread.start()

    def wait(task):
        return asyncio.run_coroutine_threadsafe(task, loop).result(timeout=30)

    class Client:
        def get(self, path):
            return self.request("GET", path)

        def request(self, method, path, content=None, headers=None):
            # The connected endpoints carry actual HTTP bytes through Uvicorn's
            # request parser and response encoder, without binding a TCP port.
            left, right = socket.socketpair()
            wait(loop.create_connection(
                lambda: config.http_protocol_class(config, state, lifespan.state), sock=right))
            with left:
                left.settimeout(30)
                conn = HTTPConnection("tilevision.test")
                conn.sock = left
                conn.request(method, path, body=content, headers={**(headers or {}), "Connection": "close"})
                with conn.getresponse() as res:
                    return Response(res.status, content=res.read(), headers={
                        k: v for k, v in res.getheaders()
                        if k.lower() not in {"connection", "transfer-encoding"}
                    })

    try:
        wait(lifespan.startup())
        if lifespan.should_exit:
            raise RuntimeError("Uvicorn startup failed")
        yield Client()
    finally:
        wait(lifespan.shutdown())
        loop.call_soon_threadsafe(loop.stop)
        thread.join()
        loop.close()
