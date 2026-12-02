import re

from analysis import common_hits


def _fmt(n: int) -> str:
    return f"{n:,}"


def _tmpl_id_cell(item_id: str) -> str:
    link = f'https://web.zepeto.me/share/template/{item_id}'
    return f'<code>{item_id}</code> <a href="{link}">[링크]</a>'


def _thumb_cell(item_id: str) -> str:
    url = f"http://cdn-asset.zepeto.me/assets/{item_id}/thumbnail"
    img = (
        f'<ac:image ac:alt="{item_id}" ac:width="50">'
        f'<ri:url ri:value="{url}"/>'
        f'</ac:image>'
    )
    return _td(img)


def _th(text: str) -> str:
    return (
        f'<th class="highlight-#f0f0f0" data-highlight-colour="#f0f0f0" style="background-color:#f0f0f0;padding:6px 10px;text-align:center;'
        f'white-space:nowrap;border:1px solid #ddd;">{text}</th>'
    )


def _td(text: str, align: str = "center") -> str:
    return f'<td style="padding:5px 10px;text-align:{align};border:1px solid #ddd;">{text}</td>'


def _table(header_row: str, body_rows: list) -> str:
    rows_html = "".join(f"<tr>{r}</tr>" for r in body_rows)
    return (
        '<table style="border-collapse:collapse;width:auto;margin-bottom:12px;">'
        f"<thead><tr>{header_row}</tr></thead>"
        f"<tbody>{rows_html}</tbody>"
        "</table>"
    )


def _usage_summary_section(booth_grouped: dict, template_grouped: dict, countries: list, booth_global: list = None,
                           template_global: list = None, prev_booth: dict = None, prev_template: dict = None) -> str:
    booth_global = booth_global or []
    template_global = template_global or []
    header = (
        _th("국가") +
        _th("부스 TOP1 ID") + _th("부스 썸네일") + _th("부스 TOP1 use_count") +
        _th("템플릿 TOP1 ID") + _th("템플릿 TOP1 use_count")
    )
    rows = []
    for c in countries:
        booth = booth_grouped.get(c, [])
        tmpl = template_grouped.get(c, [])
        b1_id = f'<code>{booth[0][0]}</code>' if booth else "-"
        b1_use = _fmt(booth[0][1]) if booth else "-"
        t1_id = _tmpl_id_cell(tmpl[0][0]) if tmpl else "-"
        t1_use = _fmt(tmpl[0][1]) if tmpl else "-"
        rows.append(
            _td(f"<strong>{c}</strong>") +
            _td(b1_id, align="left") +
            (_thumb_cell(booth[0][0]) if booth else _td("-")) +
            _td(b1_use) +
            _td(t1_id, align="left") + _td(t1_use)
        )

    # 전체 국가 합산 기준 TOP1
    ab_id = f'<code>{booth_global[0][0]}</code>' if booth_global else "-"
    ab_use = _fmt(booth_global[0][1]) if booth_global else "-"
    at_id = _tmpl_id_cell(template_global[0][0]) if template_global else "-"
    at_use = _fmt(template_global[0][1]) if template_global else "-"
    rows.append(
        _td("<strong>전체</strong>") +
        _td(ab_id, align="left") +
        (_thumb_cell(booth_global[0][0]) if booth_global else _td("-")) +
        _td(ab_use) +
        _td(at_id, align="left") + _td(at_use)
    )
    ins = _top1_insights(booth_grouped, prev_booth, countries, "부스") + _top1_insights(template_grouped, prev_template, countries, "템플릿")
    return "<h3>국가별 TOP1 요약</h3>" + _ul(ins) + _table(header, rows)


def _per_user_section(booth_grouped: dict, countries: list, booth_global: list = None, prev_booth: dict = None) -> str:
    booth_global = booth_global or []
    header = _th("국가") + _th("총 use_count") + _th("총 user_count") + _th("1인당 평균 사용")
    rows = []
    for c in countries:
        items = booth_grouped.get(c, [])
        if not items:
            rows.append(_td(f"<strong>{c}</strong>") + _td("-") + _td("-") + _td("-"))
            continue
        total_use = sum(r[1] for r in items)
        total_user = sum(r[2] for r in items)
        ratio = total_use / total_user if total_user else 0
        rows.append(
            _td(f"<strong>{c}</strong>") +
            _td(_fmt(total_use)) +
            _td(_fmt(total_user)) +
            _td(f"{ratio:.2f}")
        )

    # 전체 국가 합산
    grand_use = sum(r[1] for r in booth_global)
    grand_user = sum(r[2] for r in booth_global)
    grand_ratio = grand_use / grand_user if grand_user else 0
    rows.append(
        _td("<strong>전체</strong>") +
        _td(_fmt(grand_use)) +
        _td(_fmt(grand_user)) +
        _td(f"{grand_ratio:.2f}")
    )
    return "<h3>1인당 평균 사용 횟수 (부스 기준)</h3>" + _ul(_per_user_insights(booth_grouped, prev_booth, countries)) + _table(header, rows)


_HL_BG, _HL_BORDER, _HL_FG = "#fff3b0", "#e0c040", "#c0392b"


def _highlight_row(row_html: str) -> str:
    row_html = row_html.replace('<td style="padding:5px 10px;', f'<td class="highlight-{_HL_BG}" data-highlight-colour="{_HL_BG}" style="background-color:{_HL_BG};padding:5px 10px;')
    return row_html.replace("<code>", f'<code style="color:{_HL_FG};font-weight:bold;">')


def _cross_country_section(grouped: dict, countries: list, label: str, top_k: int = 20, show_thumbnail: bool = False,
                           show_usage: bool = False, prev: dict = None) -> str:
    appearances: dict = {}
    for c in countries:
        for rank, row in enumerate(grouped.get(c, [])[:top_k]):
            item_id = row[0]
            appearances.setdefault(item_id, []).append((c, rank + 1, row[1]))

    hits = sorted(
        [(k, v) for k, v in appearances.items() if len(v) >= 2],
        key=lambda x: (-len(x[1]), -sum(u for _c, _r, u in x[1])),
    )
    title = f"<h3>공통 인기 {label} (TOP{top_k} 기준)</h3>"
    if not hits:
        return title + f"<p>2개국 이상 TOP{top_k} 동시 진입 항목 없음</p>"

    kept = set(common_hits(prev, countries, top_k)) if prev else set()
    header = _th("ID") + (_th("thumbnail") if show_thumbnail else "") + _th("진입 국가 수")
    if show_usage:
        header += _th("총 사용량(use_count)")
    header += _th("국가별 순위" + (" (사용량)" if show_usage else ""))
    is_template = (label == "템플릿")
    rows = []
    for item_id, app_list in hits:
        ranked = sorted(app_list, key=lambda x: x[1])
        if show_usage:
            country_ranks = " · ".join(f"{c} #{r} ({_fmt(u)})" for c, r, u in ranked)
        else:
            country_ranks = " · ".join(f"{c} #{r}" for c, r, _u in ranked)
        id_html = _tmpl_id_cell(item_id) if is_template else f'<code>{item_id}</code>'
        row = _td(id_html, align="left")
        if show_thumbnail:
            row += _thumb_cell(item_id)
        row += _td(str(len(app_list)))
        if show_usage:
            row += _td(_fmt(sum(u for _c, _r, u in app_list)))
        row += _td(country_ranks, align="left")
        rows.append(_highlight_row(row) if item_id in kept else row)
    legend = (
        f'<p><span style="background-color:{_HL_BG};border:1px solid {_HL_BORDER};padding:2px 8px;">'
        f'<span style="color:{_HL_FG};"><strong>강조 표시</strong></span></span> = 전월에도 공통 인기 {label}'
        f'(2개국 이상 TOP{top_k})이었던 항목 ({len(kept & {k for k, _ in hits})}개)</p>'
        if kept else ""
    )
    return title + _ul(_common_insights(grouped, prev, countries, label, top_k)) + legend + _table(header, rows)


# ───────────────────────── 표별 인사이트 (전월 대비 포함) ─────────────────────────
_CC_FINAL = {"US": False, "KR": True, "JP": False, "ID": False, "FR": True}  # 국가 코드 읽기의 받침 여부


def _josa(word: str, with_final: str, without_final: str) -> str:
    """word 뒤에 붙는 조사 선택 (국가 코드는 읽기 기준, 한글은 마지막 글자 받침 기준)"""
    if word in _CC_FINAL:
        return with_final if _CC_FINAL[word] else without_final
    ch = word[-1]
    if "가" <= ch <= "힣":
        return with_final if (ord(ch) - 0xAC00) % 28 else without_final
    return without_final


def _ul(sentences: list) -> str:
    if not sentences:
        return ""
    return '<ul style="line-height:1.8">' + "".join(f"<li>{s}</li>" for s in sentences) + "</ul>"


def _chg(cur, prev) -> str:
    if not prev:
        return ""
    d = (cur - prev) / prev * 100
    return f"{'▲' if d >= 0 else '▼'} {abs(d):.1f}%"


def _top1_insights(grouped: dict, prev: dict, countries: list, label: str) -> list:
    tops = {c: grouped[c][0] for c in countries if grouped.get(c)}
    if not tops:
        return []
    out = []
    ids = {}
    for c, r in tops.items():
        ids.setdefault(r[0], []).append(c)
    groups = sorted(((k, cs) for k, cs in ids.items() if len(cs) >= 2), key=lambda kv: -len(kv[1]))
    if groups:
        for item, cs in groups:
            out.append(f"{len(tops)}개국 중 {len(cs)}개국({', '.join(cs)})의 TOP1 {label}{_josa(label,'이','가')} <code>{item}</code>로 같습니다.")
    else:
        out.append(f"국가마다 TOP1 {label}{_josa(label,'이','가')} 모두 다릅니다.")
    if prev:
        changed = [c for c in tops if prev.get(c) and prev[c][0][0] != tops[c][0]]
        if prev and not changed:
            out.append(f"<strong>전월 대비</strong> 모든 국가에서 TOP1 {label}{_josa(label,'이','가')} 유지되었습니다.")
    return out


def _per_user_insights(booth_grouped: dict, prev: dict, countries: list) -> list:
    def ratio(g, c):
        items = g.get(c, [])
        use, user = sum(r[1] for r in items), sum(r[2] for r in items)
        return (use / user, use, user) if user else None

    cur = {c: ratio(booth_grouped, c) for c in countries}
    cur = {c: v for c, v in cur.items() if v}
    if not cur:
        return []
    hi, lo = max(cur, key=lambda c: cur[c][0]), min(cur, key=lambda c: cur[c][0])
    out = [f"1인당 평균 사용 횟수는 {hi}{_josa(hi,'이','가')} {cur[hi][0]:.2f}회로 가장 높고 {lo}{_josa(lo,'이','가')} {cur[lo][0]:.2f}회로 가장 낮습니다."]
    if prev:
        pv = {c: ratio(prev, c) for c in cur}
        pv = {c: v for c, v in pv.items() if v}
        if pv:
            d = {c: (cur[c][0] - pv[c][0]) / pv[c][0] * 100 for c in pv}
            up, dn = max(d, key=d.get), min(d, key=d.get)
            out.append(
                f"<strong>전월 대비</strong> 1인당 평균 사용은 {up}{_josa(up,'이','가')} {pv[up][0]:.2f} → {cur[up][0]:.2f}회({_chg(cur[up][0], pv[up][0])})로 가장 크게 늘었고, "
                f"{dn}{_josa(dn,'은','는')} {pv[dn][0]:.2f} → {cur[dn][0]:.2f}회({_chg(cur[dn][0], pv[dn][0])})로 변했습니다."
            )
    return out


def _common_insights(grouped: dict, prev: dict, countries: list, label: str, top_k: int = 20) -> list:
    hits = common_hits(grouped, countries, top_k)
    if not hits:
        return []
    n = len(hits)
    four = sum(1 for v in hits.values() if len(v) >= 4)
    out = [f"2개국 이상 TOP{top_k}에 동시 진입한 {label}{_josa(label,'은','는')} <strong>{n}개</strong>이며, 이 중 4개국 이상 진입은 {four}개입니다."]
    best = max(hits, key=lambda k: (len(hits[k]), sum(u for _c, _r, u in hits[k])))
    ranks = " · ".join(f"{c} #{r}" for c, r, _u in sorted(hits[best], key=lambda x: x[1]))
    out.append(f"가장 많은 국가에서 인기를 얻은 {label}{_josa(label,'은','는')} <code>{best}</code>({len(hits[best])}개국: {ranks})입니다.")
    top_use = max(hits, key=lambda k: sum(u for _c, _r, u in hits[k]))
    if top_use != best:
        out.append(f"공통 인기 {label} 중 사용량 합계가 가장 큰 것은 <code>{top_use}</code>({_fmt(sum(u for _c, _r, u in hits[top_use]))}회)입니다.")
    if prev:
        ph = common_hits(prev, countries, top_k)
        if ph:
            kept = len(set(hits) & set(ph))
            if kept:
                out.append(f"<strong>전월 대비</strong> 직전 달에도 공통 인기였던 {label}{_josa(label,'은','는')} {kept}개입니다.")
    return out


def _summary_section(booth_b: list, per_user_b: list, common_booth_b: list, template_b: list, common_tmpl_b: list) -> str:
    def strip(t):
        return re.sub(r"</?strong>", "", t)

    lines = []
    for label, bullets in (("TOP1 부스", booth_b), ("TOP1 템플릿", template_b), ("1인당 평균 사용", per_user_b),
                           ("공통 인기 부스", common_booth_b), ("공통 인기 템플릿", common_tmpl_b)):
        if not bullets:
            continue
        if label.startswith("TOP1"):  # TOP1이 같은 국가 그룹이 여러 개면 모두 표기
            lines.append(f"<strong>{label}</strong>: " + " ".join(strip(b) for b in bullets))
            continue
        mom = next((b for b in bullets if "전월 대비" in b), "")
        lines.append(f"<strong>{label}</strong>: " + " ".join(x for x in (strip(bullets[0]), strip(mom)) if x))
    return ("<h3>주요 인사이트</h3>" + _ul(lines)) if lines else ""


def generate_insights(booth_grouped: dict, template_grouped: dict, countries: list, booth_global: list = None,
                      template_global: list = None, prev_booth: dict = None, prev_template: dict = None) -> str:
    booth_global = booth_global or []
    template_global = template_global or []
    return "".join([
        _summary_section(
            _top1_insights(booth_grouped, prev_booth, countries, "부스"),
            _per_user_insights(booth_grouped, prev_booth, countries),
            _common_insights(booth_grouped, prev_booth, countries, "부스"),
            _top1_insights(template_grouped, prev_template, countries, "템플릿"),
            _common_insights(template_grouped, prev_template, countries, "템플릿"),
        ),
        _usage_summary_section(booth_grouped, template_grouped, countries, booth_global, template_global,
                               prev_booth, prev_template),
        "<br />",
        _per_user_section(booth_grouped, countries, booth_global, prev_booth),
        "<br />",
        _cross_country_section(booth_grouped, countries, "부스", show_thumbnail=True, show_usage=True, prev=prev_booth),
        "<br />",
        _cross_country_section(template_grouped, countries, "템플릿", show_usage=True, prev=prev_template),
    ])
