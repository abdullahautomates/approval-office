"""Serve the 3D screen on this computer. Start it with ./start.sh"""

from functools import lru_cache
from pathlib import Path

import uvicorn
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from recording import clean_settings, record_year, screen_setup

WEB = Path(__file__).parent / "web"


@lru_cache(maxsize=32)
def cached_year(settings, seed):
    return record_year(dict(settings), seed)


def setup(request):
    return JSONResponse(screen_setup())


def year(request):
    given = dict(request.query_params)
    try:
        seed = int(given.pop("seed", 42))
        if seed < 0:
            raise ValueError("The seed can't be negative.")
        settings = clean_settings(given)
    except ValueError as error:
        return JSONResponse({"error": str(error)}, status_code=400)
    return JSONResponse(cached_year(tuple(settings.items()), seed))


app = Starlette(
    routes=[
        Route("/api/setup", setup),
        Route("/api/year", year),
        Mount("/", StaticFiles(directory=WEB, html=True)),
    ],
    middleware=[Middleware(GZipMiddleware, minimum_size=1000)],
)

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8765, log_level="warning")
