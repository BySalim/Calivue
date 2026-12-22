from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query, Response, UploadFile
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse

from . import analysis, database, studies
from .batch import MAX_BYTES, predict_csv
from .config import DATA
from .market import Market
from .schemas import Curve, Radius, Selection


@asynccontextmanager
async def startup(app):
    app.state.market = Market(database.initialize())
    yield


app = FastAPI(title="Calivue", version="1.0.0", lifespan=startup)
app.add_middleware(GZipMiddleware, minimum_size=1500)
app.include_router(studies.router)


@app.get("/api/health")
def health():
    return {"districts": len(app.state.market.districts)}


@app.get("/api/cities")
def cities():
    return FileResponse(DATA / "cities.json", media_type="application/json")


@app.get("/api/geography")
def geography():
    return FileResponse(DATA / "california.json", media_type="application/json")


@app.get("/api/nearest")
def nearest(
    latitude: float = Query(ge=-90, le=90), longitude: float = Query(ge=-180, le=180)
):
    return app.state.market.locate(latitude, longitude)


@app.get("/api/districts")
def all_districts():
    rows = app.state.market.districts.drop(columns="fold").reset_index()
    return Response(
        rows.to_json(orient="records", double_precision=15),
        media_type="application/json",
    )


@app.get("/api/districts/{number}")
def district(number: int, radius: Radius = 5):
    return app.state.market.explore(number, radius)


@app.post("/api/estimate")
def estimate(selection: Selection):
    return app.state.market.estimate(selection)


@app.post("/api/similar")
def similar(selection: Selection):
    return app.state.market.similar(selection)


@app.post("/api/explain")
def explanation(selection: Selection):
    market = app.state.market
    item = market.estimate(selection)
    return analysis.explain(item, market.fold_for(item))


@app.post("/api/curve")
def simulation_curve(request: Curve):
    market = app.state.market
    item = market.estimate(request.selection)
    return analysis.curve(item, market.fold_for(item), market.limits, request)


@app.post("/api/batch")
def batch(file: UploadFile):
    content = file.file.read(MAX_BYTES + 1)
    try:
        csv = predict_csv(content, app.state.market)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    return Response(
        csv,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=estimations.csv"},
    )
