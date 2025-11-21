# PCC Tender Decision Scraper

此專案提供一支以 Playwright 建置的自動化爬蟲，能依據機關代碼批次查詢政府電子採購網的「決標」公告並匯出 Excel 表格。

## 安裝需求
1. 安裝 Python 3.10 以上。
2. 安裝套件與瀏覽器內核：
   ```bash
   pip install -r requirements.txt
   playwright install chromium
   ```

## 準備資料
- 將機關代碼放在一個 Excel 檔（xlsx），第一欄為欲查詢的代碼，無標題行亦可。

## 使用方式
```bash
python scraper.py --agency-codes 機關代碼檔案.xlsx --output 匯出檔案.xlsx
```

腳本會逐一填寫「全文查詢」欄位、選擇「標案種類：決標」、設定每頁 100 筆並勾選「僅查詢機關名稱與標案名稱欄位」，然後點擊每一筆結果的「檢視」頁面，擷取下列欄位：公告日期、案件名稱、單位名稱、預算金額、決標金額、得標廠商。

> 注意：此程式需可連線至 https://web.pcc.gov.tw ，若網站有界面調整或額外防爬機制，請視情況調整選擇器。
