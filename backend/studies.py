from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response

from . import database
from .reports import comparison_csv, report_pdf
from .schemas import Description, Study

router = APIRouter(prefix="/api/studies", tags=["Dossiers"])
Format = Literal["csv", "pdf"]


def prepare(study, market):
    entries = [market.estimate(selection) for selection in study.entries]
    return {"title": study.title, "notes": study.notes, "entries": entries}


def export(study, extension):
    if extension == "pdf":
        content = report_pdf(study["title"], study["notes"], study["entries"])
        media = "application/pdf"
    else:
        content = comparison_csv(study["entries"])
        media = "text/csv"
    return Response(
        content,
        media_type=media,
        headers={"Content-Disposition": f"attachment; filename=calivue.{extension}"},
    )


@router.get("")
def list_studies():
    return database.list_studies()


@router.post("", status_code=201)
def create_study(study: Study, request: Request):
    details = prepare(study, request.app.state.market)
    return {"id": database.save_study(**details)}


@router.post("/export/{extension}")
def export_selection(extension: Format, study: Study, request: Request):
    return export(prepare(study, request.app.state.market), extension)


@router.get("/{number}")
def get_study(number: int):
    study = database.get_study(number)
    if study is None:
        raise HTTPException(404, "Ce dossier est introuvable.")
    return study


@router.patch("/{number}")
def edit_study(number: int, changes: Description):
    get_study(number)
    database.edit_study(number, changes.title, changes.notes)
    return get_study(number)


@router.delete("/{number}", status_code=204)
def delete_study(number: int):
    get_study(number)
    database.delete_study(number)


@router.get("/{number}/export/{extension}")
def export_study(number: int, extension: Format):
    return export(get_study(number), extension)
