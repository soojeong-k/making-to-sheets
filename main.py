from calendar import monthrange
from datetime import date

import config
from aggregator import aggregate_by_booth, aggregate_by_template, aggregate_global
from confluence_client import build_making_body, ensure_child_page, set_page_body
from date_utils import get_confluence_title, get_previous_month_range, get_sheet_tab_prefix
from analysis import anomaly_marks
from insight_generator import generate_insights
from sheets_client import (
    create_worksheet,
    format_worksheet_dimensions,
    get_spreadsheet,
    write_making_tab,
)
from zetta_client import build_global_query, fetch_insight_query, fetch_making_data, replace_date_range


HISTORY_MONTHS = 5  # 장기 상위권 유지 판단용 (리포트 월 포함 최대 6개월)


def _month_range_back(year: int, month: int, back: int) -> tuple:
    """오늘(year, month) 기준 리포트 월(전월)에서 back개월 더 이전 달의 (시작, 끝) 날짜"""
    y, m = year, month - 1 - back
    while m <= 0:
        m += 12
        y -= 1
    return f"{y}-{m:02d}-01", f"{y}-{m:02d}-{monthrange(y, m)[1]:02d}"


def _fetch_history(base_query: str, today: date) -> list:
    """[전월, 전전월, ...] 부스/템플릿 집계 목록 (최신순). 조회 실패한 달은 건너뜀"""
    history = []
    for back in range(1, HISTORY_MONTHS + 1):
        s, e = _month_range_back(today.year, today.month, back)
        try:
            rows = fetch_making_data(replace_date_range(base_query, s, e), api_key=config.ZETTA_API_KEY)
        except Exception as exc:  # noqa: BLE001
            print(f"[making-to-sheets] {s[:7]} 이력 조회 실패, 건너뜀: {exc}")
            history.append(None)
            continue
        history.append({
            "booth": aggregate_by_booth(rows, config.COUNTRIES, config.RANKING_TOP_N, exclude_ids=config.BOOTH_EXCLUDE_IDS),
            "template": aggregate_by_template(rows, config.COUNTRIES, config.RANKING_TOP_N),
        })
        print(f"[making-to-sheets] {s[:7]} 이력 {len(rows)}개 행")
    return history


def run():
    today = date.today()
    start, end = get_previous_month_range(today.year, today.month)
    tab_prefix = get_sheet_tab_prefix(today.year, today.month)
    confluence_title = get_confluence_title(today.year, today.month)

    booth_tab = f"{tab_prefix}_부스랭킹_국가별"
    template_tab = f"{tab_prefix}_템플릿랭킹_국가별"
    # Prefix to avoid Confluence space-wide title collision with other pipelines (e.g. zetta-to-sheets)
    confluence_child_title = f"[만들기] {confluence_title}"

    print(f"[making-to-sheets] 조회 기간: {start} ~ {end}")

    # Zetta 데이터 조회
    query = fetch_insight_query(config.MAKING_INSIGHT_SHORT_ID, api_key=config.ZETTA_API_KEY)
    query = replace_date_range(query, start, end)
    rows = fetch_making_data(query, api_key=config.ZETTA_API_KEY)
    print(f"[making-to-sheets] 총 {len(rows)}개 행 조회")

    # 집계
    booth_grouped = aggregate_by_booth(rows, config.COUNTRIES, config.RANKING_TOP_N, exclude_ids=config.BOOTH_EXCLUDE_IDS)
    template_grouped = aggregate_by_template(rows, config.COUNTRIES, config.RANKING_TOP_N)

    # 전체 국가 기준 집계 (국가 필터 제거 후 별도 조회)
    global_rows = fetch_making_data(build_global_query(query), api_key=config.ZETTA_API_KEY)
    print(f"[making-to-sheets] 전체 국가 {len(global_rows)}개 행 조회")
    booth_global = aggregate_global(global_rows, 'boothId', config.RANKING_TOP_N, exclude_ids=config.BOOTH_EXCLUDE_IDS)
    template_global = aggregate_global(global_rows, 'templateId', config.RANKING_TOP_N)

    history = _fetch_history(query, today)
    booth_hist = [h["booth"] if h else None for h in history]
    prev_booth = booth_hist[0] if booth_hist else None
    prev_template = history[0]["template"] if history and history[0] else None

    # Google Sheets
    spreadsheet = get_spreadsheet(config.GOOGLE_SHEET_ID, config.GOOGLE_CREDENTIALS_PATH)
    existing_tabs = [ws.title for ws in spreadsheet.worksheets()]

    if booth_tab not in existing_tabs:
        ws = create_worksheet(spreadsheet, booth_tab)
        write_making_tab(ws, booth_grouped, "boothId", include_thumbnail=True)
        format_worksheet_dimensions(ws, spreadsheet, num_countries=len(config.COUNTRIES), include_thumbnail=True)
        print(f"[making-to-sheets] '{booth_tab}' 탭 생성 완료")
    else:
        print(f"[making-to-sheets] '{booth_tab}' 이미 존재, 스킵")

    if template_tab not in existing_tabs:
        ws = create_worksheet(spreadsheet, template_tab)
        write_making_tab(ws, template_grouped, "templateId")
        format_worksheet_dimensions(ws, spreadsheet, num_countries=len(config.COUNTRIES))
        print(f"[making-to-sheets] '{template_tab}' 탭 생성 완료")
    else:
        print(f"[making-to-sheets] '{template_tab}' 이미 존재, 스킵")

    # Confluence
    print(f"[making-to-sheets] Confluence '{confluence_child_title}' 페이지 업데이트 중...")
    child_page_id = ensure_child_page(
        config.CONFLUENCE_BASE_URL,
        config.CONFLUENCE_PAGE_ID,
        config.CONFLUENCE_TOKEN,
        confluence_child_title,
    )
    insights_html = generate_insights(booth_grouped, template_grouped, config.COUNTRIES, booth_global, template_global,
                                     prev_booth=prev_booth, prev_template=prev_template)
    body = build_making_body(booth_grouped, template_grouped, config.COUNTRIES, insights_html,
                             booth_marks=anomaly_marks(booth_grouped, booth_hist, config.COUNTRIES) if prev_booth else None)
    set_page_body(config.CONFLUENCE_BASE_URL, child_page_id, config.CONFLUENCE_TOKEN, body)
    print(f"[making-to-sheets] 완료: Confluence '{confluence_child_title}'")


if __name__ == "__main__":
    run()
