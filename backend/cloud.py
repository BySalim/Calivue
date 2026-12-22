import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx

from . import database
from .main import app
from .market import Market
from .train import reference_data


def load_market():
    app.state.market = Market(reference_data())
    return app.state.market


class Session:
    def __init__(self):
        self.directory = TemporaryDirectory(prefix="calivue-")
        self.path = Path(self.directory.name) / "studies.sqlite3"
        database.initialize_studies(self.path)

    def close(self):
        self.directory.cleanup()

    def request(self, method, path, **options):
        return asyncio.run(self.send(method, path, **options))

    async def send(self, method, path, **options):
        database.study_file.set(self.path)
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://calivue/api/"
        ) as client:
            return await client.request(method, path, **options)
