#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
네이버 e스포츠 API를 통해 LOL Worlds 일정/결과를 수집해 JSON으로 저장합니다.

API 엔드포인트:
  https://esports-api.game.naver.com/service/v2/schedule/month

사용:
  pip install requests
  python main.py --year 2025 --out lol_worlds_2025.json
"""

import json
import sys
import argparse
from datetime import datetime
from zoneinfo import ZoneInfo

import requests

KST = ZoneInfo("Asia/Seoul")
API_BASE_URL = "https://esports-api.game.naver.com/service/v2/schedule/month"

def parse_int_safe(x):
    """정수 변환, 실패 시 None 반환."""
    try:
        return int(x)
    except Exception:
        return None

def iso_utc(ts_ms_or_str):
    """밀리초 timestamp 또는 ISO 문자열을 UTC ISO로 변환."""
    if ts_ms_or_str is None:
        return None
    try:
        if isinstance(ts_ms_or_str, (int, float)):
            dt = datetime.fromtimestamp(ts_ms_or_str / 1000, tz=ZoneInfo("UTC"))
        else:
            dt = datetime.fromisoformat(str(ts_ms_or_str).replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=ZoneInfo("UTC"))
            else:
                dt = dt.astimezone(ZoneInfo("UTC"))
        return dt.isoformat()
    except Exception:
        return None

def iso_kst(ts_ms_or_str):
    """밀리초 timestamp 또는 ISO 문자열을 KST ISO로 변환."""
    if ts_ms_or_str is None:
        return None
    try:
        if isinstance(ts_ms_or_str, (int, float)):
            dt = datetime.fromtimestamp(ts_ms_or_str / 1000, tz=ZoneInfo("UTC")).astimezone(KST)
        else:
            dt = datetime.fromisoformat(str(ts_ms_or_str).replace("Z", "+00:00")).astimezone(KST)
        return dt.isoformat()
    except Exception:
        return None

def classify_finished(item):
    """상태/스코어로 종료 여부 판정."""
    status = (item.get("status") or "").upper()

    # 명시적인 경기 전 상태
    if status in ("BEFORE", "SCHEDULED", "예정", "TBD"):
        return False

    # 명시적인 종료 상태
    if status in ("RESULT", "FINISHED", "END", "ENDED", "종료"):
        return True

    # 스코어가 양쪽 다 존재하고, 둘 중 하나라도 0보다 크면 종료
    s1 = item.get("score", {}).get("team1")
    s2 = item.get("score", {}).get("team2")
    if s1 is not None and s2 is not None and (s1 > 0 or s2 > 0):
        return True

    # 시작 시간이 현재보다 과거인데 스코어가 있으면 종료
    try:
        dt = datetime.fromisoformat(item["datetime_kst"])
        if dt < datetime.now(tz=KST) and (s1 is not None or s2 is not None) and (s1 > 0 or s2 > 0):
            return True
    except Exception:
        pass

    return False

def normalize_match_from_api(game):
    """API 응답 데이터를 공통 스키마로 변환."""
    try:
        home_team = game.get("homeTeam") or {}
        away_team = game.get("awayTeam") or {}

        # 팀 정보가 없으면 None 반환
        if not home_team or not away_team:
            return None

        # 승자 판정
        winner_code = game.get("winner")
        winner_name = None
        if winner_code == "HOME":
            winner_name = home_team.get("name")
        elif winner_code == "AWAY":
            winner_name = away_team.get("name")

        # 스코어 처리 (0도 유효한 점수)
        home_score = game.get("homeScore")
        away_score = game.get("awayScore")
        s1 = parse_int_safe(home_score) if home_score is not None else None
        s2 = parse_int_safe(away_score) if away_score is not None else None

        # 승자가 없지만 스코어가 있으면 계산
        if winner_name is None and s1 is not None and s2 is not None:
            if s1 > s2:
                winner_name = home_team.get("name")
            elif s2 > s1:
                winner_name = away_team.get("name")

        # 날짜시간 변환
        start_date = game.get("startDate")
        dt_utc_iso = iso_utc(start_date)
        dt_kst_iso = iso_kst(start_date)

        item = {
            "datetime_utc": dt_utc_iso,
            "datetime_kst": dt_kst_iso,
            "overview_page": "LOL Worlds",
            "phase": game.get("title"),
            "round": game.get("title"),
            "best_of": parse_int_safe(game.get("maxMatchCount")),
            "teams": {
                "team1": {
                    "name": home_team.get("name"),
                    "logo": home_team.get("imageUrl")
                },
                "team2": {
                    "name": away_team.get("name"),
                    "logo": away_team.get("imageUrl")
                },
            },
            "score": {"team1": s1, "team2": s2} if (s1 is not None or s2 is not None) else {"team1": 0, "team2": 0},
            "winner": winner_name,
            "status": game.get("matchStatus"),
            "venue": game.get("stadium"),
            "vod": None,  # API에 VOD 정보가 없는 경우
        }
        item["finished"] = classify_finished(item)
        return item
    except Exception as e:
        print(f"Error normalizing match: {e}", file=sys.stderr)
        return None

def fetch_month_schedule(year, month):
    """API에서 특정 월의 일정 가져오기."""
    url = API_BASE_URL
    params = {
        "month": f"{year}-{month:02d}",
        "topLeagueId": "world_championship",
        "relay": "false"
    }

    try:
        print(f"API 요청 중: {month}월...", file=sys.stderr)
        response = requests.get(url, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()

        matches = []
        # API 구조: content.matches 배열에 직접 경기 데이터가 있음
        game_list = data.get("content", {}).get("matches", [])

        for game in game_list:
            match = normalize_match_from_api(game)
            if match:
                matches.append(match)

        print(f"  -> {len(matches)}개 경기 발견", file=sys.stderr)
        return matches

    except requests.exceptions.RequestException as e:
        print(f"API 요청 실패 ({month}월): {e}", file=sys.stderr)
        return []
    except Exception as e:
        print(f"데이터 파싱 실패 ({month}월): {e}", file=sys.stderr)
        return []

def main():
    parser = argparse.ArgumentParser(description="Fetch LOL Worlds schedule from Naver Esports API")
    parser.add_argument("--year", type=int, default=datetime.now(tz=KST).year, help="대상 연도 (기본: 현재 연도)")
    parser.add_argument("--out", type=str, default=None, help="저장 경로 (지정 없으면 STDOUT)")
    parser.add_argument("--months", type=str, default="10,11", help="크롤링할 월 (쉼표로 구분, 기본: 10,11)")
    args = parser.parse_args()

    # 월 파싱
    months_to_crawl = [int(m.strip()) for m in args.months.split(",")]
    all_matches = []

    # 각 월별로 API 호출
    for month in months_to_crawl:
        matches = fetch_month_schedule(args.year, month)
        all_matches.extend(matches)

    # 중복 제거 (팀명 + 날짜시간 기준)
    seen = set()
    unique_matches = []
    for m in all_matches:
        key = (
            m.get("teams", {}).get("team1", {}).get("name"),
            m.get("teams", {}).get("team2", {}).get("name"),
            m.get("datetime_kst"),
            m.get("score", {}).get("team1"),
            m.get("score", {}).get("team2"),
        )
        if key not in seen:
            seen.add(key)
            unique_matches.append(m)

    matches = unique_matches

    # 연도 필터링 (안전장치)
    def year_ok(m):
        ts = m.get("datetime_kst")
        if not ts:
            return True
        try:
            return datetime.fromisoformat(ts).year == args.year
        except Exception:
            return True

    matches = [m for m in matches if year_ok(m)]

    # 시간순 정렬
    matches.sort(key=lambda x: x.get("datetime_utc") or "")

    # 과거/예정 분리
    past = [m for m in matches if m.get("finished")]
    upcoming = [m for m in matches if not m.get("finished")]

    out_json = {
        "tournament": "LOL Worlds",
        "year": args.year,
        "updated_at": datetime.now(tz=KST).isoformat(),
        "source": {
            "name": "Naver Esports API",
            "url": "https://esports-api.game.naver.com/service/v2/schedule/month"
        },
        "counts": {
            "total": len(matches),
            "past": len(past),
            "upcoming": len(upcoming)
        },
        "past_matches": past,
        "upcoming_matches": upcoming,
        "all_matches": matches
    }

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(out_json, f, ensure_ascii=False, indent=2)
        print(f"완료: {args.out} (총 {len(matches)}경기, 종료 {len(past)}, 예정 {len(upcoming)})", file=sys.stderr)
    else:
        print(json.dumps(out_json, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
