#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
네이버 e스포츠(LOL Worlds) 일정/결과를 렌더링된 HTML/내장 상태에서 스크레이핑해
JSON으로 저장/출력합니다. (API 직접 호출 X)

대상: https://game.naver.com/esports/League_of_Legends/schedule/world_championship
방식:
  1) Playwright로 페이지 렌더링
  2) window.__APOLLO_STATE__/__NEXT_DATA__ 등 내장 상태에서 매치 객체 탐색 (우선)
  3) 실패 시 DOM에서 카드형 리스트를 파싱 (후순위)
  4) 팀 로고는 내장 상태 또는 <img> src/alt에서 수집

사용:
  pip install playwright
  python -m playwright install chromium
  python main.py --year 2025 --out lol_worlds_2025.json
"""

import json
import re
import time
import argparse
from datetime import datetime
from zoneinfo import ZoneInfo

from playwright.sync_api import sync_playwright

KST = ZoneInfo("Asia/Seoul")
BASE_URL = "https://game.naver.com/esports/League_of_Legends/schedule/world_championship"

def parse_int_safe(x):
    try:
        return int(x)
    except Exception:
        return None

def iso_kst(ts_ms_or_str):
    """밀리초 timestamp(int) 또는 ISO 문자열을 ISO(KST)로 변환."""
    if ts_ms_or_str is None:
        return None
    try:
        if isinstance(ts_ms_or_str, (int, float)):
            dt = datetime.fromtimestamp(ts_ms_or_str / 1000, tz=ZoneInfo("UTC")).astimezone(KST)
        else:
            # 다양한 형태 허용
            dt = datetime.fromisoformat(str(ts_ms_or_str).replace("Z", "+00:00")).astimezone(KST)
        return dt.isoformat()
    except Exception:
        return None

def classify_finished(item):
    """상태/스코어로 종료 여부 판정."""
    status = (item.get("status") or "").upper()
    # 네이버 e스포츠 상태 코드
    if status in ("RESULT", "FINISHED", "END", "ENDED", "종료"):
        return True
    # 스코어가 양쪽 다 존재하면 종료로 간주
    s1 = item.get("score", {}).get("team1")
    s2 = item.get("score", {}).get("team2")
    if s1 is not None and s2 is not None:
        return True
    # 시작 시간이 현재보다 과거인데 스코어가 있으면 종료
    try:
        dt = datetime.fromisoformat(item["datetime_kst"])
        if dt < datetime.now(tz=KST) and (s1 is not None or s2 is not None):
            return True
    except Exception:
        pass
    return False

def normalize_match(raw):
    """내장 상태/DOM에서 얻은 원시 데이터를 공통 스키마로 변환."""
    t1 = raw.get("team1_name") or raw.get("homeTeam") or raw.get("team1")
    t2 = raw.get("team2_name") or raw.get("awayTeam") or raw.get("team2")
    t1_logo = raw.get("team1_logo") or raw.get("homeLogo")
    t2_logo = raw.get("team2_logo") or raw.get("awayLogo")
    bo = parse_int_safe(raw.get("bestOf") or raw.get("bo"))
    # 0도 유효한 점수이므로 or 대신 if is not None 사용
    s1 = parse_int_safe(raw.get("team1_score") if raw.get("team1_score") is not None else raw.get("homeScore"))
    s2 = parse_int_safe(raw.get("team2_score") if raw.get("team2_score") is not None else raw.get("awayScore"))
    winner = raw.get("winner_name")
    if winner is None and s1 is not None and s2 is not None:
        if s1 > s2:
            winner = t1
        elif s2 > s1:
            winner = t2
    phase = raw.get("phase") or raw.get("stage") or raw.get("round_name")
    round_name = raw.get("round") or raw.get("round_name")
    overview = "LOL Worlds"

    dt_utc_iso = raw.get("datetime_utc")
    dt_kst_iso  = raw.get("datetime_kst")
    # 일부는 밀리초 timestamp로 들어올 수 있음
    if not dt_kst_iso and raw.get("startTime"):
        dt_kst_iso = iso_kst(raw["startTime"])
    if not dt_utc_iso and raw.get("startTime"):
        try:
            dt_utc_iso = datetime.fromtimestamp(raw["startTime"]/1000, tz=ZoneInfo("UTC")).isoformat()
        except Exception:
            dt_utc_iso = None

    item = {
        "datetime_utc": dt_utc_iso,
        "datetime_kst": dt_kst_iso,
        "overview_page": overview,
        "phase": phase,
        "round": round_name,
        "best_of": bo,
        "teams": {
            "team1": {"name": t1, "logo": t1_logo},
            "team2": {"name": t2, "logo": t2_logo},
        },
        "score": ({"team1": s1, "team2": s2} if (s1 is not None or s2 is not None) else None),
        "winner": winner,
        "status": raw.get("status"),
        "venue": raw.get("venue"),
        "vod": raw.get("vod"),
    }
    item["finished"] = classify_finished(item)
    return item

def extract_from_next_data(page):
    """window.__NEXT_DATA__에서 네이버 e스포츠 일정 데이터 추출."""
    next_data = page.evaluate("() => window.__NEXT_DATA__ || null")
    matches = []

    if not next_data:
        return matches

    try:
        # schedule.monthSchedule 배열에서 경기 정보 추출
        month_schedule = next_data.get("props", {}).get("initialState", {}).get("schedule", {}).get("monthSchedule", [])

        for day_group in month_schedule:
            schedules = day_group.get("schedules", [])
            for game in schedules:
                try:
                    home_team = game.get("homeTeam") or {}
                    away_team = game.get("awayTeam") or {}

                    # 팀 정보가 없으면 스킵
                    if not home_team or not away_team:
                        continue

                    # 승자 판정
                    winner_code = game.get("winner")
                    winner_name = None
                    if winner_code == "HOME":
                        winner_name = home_team.get("name")
                    elif winner_code == "AWAY":
                        winner_name = away_team.get("name")

                    raw = {
                        "team1_name": home_team.get("name"),
                        "team2_name": away_team.get("name"),
                        "team1_logo": home_team.get("imageUrl"),
                        "team2_logo": away_team.get("imageUrl"),
                        "team1_score": game.get("homeScore"),
                        "team2_score": game.get("awayScore"),
                        "winner_name": winner_name,
                        "bestOf": game.get("maxMatchCount"),
                        "phase": game.get("title"),
                        "round": game.get("title"),
                        "startTime": game.get("startDate"),
                        "status": game.get("matchStatus"),
                        "venue": game.get("stadium"),
                    }
                    matches.append(normalize_match(raw))
                except Exception as game_error:
                    # 개별 경기 파싱 에러는 무시하고 계속 진행
                    continue
    except Exception as e:
        print(f"Error parsing __NEXT_DATA__: {e}", file=__import__("sys").stderr)

    return matches

def extract_from_dom(page):
    """
    DOM에서 카드형 매치를 파싱.
    - 셀렉터는 변경될 수 있으니 몇 가지 후보를 순차 시도.
    - 팀명은 텍스트/alt, 로고는 img[src] 사용.
    """
    candidates = []
    # 후보 컨테이너(ul/section/article 등)
    containers = page.query_selector_all("section,div,ul,main")
    for c in containers:
        items = c.query_selector_all("li,article,div")
        for el in items:
            text = (el.inner_text() or "").strip()
            # 대략적인 매치 카드 판별 (팀 이름과 시간/상태 키워드 포함)
            if not text:
                continue
            if any(k in text for k in ["종료", "예정", "플레이인", "스위스", "8강", "4강", "결승", "Play-In", "Swiss", "Quarterfinal", "Semifinal", "Final"]):
                # 팀 후보(강제적/휴리스틱)
                imgs = el.query_selector_all("img")
                logos = [img.get_attribute("src") for img in imgs if img.get_attribute("src")]
                alts  = [img.get_attribute("alt") for img in imgs if img.get_attribute("alt")]

                # 팀명 추출(텍스트 + alt 혼합)
                # 텍스트에서 대문자/한글 팀 토큰을 대충 추림
                name_tokens = re.findall(r"[A-Za-z0-9\.&' ]{2,}|[가-힣A-Za-z0-9]+", text)
                # 흔한 팀명 키워드 힌트(과적합 방지: 느슨하게)
                hint = ["T1","GEN","젠지","KT","한화","DRX","G2","TES","BLG","FNC","CFO","AL","PSG","FLY","MKOI","100","Vivo","KOI","Whales","CFO","CTBC"]
                candidates_names = [t.strip() for t in name_tokens if len(t.strip())>=2 and (any(h.lower() in t.lower() for h in hint))]
                # 최소 2개 팀이 있어야 함
                if len(set(candidates_names)) >= 2:
                    # 시간 추출
                    # "YYYY-MM-DD hh:mm" 또는 "10월 25일 01:00" 같은 패턴
                    m_date = re.search(r"(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}|[0-1]?\d월\s*[0-3]?\d일\s*\(\S\)\s*\d{1,2}:\d{2})", text)
                    dt_kst = None
                    if m_date:
                        # 실제 파싱은 복잡하니 문자열만 살려두고 후처리 스킴은 생략(옵셔널)
                        dt_kst = None

                    # 스코어 추출
                    m_score = re.findall(r"\b(\d+)\s*[: ]\s*(\d+)\b", text)
                    s1 = s2 = None
                    if m_score:
                        s1, s2 = m_score[0]
                        s1 = parse_int_safe(s1); s2 = parse_int_safe(s2)

                    # 상태
                    status = "종료" if "종료" in text else ("예정" if "예정" in text else None)

                    raw = {
                        "team1_name": list(dict.fromkeys(candidates_names))[0],
                        "team2_name": list(dict.fromkeys(candidates_names))[1],
                        "team1_logo": logos[0] if logos else None,
                        "team2_logo": logos[1] if len(logos) > 1 else None,
                        "team1_score": s1, "team2_score": s2,
                        "status": status,
                        "datetime_kst": dt_kst,
                    }
                    candidates.append(normalize_match(raw))
    # 중복 제거(팀1/팀2/시간 키 기준)
    uniq = []
    seen = set()
    for m in candidates:
        key = (m["teams"]["team1"]["name"], m["teams"]["team2"]["name"], m["datetime_kst"], m["score"]["team1"] if m["score"] else None, m["score"]["team2"] if m["score"] else None)
        if key not in seen:
            uniq.append(m); seen.add(key)
    return uniq

def auto_scroll(page, max_sec=8):
    """무한스크롤 대비 페이지 하단까지 스크롤."""
    t0 = time.time()
    last_height = 0
    while time.time() - t0 < max_sec:
        page.mouse.wheel(0, 8000)
        page.wait_for_timeout(300)
        cur = page.evaluate("() => document.body.scrollHeight")
        if cur == last_height:
            break
        last_height = cur

def main():
    parser = argparse.ArgumentParser(description="Scrape LOL Worlds schedule/results from Naver Esports (HTML rendered)")
    parser.add_argument("--year", type=int, default=datetime.now(tz=KST).year, help="대상 연도 (기본: 현재 연도)")
    parser.add_argument("--out", type=str, default=None, help="저장 경로 (지정 없으면 STDOUT)")
    parser.add_argument("--months", type=str, default="10,11", help="크롤링할 월 (쉼표로 구분, 기본: 10,11)")
    args = parser.parse_args()

    # 월 파싱
    months_to_crawl = [int(m.strip()) for m in args.months.split(",")]
    all_matches = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(locale="ko-KR", timezone_id="Asia/Seoul")
        page = context.new_page()
        page.set_default_timeout(60000)

        # 각 월별로 크롤링
        for month_idx, month in enumerate(months_to_crawl):
            print(f"크롤링 중: {month}월 ({month_idx + 1}/{len(months_to_crawl)})...", file=__import__("sys").stderr)

            # 월별 URL로 접근
            url = f"{BASE_URL}?date={args.year}-{month:02d}"
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(3000)
            auto_scroll(page, max_sec=8)

            # 데이터 추출
            matches = extract_from_next_data(page)

            if matches:
                all_matches.extend(matches)
                print(f"  -> {len(matches)}개 경기 발견", file=__import__("sys").stderr)
            else:
                print(f"  -> 데이터 없음", file=__import__("sys").stderr)

        # DOM 파싱 시도 (백업)
        if not all_matches:
            all_matches = extract_from_dom(page)

        browser.close()

    # 중복 제거 (gameId나 팀명+시간 기준)
    seen = set()
    unique_matches = []
    for m in all_matches:
        # 고유 키 생성 (팀명 + 날짜시간)
        key = (
            m.get("teams", {}).get("team1", {}).get("name"),
            m.get("teams", {}).get("team2", {}).get("name"),
            m.get("datetime_kst"),
            m.get("score", {}).get("team1") if m.get("score") else None,
            m.get("score", {}).get("team2") if m.get("score") else None,
        )
        if key not in seen:
            seen.add(key)
            unique_matches.append(m)

    matches = unique_matches

    # 연도 필터링(안전장치: 페이지가 이전/다음 연도 섞여 있을 가능성 희박하지만 방지용)
    def year_ok(m):
        # datetime_kst 기준 연도 확인
        ts = m.get("datetime_kst")
        if not ts:
            return True
        try:
            return datetime.fromisoformat(ts).year == args.year
        except Exception:
            return True

    matches = [m for m in matches if year_ok(m)]

    # 과거/예정 분리
    past = [m for m in matches if m.get("finished")]
    upcoming = [m for m in matches if not m.get("finished")]

    out_json = {
        "tournament": "LOL Worlds",
        "year": args.year,
        "updated_at": datetime.now(tz=KST).isoformat(),
        "source": {
            "name": "Naver Esports (rendered HTML/state)",
            "url": BASE_URL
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
        print(f"Wrote JSON to {args.out} (total={len(matches)}, past={len(past)}, upcoming={len(upcoming)})")
    else:
        print(json.dumps(out_json, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
