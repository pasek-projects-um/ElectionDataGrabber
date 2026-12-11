from __future__ import annotations

import io
import re
import unicodedata
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook

from election_data_grabber.models import ResultObservation, VoteMode

CONTESTS = {
    "us senate - final.xlsx": "United States Senator",
    "governor - final.xlsx": "Governor",
    "state senate - final.xlsx": "State Senator",
    "representative to the legislature - final.xlsx": "Representative to the Legislature",
}

# The statewide workbook omits the apostrophe used by the canonical locality
# registry and the municipality's own election site. Keep source display labels
# intact while resolving this known publisher alias to the canonical ID.
MUNICIPALITY_ID_ALIASES = {
    "Baring Plt": "baring-plantation",
    "Lake View Plt": "lake-view-plantation",
    "Matinicus Isle Plt": "matinicus-isle",
    "Swans Island": "swan-s-island",
}


def _slug(value: str) -> str:
    ascii_value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_value.lower()).strip("-")


def _integer(value: object) -> int | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)) and int(value) == value:
        return int(value)
    try:
        return int(str(value).replace(",", "").strip())
    except ValueError:
        return None


def _observation(
    *,
    election_id: str,
    source_id: str,
    fetched_at: datetime,
    contest: str,
    municipality: str,
    choice: str,
    party: str | None,
    votes: int,
    source_order: int,
    ballots_cast: int | None,
    nongeographic: bool,
) -> ResultObservation:
    if nongeographic:
        jurisdiction_id = "us:me:statewide"
        unit_kind = "synthetic-reporting-unit"
    elif "/" in municipality:
        # Combined source rows are retained exactly but are not silently assigned to
        # either canonical municipality or plantation.
        jurisdiction_id = "us:me:statewide"
        unit_kind = "combined-reporting-unit"
    else:
        municipality_id = MUNICIPALITY_ID_ALIASES.get(municipality, _slug(municipality))
        jurisdiction_id = f"us:me:municipality:{municipality_id}"
        unit_kind = "municipality"
    unit_key = _slug(municipality)
    return ResultObservation(
        election_id=election_id,
        jurisdiction_id=jurisdiction_id,
        reporting_unit_id=(
            f"{jurisdiction_id}:election:{_slug(election_id)}:"
            f"reporting-unit:{unit_kind}:{unit_key}"
        ),
        reporting_unit_name=municipality,
        contest_name=contest,
        choice_name=choice,
        source_order=source_order,
        party=party,
        votes=votes,
        vote_mode=VoteMode.UOCAVA if nongeographic else VoteMode.TOTAL,
        source_id=source_id,
        fetched_at=fetched_at,
        ballots_cast=ballots_cast,
        raw_vote_mode="STATE UOCAVA" if nongeographic else "total",
        vote_mode_mapping_method="literal_label" if nongeographic else "state_final_workbook",
        vote_mode_evidence_reference="Maine 2026 FINAL workbook row label",
    )


def _parse_statewide(
    rows: list[tuple[object, ...]],
    *,
    contest: str,
    election_id: str,
    source_id: str,
    fetched_at: datetime,
) -> list[ResultObservation]:
    header_index = next(
        i for i, row in enumerate(rows)
        if "BLANK" in row and "TBC" in row and not any(str(cell).upper() == "DIST" for cell in row)
    )
    header = rows[header_index]
    blank_index = header.index("BLANK")
    tbc_index = header.index("TBC")
    municipality_index = 1
    choice_indexes = list(range(municipality_index + 1, blank_index)) + [blank_index]
    choice_names = ["Blank" if index == blank_index else str(header[index]).strip() for index in choice_indexes]
    party_row = rows[header_index + 2]
    parties = [
        None if index == blank_index or index >= len(party_row) or not party_row[index]
        else str(party_row[index]).strip()
        for index in choice_indexes
    ]
    out: list[ResultObservation] = []
    for row in rows[header_index + 3:]:
        county = str(row[0]).strip() if row and row[0] is not None else ""
        municipality = (
            str(row[municipality_index]).strip()
            if len(row) > municipality_index and row[municipality_index] is not None else ""
        )
        if not municipality:
            continue
        nongeographic = municipality.upper() == "STATE UOCAVA"
        if municipality.lower().endswith((" total", " totals")) or municipality.lower() == "statewide total":
            continue
        if not nongeographic and not re.fullmatch(r"[A-Z]{3}", county):
            continue
        ballots_cast = _integer(row[tbc_index]) if len(row) > tbc_index else None
        for source_order, (index, choice, party) in enumerate(
            zip(choice_indexes, choice_names, parties, strict=True), start=1
        ):
            votes = _integer(row[index]) if len(row) > index else None
            if votes is None:
                continue
            out.append(_observation(
                election_id=election_id, source_id=source_id, fetched_at=fetched_at,
                contest=contest, municipality=municipality, choice=choice, party=party,
                votes=votes, source_order=source_order, ballots_cast=ballots_cast,
                nongeographic=nongeographic,
            ))
    return out


def _parse_districts(
    rows: list[tuple[object, ...]],
    *,
    contest: str,
    election_id: str,
    source_id: str,
    fetched_at: datetime,
) -> list[ResultObservation]:
    out: list[ResultObservation] = []
    header: tuple[object, ...] | None = None
    parties: tuple[object, ...] | None = None
    blank_index = tbc_index = -1
    for index, row in enumerate(rows):
        if row and str(row[0]).strip().upper() == "DIST" and "BLANK" in row and "TBC" in row:
            header = row
            blank_index = row.index("BLANK")
            tbc_index = row.index("TBC")
            parties = rows[index + 2] if index + 2 < len(rows) else None
            continue
        if header is None or parties is None or not row:
            continue
        district = _integer(row[0])
        if district is None or len(row) < 3 or row[2] is None:
            continue
        municipality = str(row[2]).strip()
        nongeographic = municipality.upper() == "STATE UOCAVA"
        display_unit = f"STATE UOCAVA - District {district}" if nongeographic else municipality
        ballots_cast = _integer(row[tbc_index]) if len(row) > tbc_index else None
        choice_indexes = list(range(3, blank_index)) + [blank_index]
        for source_order, choice_index in enumerate(choice_indexes, start=1):
            votes = _integer(row[choice_index]) if len(row) > choice_index else None
            if votes is None:
                continue
            choice = "Blank" if choice_index == blank_index else str(header[choice_index]).strip()
            party = (
                None if choice_index == blank_index or choice_index >= len(parties) or not parties[choice_index]
                else str(parties[choice_index]).strip()
            )
            out.append(_observation(
                election_id=election_id, source_id=source_id, fetched_at=fetched_at,
                contest=f"{contest} District {district}", municipality=display_unit,
                choice=choice, party=party, votes=votes, source_order=source_order,
                ballots_cast=ballots_cast, nongeographic=nongeographic,
            ))
    return out


def parse_maine_final_excel(
    body: bytes,
    *,
    filename: str,
    election_id: str,
    jurisdiction_id: str,
    source_id: str,
    fetched_at: datetime,
) -> list[ResultObservation]:
    """Parse Maine's official 2026 ``FINAL`` municipality workbooks.

    ``jurisdiction_id`` is accepted for the supported-execution call contract. The
    workbook's municipality column determines each geographic observation's canonical
    jurisdiction. Combined rows and STATE UOCAVA rows remain state-scoped reporting units.
    """
    del jurisdiction_id
    basename = Path(filename.split("?", 1)[0]).name.lower().replace("%20", " ")
    contest = CONTESTS.get(basename)
    if contest is None:
        raise ValueError(f"unsupported Maine FINAL workbook: {basename}")
    workbook = load_workbook(io.BytesIO(body), read_only=True, data_only=True)
    try:
        rows = list(workbook[workbook.sheetnames[0]].iter_rows(values_only=True))
    finally:
        workbook.close()
    is_district = any(row and str(row[0]).strip().upper() == "DIST" for row in rows)
    parser = _parse_districts if is_district else _parse_statewide
    return parser(
        rows, contest=contest, election_id=election_id, source_id=source_id,
        fetched_at=fetched_at,
    )
