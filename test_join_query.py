#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
JOIN 쿼리 테스트 스크립트
Teams 테이블과 조인하여 팀 로고 정보 가져오기 테스트
"""

import json
import urllib.parse
import urllib.request

LEAGUEPEDIA_API = "https://lol.fandom.com/api.php"

# 테스트: MatchSchedule + Teams JOIN 쿼리
tables = "MatchSchedule=MS, Teams=Team1, Teams=Team2"
fields = [
    "MS.DateTime_UTC",
    "MS.Team1",
    "MS.Team2",
    "MS.Team1Score",
    "MS.Team2Score",
    "MS.Winner",
    "MS.OverviewPage",
    "Team1.Image=Team1Image",
    "Team2.Image=Team2Image",
]

params = {
    "action": "cargoquery",
    "format": "json",
    "tables": tables,
    "fields": ",".join(fields),
    "where": "MS.OverviewPage LIKE '2025 Season World Championship%'",
    "join_on": "MS.Team1=Team1.Name,MS.Team2=Team2.Name",
    "order_by": "MS.DateTime_UTC ASC",
    "limit": "3",
}

url = LEAGUEPEDIA_API + "?" + urllib.parse.urlencode(params, safe="'%")
print("=== Query URL ===")
print(url)
print()

req = urllib.request.Request(url, headers={"User-Agent": "lol_worlds-scraper/1.0"})

try:
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read()
    result = json.loads(data.decode("utf-8"))

    if "error" in result:
        print("=== API Error ===")
        print(json.dumps(result["error"], indent=2, ensure_ascii=False))
    elif "cargoquery" in result:
        rows = result["cargoquery"]
        print(f"=== Success! Found {len(rows)} matches ===\n")

        if rows:
            print("=== First Match Keys ===")
            print(list(rows[0]["title"].keys()))
            print()

            print("=== First Match Data ===")
            print(json.dumps(rows[0]["title"], indent=2, ensure_ascii=False))
    else:
        print("=== Unexpected Response ===")
        print(json.dumps(result, indent=2, ensure_ascii=False))

except Exception as e:
    print(f"=== Exception ===")
    print(f"{type(e).__name__}: {e}")
