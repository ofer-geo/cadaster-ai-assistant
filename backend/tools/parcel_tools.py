from langchain.tools import tool

from backend.database.repository import (
    get_current_parcel_records,
    get_current_parcels_by_uids,
    get_parcel_statistics,
    get_parcel_versions,
    get_parcel_history,
    get_parcel_overlaps,
)

@tool
def get_current_parcel(parcel_uid: str) -> list[dict]:
    """Return all current records for a specific cadastral parcel.

    Use this when the user asks about the current approved or in-process
    versions of a parcel.

    Args:
        parcel_uid: Parcel identifier, for example PAR-003.
    """
    return get_current_parcel_records(parcel_uid)


@tool
def get_parcel_history_tool(parcel_uid: str) -> dict:
    """Return the full version history of a cadastral parcel.

    Use this when the user asks about previous versions, geometry changes,
    validity dates, or the historical lifecycle of a parcel.

    Args:
        parcel_uid: Parcel identifier, for example PAR-003.
    """
    return get_parcel_history(parcel_uid)


@tool
def get_parcels_by_area(
    area_name: str | None = None,
    status: str | None = None,
    lifecycle: str = "current",
) -> list[dict]:
    """List parcels, optionally within an administrative area.

    Use this when the user asks to list or show parcels, for example:
    - which parcels are located in a named area;
    - approved or in-process parcels in an area;
    - retired (historical) parcels, in an area or in the whole database.

    For now, the administrative area is matched against district names.

    Args:
        area_name: Optional district name, for example Mjini.
            Omit it to list parcels from all districts.
        status: Optional status: approved, in_process, or retired.
        lifecycle:
            current for parcels valid today (default);
            retired for historical parcel versions that are no longer valid;
            all for both.
    """
    if status == "retired":
        lifecycle, status = "retired", None

    return get_parcel_versions(
        area_name=area_name,
        status=status,
        lifecycle=lifecycle,
    )


@tool
def get_parcel_overlaps_tool(
    area_name: str | None = None,
    area_type: str | None = None,
    parcel_uid: str | None = None,
) -> list[dict]:
    """Return current parcel overlap conflicts.

    Use this when the user asks:
    - which parcels overlap;
    - whether a specific parcel overlaps another parcel;
    - which overlaps exist in a named administrative area.

    Args:
        area_name: Optional administrative area name, for example Mjini.
        area_type: Administrative level, currently only district.
        parcel_uid: Optional parcel identifier, for example PAR-003.
    """
    return get_parcel_overlaps(
        area_name=area_name,
        area_type=area_type,
        parcel_uid=parcel_uid,
    )

@tool
def get_parcel_statistics_tool(
    status: str | None = None,
    district_name: str | None = None,
    lifecycle: str = "current",
) -> dict:
    """Return parcel counts and aggregate statistics.

    Use this when the user asks:
    - how many current parcels exist;
    - how many retired parcels exist;
    - how many parcels ever existed;
    - how many approved or in-process parcels exist;
    - how many parcels exist in a district;
    - how many retired parcels exist in a district.

    Args:
        status: Optional parcel status, such as approved or in_process.
        district_name: Optional district name, for example Mjini.
        lifecycle:
            current for active parcel versions;
            retired for historical parcel versions;
            all for all parcel versions.
    """
    return get_parcel_statistics(
        status=status,
        district_name=district_name,
        lifecycle=lifecycle,
    )


SHOW_ON_MAP_TOOL_NAME = "show_parcels_on_map"


@tool(SHOW_ON_MAP_TOOL_NAME)
def show_parcels_on_map(parcel_uids: list[str]) -> dict:
    """Show specific parcels on the map and zoom to their extent.

    The map normally displays every parcel returned by the other tools.
    Call this tool when the map should focus on a specific set of parcels:
    - the user asks to show, zoom to, locate, or highlight parcels;
    - the user refers to parcels from earlier in the conversation
      ("zoom to it", "show them on the map");
    - your answer focuses on a subset of a larger result,
      for example a single example overlap out of many.

    When this tool is called, the map shows only these parcels.

    Args:
        parcel_uids: Parcel identifiers, for example ["PAR-1036", "PAR-1037"].
            For an overlap, pass both parcels of the pair.
    """
    records = get_current_parcels_by_uids(parcel_uids)
    found = {record["parcel_uid"].upper() for record in records}

    return {
        "shown_on_map": records,
        "not_found": [
            uid for uid in parcel_uids if uid.strip().upper() not in found
        ],
    }
