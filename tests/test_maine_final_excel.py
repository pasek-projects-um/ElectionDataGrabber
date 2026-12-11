import io
from datetime import UTC, datetime

from openpyxl import Workbook

from election_data_grabber.adapters.maine_final_excel import parse_maine_final_excel
from election_data_grabber.execution_maturity import ExecutionStage
from election_data_grabber.models import VoteMode
from election_data_grabber.supported_execution import execute_supported_body

NOW = datetime(2026, 12, 4, tzinfo=UTC)


def _xlsx(rows):
    workbook = Workbook()
    sheet = workbook.active
    for row in rows:
        sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    workbook.close()
    return buffer.getvalue()


def test_statewide_final_workbook_maps_municipalities_and_separates_uocava():
    body = _xlsx([
        ["CTY", "Municipality", "Bennett, Rick", "Charles, Robert B.", "BLANK", "TBC"],
        [None, None, "Oxford", "Leeds", None, None],
        [None, None, "Independent", "Republican", None, None],
        ["OXF", "Newry", 27, 214, 2, 243],
        [None, "OXF Total", 27, 214, 2, 243],
        [None, "STATE UOCAVA", 2, 5, 1, 8],
        [None, "Statewide Total", 29, 219, 3, 251],
    ])
    rows = parse_maine_final_excel(
        body, filename="Governor - FINAL.xlsx", election_id="2026-general",
        jurisdiction_id="us:me:statewide", source_id="me-final", fetched_at=NOW,
    )
    newry = [row for row in rows if row.reporting_unit_name == "Newry"]
    uocava = [row for row in rows if row.reporting_unit_name == "STATE UOCAVA"]
    assert len(newry) == 3
    assert sum(row.votes for row in newry) == 243
    assert {row.ballots_cast for row in newry} == {243}
    assert {row.jurisdiction_id for row in newry} == {"us:me:municipality:newry"}
    assert len(uocava) == 3
    assert {row.jurisdiction_id for row in uocava} == {"us:me:statewide"}
    assert {row.vote_mode for row in uocava} == {VoteMode.UOCAVA}
    assert all("synthetic-reporting-unit" in row.reporting_unit_id for row in uocava)


def test_statewide_final_workbook_resolves_known_municipality_alias():
    body = _xlsx([
        ["CTY", "Municipality", "Candidate A", "Candidate B", "BLANK", "TBC"],
        [None, None, "A", "B", None, None],
        [None, None, "Independent", "Democratic", None, None],
        ["HAN", "Swans Island", 100, 125, 9, 234],
    ])
    rows = parse_maine_final_excel(
        body, filename="Governor - FINAL.xlsx", election_id="2026-general",
        jurisdiction_id="us:me:statewide", source_id="me-final", fetched_at=NOW,
    )
    assert {row.reporting_unit_name for row in rows} == {"Swans Island"}
    assert {row.jurisdiction_id for row in rows} == {"us:me:municipality:swan-s-island"}
    assert sum(row.votes for row in rows) == 234


def test_statewide_final_workbook_resolves_plantation_label_alias():
    body = _xlsx([
        ["CTY", "Municipality", "Candidate A", "Candidate B", "BLANK", "TBC"],
        [None, None, "A", "B", None, None],
        [None, None, "Independent", "Democratic", None, None],
        ["KNO", "Matinicus Isle Plt", 20, 27, 3, 50],
    ])
    rows = parse_maine_final_excel(
        body, filename="Governor - FINAL.xlsx", election_id="2026-general",
        jurisdiction_id="us:me:statewide", source_id="me-final", fetched_at=NOW,
    )
    assert {row.reporting_unit_name for row in rows} == {"Matinicus Isle Plt"}
    assert {row.jurisdiction_id for row in rows} == {"us:me:municipality:matinicus-isle"}
    assert sum(row.votes for row in rows) == 50


def test_statewide_final_workbook_resolves_plantation_abbreviation_alias():
    body = _xlsx([
        ["CTY", "Municipality", "Candidate A", "Candidate B", "BLANK", "TBC"],
        [None, None, "A", "B", None, None],
        [None, None, "Independent", "Democratic", None, None],
        ["PIS", "Lake View Plt", 57, 73, 7, 137],
    ])
    rows = parse_maine_final_excel(
        body, filename="Governor - FINAL.xlsx", election_id="2026-general",
        jurisdiction_id="us:me:statewide", source_id="me-final", fetched_at=NOW,
    )
    assert {row.reporting_unit_name for row in rows} == {"Lake View Plt"}
    assert {row.jurisdiction_id for row in rows} == {
        "us:me:municipality:lake-view-plantation"
    }
    assert sum(row.votes for row in rows) == 137


def test_statewide_final_workbook_resolves_baring_plantation_alias():
    body = _xlsx([
        ["CTY", "Municipality", "Candidate A", "Candidate B", "BLANK", "TBC"],
        [None, None, "A", "B", None, None],
        [None, None, "Independent", "Democratic", None, None],
        ["WAS", "Baring Plt", 58, 55, 5, 118],
    ])
    rows = parse_maine_final_excel(
        body, filename="Governor - FINAL.xlsx", election_id="2026-general",
        jurisdiction_id="us:me:statewide", source_id="me-final", fetched_at=NOW,
    )
    assert {row.reporting_unit_name for row in rows} == {"Baring Plt"}
    assert {row.jurisdiction_id for row in rows} == {
        "us:me:municipality:baring-plantation"
    }
    assert sum(row.votes for row in rows) == 118


def test_district_workbook_preserves_split_municipality_and_combined_rows():
    body = _xlsx([
        ["DIST", "CTY", "Municipality", "Alpha", "Beta", "BLANK", "TBC"],
        [None, None, None, "Town A", "Town B", None, None],
        [None, None, None, "Democratic", "Republican", None, None],
        [37, "WAL", "Frankfort", 143, 227, 7, 377],
        [37, "ARO", "Portage Lake/Nashville Plt", 40, 50, 2, 92],
        [37, None, "STATE UOCAVA", 3, 5, 1, 9],
        [None, None, "Total", 186, 282, 10, 478],
        ["DIST", "CTY", "Municipality", "Gamma", "Delta", "BLANK", "TBC"],
        [None, None, None, "Town C", "Town D", None, None],
        [None, None, None, "Democratic", "Republican", None, None],
        [38, "WAL", "Frankfort", 158, 79, 9, 246],
    ])
    rows = parse_maine_final_excel(
        body, filename="Representative to the Legislature - FINAL.xlsx",
        election_id="2026-general", jurisdiction_id="us:me:statewide",
        source_id="me-final", fetched_at=NOW,
    )
    frankfort = [row for row in rows if row.reporting_unit_name == "Frankfort"]
    assert {row.contest_name for row in frankfort} == {
        "Representative to the Legislature District 37",
        "Representative to the Legislature District 38",
    }
    assert sum(row.votes for row in frankfort) == 623
    combined = [row for row in rows if row.reporting_unit_name == "Portage Lake/Nashville Plt"]
    assert {row.jurisdiction_id for row in combined} == {"us:me:statewide"}
    assert all("combined-reporting-unit" in row.reporting_unit_id for row in combined)
    uocava = [row for row in rows if row.vote_mode == VoteMode.UOCAVA]
    assert {row.reporting_unit_name for row in uocava} == {"STATE UOCAVA - District 37"}
    assert sum(row.votes for row in uocava) == 9


def test_unknown_workbook_is_not_silently_treated_as_supported():
    body = _xlsx([["Municipality", "Votes"], ["Newry", 1]])
    try:
        parse_maine_final_excel(
            body, filename="other.xlsx", election_id="2026-general",
            jurisdiction_id="us:me:statewide", source_id="me-final", fetched_at=NOW,
        )
    except ValueError as exc:
        assert "unsupported Maine FINAL workbook" in str(exc)
    else:
        raise AssertionError("unknown Maine workbooks must fail closed")


def test_maine_final_workbook_executes_through_supported_runtime():
    body = _xlsx([
        ["CTY", "Municipality", "Candidate A", "Candidate B", "BLANK", "TBC"],
        [None, None, "A", "B", None, None],
        [None, None, "Independent", "Democratic", None, None],
        ["WAL", "Belmont", 100, 430, 12, 542],
    ])
    manifest = {
        "state": "ME",
        "result_url": "https://www1.maine.gov/sos/files/Governor%20-%20FINAL.xlsx",
        "access_family": "maine_final_xlsx",
        "parser": "election_data_grabber.adapters.maine_final_excel:parse_maine_final_excel",
        "smallest_observed_unit": "municipality",
    }
    evidence = execute_supported_body(
        manifest, body, election_id="2026-general", jurisdiction_id="us:me:statewide",
        source_id="me-final", fetched_at=NOW,
    )
    assert evidence.stage == ExecutionStage.REPLAY_TESTED
    assert evidence.observation_count == 3
    assert evidence.smallest_observed_unit == "municipality"
