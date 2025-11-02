#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
올해(기본: 현지시간 기준 연도) LOL 월드 챔피언십(LOL Worlds, Season World Championship)
일정/결과를 Leaguepedia Cargo API에서 가져와 JSON으로 저장/출력합니다.

- 데이터 소스: https://lol.fandom.com (Leaguepedia) Cargo API
- 대상 테이블: MatchSchedule
- 주요 필드: DateTime_UTC, Team1, Team2, Team1Score, Team2Score, Winner, BestOf, Round, Phase, OverviewPage

사용법:
  python lol_worlds_schedule_to_json.py
  python lol_worlds_schedule_to_json.py --year 2025
  python lol_worlds_schedule_to_json.py --out lol_worlds_2025.json
"""

import json
import sys
import argparse
import urllib.parse
import urllib.request
import time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

LEAGUEPEDIA_API = "https://lol.fandom.com/api.php"
KST = ZoneInfo("Asia/Seoul")

def cargo_query(tables, fields, where=None, order_by=None, join_on=None, limit=500, offset=0):
    params = {
        "action": "cargoquery",
        "format": "json",
        "tables": tables,
        "fields": ",".join(fields),
        "limit": str(limit),
        "offset": str(offset),
    }
    if where:
        params["where"] = where
    if order_by:
        params["order_by"] = order_by
    if join_on:
        params["join_on"] = join_on

    url = LEAGUEPEDIA_API + "?" + urllib.parse.urlencode(params, safe="'%")
    req = urllib.request.Request(url, headers={"User-Agent": "lol_worlds-scraper/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read()
    return json.loads(data.decode("utf-8"))

def fetch_lol_worlds_matches(year: int):
    # Teams 테이블과 JOIN하여 팀 로고 이미지도 가져옴
    tables = "MatchSchedule=MS, Teams=Team1, Teams=Team2"
    fields = [
        "MS.DateTime_UTC",
        "MS.Team1",
        "MS.Team2",
        "MS.Team1Score",
        "MS.Team2Score",
        "MS.Winner",
        "MS.BestOf",
        "MS.Round",
        "MS.Phase",
        "MS.OverviewPage",
        "Team1.Image=Team1Image",
        "Team2.Image=Team2Image",
    ]
    where = f"MS.OverviewPage LIKE '{year} Season World Championship%'"
    join_on = "MS.Team1=Team1.Name,MS.Team2=Team2.Name"
    order_by = "MS.DateTime_UTC ASC"

    all_rows = []
    offset = 0
    while True:
        payload = cargo_query(tables, fields, where=where, order_by=order_by, join_on=join_on, limit=500, offset=offset)
        if "error" in payload:
            error_code = payload["error"].get("code", "unknown")
            error_info = payload["error"].get("info", "Unknown error")
            print(f"API Error ({error_code}): {error_info}", file=sys.stderr)
            break
        rows = payload.get("cargoquery", [])
        if not rows:
            break
        all_rows.extend([r["title"] for r in rows])
        offset += 500
        if offset > 10000:
            break
        # Leaguepedia API 권장: 쿼리 사이 1-2초 딜레이
        if rows:  # 더 많은 데이터가 있을 경우만
            time.sleep(1.5)
    return all_rows

def normalize_row(row: dict):
    # API는 필드명을 공백으로 변환하여 반환 (예: "MS.DateTime_UTC" -> "MS DateTime UTC")
    # 여러 가능한 키 이름을 시도
    def get_field(row, *possible_keys):
        for key in possible_keys:
            if key in row and row[key]:
                return row[key]
        return None

    dt_utc_raw = get_field(row, "MS DateTime UTC", "DateTime UTC", "MS.DateTime_UTC", "DateTime_UTC")
    dt_utc = None
    dt_kst = None
    if dt_utc_raw:
        dt_utc = datetime.strptime(dt_utc_raw, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
        dt_kst = dt_utc.astimezone(KST)

    team1 = get_field(row, "MS Team1", "Team1", "MS.Team1")
    team2 = get_field(row, "MS Team2", "Team2", "MS.Team2")
    team1_logo = get_field(row, "Team1Image", "Team1 Image")
    team2_logo = get_field(row, "Team2Image", "Team2 Image")

    def to_int_or_none(x):
        try:
            return int(x) if x not in (None, "") else None
        except ValueError:
            return None

    t1s = to_int_or_none(get_field(row, "MS Team1Score", "Team1Score", "MS.Team1Score"))
    t2s = to_int_or_none(get_field(row, "MS Team2Score", "Team2Score", "MS.Team2Score"))
    winner_field = get_field(row, "MS Winner", "Winner", "MS.Winner")
    winner = None
    if winner_field in ("1", "2"):
        winner = team1 if winner_field == "1" else team2

    best_of = to_int_or_none(get_field(row, "MS BestOf", "BestOf", "MS.BestOf"))

    return {
        "datetime_utc": dt_utc.isoformat() if dt_utc else None,
        "datetime_kst": dt_kst.isoformat() if dt_kst else None,
        "overview_page": get_field(row, "MS OverviewPage", "OverviewPage", "MS.OverviewPage"),
        "phase": get_field(row, "MS Phase", "Phase", "MS.Phase"),
        "round": get_field(row, "MS Round", "Round", "MS.Round"),
        "best_of": best_of,
        "teams": {
            "team1": {
                "name": team1,
                "logo": team1_logo,
            },
            "team2": {
                "name": team2,
                "logo": team2_logo,
            },
        },
        "score": {
            "team1": t1s,
            "team2": t2s,
        } if (t1s is not None or t2s is not None) else None,
        "winner": winner,
    }

def split_by_time(matches_norm):
    now = datetime.now(tz=KST)
    past, upcoming = [], []
    for m in matches_norm:
        dt_kst = datetime.fromisoformat(m["datetime_kst"]) if m["datetime_kst"] else None
        finished = False
        if m["winner"]:
            finished = True
        elif dt_kst and dt_kst < now and m.get("score") is not None:
            finished = True
        (past if finished else upcoming).append(m)
    return past, upcoming

def main():
    parser = argparse.ArgumentParser(description="Fetch LOL Worlds schedule & results to JSON (via Leaguepedia Cargo API)")
    parser.add_argument("--year", type=int, default=datetime.now(tz=KST).year, help="대상 연도 (기본: KST 기준 현재 연도)")
    parser.add_argument("--out", type=str, default=None, help="저장 파일 경로 (지정하지 않으면 STDOUT)")
    args = parser.parse_args()

    rows = fetch_lol_worlds_matches(args.year)
    normalized = [normalize_row(r) for r in rows]
    past, upcoming = split_by_time(normalized)

    out_json = {
        "tournament": "LOL Worlds",
        "year": args.year,
        "updated_at": datetime.now(tz=KST).isoformat(),
        "source": {
            "name": "Leaguepedia (lol.fandom.com) Cargo API",
            "tables": ["MatchSchedule"],
            "reference": "Module:CargoDeclare/MatchSchedule"
        },
        "counts": {
            "total": len(normalized),
            "past": len(past),
            "upcoming": len(upcoming)
        },
        "past_matches": past,
        "upcoming_matches": upcoming,
        "all_matches": normalized
    }

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(out_json, f, ensure_ascii=False, indent=2)
        print(f"Wrote JSON to {args.out} (total={len(normalized)}, past={len(past)}, upcoming={len(upcoming)})")
    else:
        print(json.dumps(out_json, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
