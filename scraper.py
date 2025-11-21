"""
Automated scraper for PCC tender decision announcements.

This script reads a list of agency identifiers from an Excel file, submits
queries to the PCC bulletin website, and exports the extracted tender details
into an Excel workbook.
"""
import argparse
import asyncio
from dataclasses import dataclass
from typing import Iterable, List

import pandas as pd
from playwright.async_api import async_playwright, Browser, Page

TARGET_URL = "https://web.pcc.gov.tw/prkms/tender/common/bulletion/indexBulletion"


@dataclass
class TenderRecord:
    announcement_date: str
    case_name: str
    agency_name: str
    budget: str
    award_amount: str
    winner: str

    def as_dict(self) -> dict:
        return {
            "公告日期": self.announcement_date,
            "案件名稱": self.case_name,
            "單位名稱": self.agency_name,
            "預算金額": self.budget,
            "決標金額": self.award_amount,
            "得標廠商": self.winner,
        }


async def read_agency_codes(path: str) -> List[str]:
    df = pd.read_excel(path)
    if df.empty:
        return []
    # Use the first column as the agency code list.
    return [str(value).strip() for value in df.iloc[:, 0].dropna().tolist() if str(value).strip()]


async def set_filters(page: Page, agency_code: str) -> None:
    await page.goto(TARGET_URL)

    await page.get_by_label("全文查詢").fill(agency_code)

    # 標案種類: 決標
    await page.get_by_label("標案種類").select_option(label="決標")

    # 每頁筆數: 100
    await page.get_by_label("每頁筆數").select_option(label="100")

    # 查詢欄位: 僅查詢機關名稱與標案名稱欄位
    query_scope = page.get_by_label("僅查詢機關名稱與標案名稱欄位")
    if await query_scope.is_checked() is False:
        await query_scope.check()

    await page.get_by_role("button", name="查詢").click()
    await page.wait_for_timeout(1_000)
    await page.wait_for_selector("a:has-text(檢視)")


def _locator_after_label(page: Page, label: str):
    return page.locator(f"//td[contains(normalize-space(.), '{label}')]/following-sibling::td[1]")


async def extract_detail(page: Page) -> TenderRecord:
    def sanitize(text: str | None) -> str:
        return text.strip() if text else ""

    async def read(label: str) -> str:
        locator = _locator_after_label(page, label)
        if await locator.count() == 0:
            return ""
        return sanitize(await locator.first.inner_text())

    announcement_date = await read("公告日期")
    case_name = await read("標案名稱") or await read("案件名稱")
    agency_name = await read("機關名稱") or await read("機關")
    budget = await read("預算金額")
    award_amount = await read("決標金額")
    winner = await read("得標廠商") or await read("得標廠商名稱")

    return TenderRecord(
        announcement_date=announcement_date,
        case_name=case_name,
        agency_name=agency_name,
        budget=budget,
        award_amount=award_amount,
        winner=winner,
    )


async def scrape_agency(page: Page, agency_code: str) -> List[TenderRecord]:
    await set_filters(page, agency_code)

    records: List[TenderRecord] = []
    view_links = page.locator("a:has-text(檢視)")
    count = await view_links.count()

    for index in range(count):
        async with page.context.expect_page() as popup_info:
            await view_links.nth(index).click()
        detail_page = await popup_info.value
        try:
            await detail_page.wait_for_load_state()
            records.append(await extract_detail(detail_page))
        finally:
            await detail_page.close()

    return records


async def run(agency_codes: Iterable[str], output: str) -> None:
    async with async_playwright() as p:
        browser: Browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()

        all_records: List[TenderRecord] = []
        for code in agency_codes:
            print(f"Processing agency code: {code}")
            records = await scrape_agency(page, code)
            all_records.extend(records)

        await browser.close()

    if not all_records:
        print("No records captured.")
        return

    df = pd.DataFrame([record.as_dict() for record in all_records])
    df.to_excel(output, index=False)
    print(f"Saved {len(all_records)} records to {output}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Scrape PCC tender decision announcements.")
    parser.add_argument("--agency-codes", required=True, help="Path to Excel file containing agency codes.")
    parser.add_argument("--output", default="tenders.xlsx", help="Output Excel filename.")
    return parser


async def main_async(args: argparse.Namespace) -> None:
    codes = await read_agency_codes(args.agency_codes)
    if not codes:
        print("No agency codes found in the provided Excel file.")
        return

    await run(codes, args.output)


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
