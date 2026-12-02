"""전월 대비 인사이트와 랭킹 표 셀 색 표시용 특이점 탐지 (aggregate 결과 기준: {국가: [(id, use_count, user_count), ...]})"""

LOCAL_OUT = 100   # 특정 국가 한정 인기: 나머지 모든 국가에서 이 순위 밖(또는 TOP100 권외)
TOP_K = 20
UP_GAIN = 30      # 랭크업 기준(전월 대비 상승 계단 수)
NEW_TOP = 10      # 신규 진입 기준 순위


def rank_map(grouped: dict, c: str) -> dict:
    return {r[0]: i + 1 for i, r in enumerate(grouped.get(c, []))}


def common_hits(grouped: dict, countries: list, top_k: int = TOP_K) -> dict:
    """{id: [(country, rank, use_count), ...]} 2개국 이상 TOPk 동시 진입"""
    ap = {}
    for c in countries:
        for rank, row in enumerate(grouped.get(c, [])[:top_k]):
            ap.setdefault(row[0], []).append((c, rank + 1, row[1]))
    return {k: v for k, v in ap.items() if len(v) >= 2}


def find_anomalies(grouped: dict, history: list, countries: list, top_k: int = TOP_K) -> dict:
    """history = [전월, 전전월, ...] (최신순). 장기 유지 / 국가 한정 / 랭크업 / 신규 진입"""
    history = [h for h in (history or []) if h]
    cur_rank = {c: rank_map(grouped, c) for c in countries}
    hist_rank = [{c: rank_map(h, c) for c in countries} for h in history]
    out = {"streak": {}, "local": [], "up": [], "new": []}

    for c in countries:
        for r in grouped.get(c, [])[:top_k]:
            item, streak, open_end = r[0], 1, True
            for hr in hist_rank:
                rk = hr[c].get(item)
                if rk is not None and rk <= top_k:
                    streak += 1
                else:
                    open_end = False
                    break
            if streak >= 3:
                out["streak"].setdefault(c, {})[item] = (streak, open_end and bool(hist_rank))

    for c in countries:
        for r in grouped.get(c, [])[:top_k]:
            others = [cur_rank[o].get(r[0]) for o in countries if o != c]
            if all(v is None or v > LOCAL_OUT for v in others):
                out["local"].append({"country": c, "item": r[0], "rank": cur_rank[c][r[0]]})

    if hist_rank:
        prev = hist_rank[0]
        for c in countries:
            for r in grouped.get(c, [])[:top_k]:
                item, rk = r[0], cur_rank[c][r[0]]
                pr = prev[c].get(item)
                if pr is None and rk <= NEW_TOP:
                    out["new"].append({"country": c, "item": item, "rank": rk})
                elif pr is not None and pr - rk >= UP_GAIN:
                    out["up"].append({"country": c, "item": item, "rank": rk, "prev": pr, "gain": pr - rk})
    return out


def anomaly_marks(grouped: dict, history: list, countries: list, top_k: int = TOP_K) -> dict:
    """{국가: {아이템: 태그 문자열}} (장기·국가 한정·랭크업·신규 진입)"""
    a = find_anomalies(grouped, history, countries, top_k)
    marks = {}

    def add(c, item, tag):
        tags = marks.setdefault(c, {}).setdefault(item, [])
        if tag not in tags:
            tags.append(tag)

    for c, d in a["streak"].items():
        for item, (n, plus) in d.items():
            add(c, item, f"장기 {n}개월{'+' if plus else ''}")
    for x in a["local"]:
        add(x["country"], x["item"], "국가 한정")
    for x in a["up"]:
        add(x["country"], x["item"], f"랭크업 ▲{x['gain']}")
    for x in a["new"]:
        add(x["country"], x["item"], "신규 TOP10")
    return {c: {i: " · ".join(t) for i, t in d.items()} for c, d in marks.items()}
