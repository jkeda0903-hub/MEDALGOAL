import json
import os
import threading
from datetime import datetime

import openpyxl

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
LOG_PATH = os.path.join(DATA_DIR, "submissions_log.jsonl")
PENDING_PATH = os.path.join(DATA_DIR, "pending_sync.jsonl")

EXCEL_PATH = os.environ.get(
    "SPORTSCLUB_EXCEL_PATH",
    r"C:\Users\USER\Documents\개발자료_클라우드\제19회_강원학교스포츠클럽축제_종목별입상학교.xlsx",
)

SHEET_NAME = "종목별 입상학교"
HEADER_ROW = 3
FIRST_DATA_ROW = 4

SPORTS = [
    "치어리딩", "연식야구", "육상", "줄넘기", "배드민턴", "넷볼", "축구", "배구", "농구",
    "3X3농구", "킨볼", "피구", "족구", "탁구", "얼티미트", "스포츠스태킹", "플로어볼",
    "풋살", "티볼", "디스크골프", "디스크 윷놀이", "프리테니스", "핸드볼", "K-POP댄스", "검도",
]

DIVISIONS = ["여초부", "남초부", "여중부", "남중부", "여고부", "남고부"]

RANKS = {
    "1위": 4,       # column D
    "2위": 5,       # column E
    "3위-①": 6,    # column F
    "3위-②": 7,    # column G
}

COL_A_SPORT_NO = 1
COL_B_SPORT = 2
COL_C_DIVISION = 3

_lock = threading.Lock()

os.makedirs(DATA_DIR, exist_ok=True)


class ValidationError(Exception):
    pass


def get_row(sport: str, division: str) -> int:
    if sport not in SPORTS:
        raise ValidationError(f"알 수 없는 종목입니다: {sport}")
    if division not in DIVISIONS:
        raise ValidationError(f"알 수 없는 구분(부)입니다: {division}")
    sport_idx = SPORTS.index(sport)
    division_idx = DIVISIONS.index(division)
    return FIRST_DATA_ROW + sport_idx * len(DIVISIONS) + division_idx


def get_col(rank: str) -> int:
    if rank not in RANKS:
        raise ValidationError(f"알 수 없는 순위입니다: {rank}")
    return RANKS[rank]


def _append_jsonl(path: str, record: dict):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def _read_jsonl(path: str):
    if not os.path.exists(path):
        return []
    records = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def _rewrite_jsonl(path: str, records: list):
    with open(path, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def record_submission(sport, division, rank, school_name, submitted_by=""):
    entry = {
        "sport": sport,
        "division": division,
        "rank": rank,
        "school_name": school_name,
        "submitted_by": submitted_by,
        "submitted_at": datetime.now().isoformat(timespec="seconds"),
    }
    _append_jsonl(LOG_PATH, entry)
    return entry


def latest_submissions() -> dict:
    """Key: (sport, division, rank) -> latest entry dict, from the full log."""
    records = _read_jsonl(LOG_PATH)
    latest = {}
    for r in records:
        key = (r["sport"], r["division"], r["rank"])
        latest[key] = r
    return latest


def write_entry_to_excel(sport, division, rank, school_name):
    """Write a single cell to the live excel file. Raises on failure."""
    row = get_row(sport, division)
    col = get_col(rank)
    with _lock:
        wb = openpyxl.load_workbook(EXCEL_PATH)
        ws = wb[SHEET_NAME]
        ws.cell(row=row, column=col, value=school_name)
        wb.save(EXCEL_PATH)


def queue_pending(entry: dict):
    _append_jsonl(PENDING_PATH, entry)


def get_pending() -> list:
    return _read_jsonl(PENDING_PATH)


def clear_pending():
    _rewrite_jsonl(PENDING_PATH, [])


def sync_pending_to_excel():
    """Retry writing every pending entry (in order) to the excel file.
    Only entries that still fail remain queued."""
    pending = get_pending()
    if not pending:
        return {"synced": 0, "remaining": 0}
    remaining = []
    synced = 0
    for entry in pending:
        try:
            write_entry_to_excel(
                entry["sport"], entry["division"], entry["rank"], entry["school_name"]
            )
            synced += 1
        except PermissionError:
            remaining.append(entry)
    _rewrite_jsonl(PENDING_PATH, remaining)
    return {"synced": synced, "remaining": len(remaining)}


def submit(sport, division, rank, school_name, submitted_by=""):
    """Record + attempt live excel write. Returns (entry, synced: bool, error: str|None)."""
    school_name = school_name.strip()
    if not school_name:
        raise ValidationError("학교명을 입력해주세요.")

    entry = record_submission(sport, division, rank, school_name, submitted_by)

    try:
        write_entry_to_excel(sport, division, rank, school_name)
        return entry, True, None
    except PermissionError:
        queue_pending(entry)
        return entry, False, (
            "엑셀 파일이 다른 프로그램에서 열려 있어 즉시 반영되지 않았습니다. "
            "제출 내용은 안전하게 저장되었으며, 파일을 닫은 후 관리자 페이지에서 동기화할 수 있습니다."
        )
    except FileNotFoundError:
        queue_pending(entry)
        return entry, False, "엑셀 파일을 찾을 수 없습니다. 관리자에게 문의해주세요."
    except Exception as e:  # noqa: BLE001
        queue_pending(entry)
        return entry, False, f"엑셀 반영 중 오류가 발생했습니다: {e}"


def read_excel_table():
    """Read the current live state of D:G for every (sport, division) row."""
    wb = openpyxl.load_workbook(EXCEL_PATH, data_only=True)
    ws = wb[SHEET_NAME]
    table = []
    no = 1
    for sport in SPORTS:
        for division in DIVISIONS:
            row = get_row(sport, division)
            values = {
                rank: ws.cell(row=row, column=col).value or ""
                for rank, col in RANKS.items()
            }
            table.append({
                "no": no,
                "sport": sport,
                "division": division,
                **values,
            })
        no += 1
    return table


def excel_file_status():
    exists = os.path.exists(EXCEL_PATH)
    mtime = None
    if exists:
        mtime = datetime.fromtimestamp(os.path.getmtime(EXCEL_PATH)).isoformat(timespec="seconds")
    return {"path": EXCEL_PATH, "exists": exists, "modified_at": mtime}
