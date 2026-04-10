import requests
from bs4 import BeautifulSoup
from flask import Flask, render_template_string
import yfinance as yf
import re

app = Flask(__name__)

class OilEngine:
    @staticmethod
    def get_latest_data():
        # 1. 💹 1년 장기 데이터 분석 (동일)
        try:
            tickers = {"DXY": "DX-Y.NYB", "USD": "KRW=X", "JPY": "JPYKRW=X", 
                       "EUR": "EURKRW=X", "GBP": "GBPKRW=X", "CNY": "CNYKRW=X", 
                       "AUD": "AUDKRW=X", "WTI": "CL=F"}
            history = yf.download(list(tickers.values()), period="1y", interval="1d")['Close']
            
            curr_dxy, avg_dxy = history["DX-Y.NYB"].iloc[-1], history["DX-Y.NYB"].mean()
            curr_usd, avg_usd = history["KRW=X"].iloc[-1], history["KRW=X"].mean()
            
            dxy_dev = (curr_dxy - avg_dxy) / avg_dxy
            usd_dev = (curr_usd - avg_usd) / avg_usd
            diff = usd_dev - dxy_dev
            
            if diff < -0.02: krw_val = "💎 1년 대비 고가치 (원화 독자 강세)"
            elif diff > 0.02: krw_val = "⚠️ 1년 대비 저가치 (원화 독자 약세)"
            else: krw_val = "⚖️ 1년 평균 수준 (달러와 동조)"

            fx = {k: history[v].iloc[-1] for k, v in tickers.items() if k not in ["WTI", "DXY"]}
            wti = history["CL=F"].iloc[-5:].mean()
        except:
            curr_usd, krw_val, wti, curr_dxy = 1410.0, "분석 불가", 85.0, 104.0
            fx = {"USD": 1410.0, "JPY": 9.2, "EUR": 1520.0, "GBP": 1780.0, "CNY": 195.0, "AUD": 920.0}

        # 2. 🛢️ 유가 수집 (전략 변경: Raw Text 정규식 검색)
        targets = ["California", "New York", "Texas", "Japan", "Germany", "U.K.", "China", "Australia"]
        scraped = {k: None for k in targets}
        fallback = {"California": 1.35, "New York": 0.98, "Texas": 0.82, "Japan": 174.5, "Germany": 1.88, "U.K.": 1.45, "China": 8.05, "Australia": 1.95}
        
        session = requests.Session()
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36',
            'Accept-Language': 'en-US,en;q=0.9'
        }

        # [미국 데이터 수집 - AAA]
        try:
            res = session.get("https://gasprices.aaa.com/state-gas-price-averages/", headers=headers, timeout=10)
            for s in ["California", "New York", "Texas"]:
                m = re.search(fr"{s}.*?\$([\d\.]+)", res.text, re.DOTALL | re.IGNORECASE)
                if m: scraped[s] = round(float(m.group(1)) / 3.785, 3)
        except: pass

        # [글로벌 데이터 수집 - GPP]
        try:
            # 사이트 구조가 막힐 경우를 대비해 페이지의 '원시 텍스트'를 긁어옵니다.
            res = session.get("https://www.globalpetrolprices.com/gasoline_prices/", headers=headers, timeout=15)
            # HTML 태그 사이의 값들을 더 잘 찾기 위해 BeautifulSoup의 stripped_strings 활용
            soup = BeautifulSoup(res.text, 'html.parser')
            raw_content = " ".join(list(soup.stripped_strings))
            
            for k in ["Japan", "Germany", "U.K.", "China", "Australia"]:
                # 국가명 바로 뒤에 나오는 숫자를 찾음 (예: Japan 174.50)
                m = re.search(fr"{k}\s+([\d\.,]+)", raw_content, re.IGNORECASE)
                if m:
                    val = m.group(1).replace(',', '')
                    scraped[k] = float(val)
        except: pass

        # 3. 데이터 통합 및 비교
        seoul_gas = ((wti / 158.9) * curr_usd) + 1050
        cur_map = {"California":"USD", "New York":"USD", "Texas":"USD", "Japan":"JPY", "Germany":"EUR", "U.K.":"GBP", "China":"CNY", "Australia":"AUD"}
        
        final_list = []
        for k in targets:
            price = scraped[k] if scraped[k] is not None else fallback[k]
            krw_converted = price * fx[cur_map[k]]
            final_list.append({
                "name": k, "local": f"{price:,.2f} {cur_map[k]}", "krw": krw_converted,
                "status": "🍀 저렴" if krw_converted < seoul_gas else "🔥 비쌈",
                "is_live": scraped[k] is not None
            })

        return {
            "seoul": seoul_gas, "krw_val": krw_val, "usd": curr_usd, "dxy": curr_dxy,
            "oil_list": sorted(final_list, key=lambda x: x['krw'], reverse=True)
        }

@app.route('/')
def index():
    d = OilEngine.get_latest_data()
    return render_template_string(f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <title>Global Oil Analytics</title>
        <style>
            body {{ background: #0d1117; font-family: 'Pretendard', sans-serif; color: #c9d1d9; padding: 20px; }}
            .container {{ max-width: 850px; margin: 0 auto; }}
            .header {{ background: #161b22; padding: 40px; border-radius: 24px; border: 1px solid #30363d; text-align: center; margin-bottom: 30px; }}
            .seoul-price {{ font-size: 4.5em; font-weight: 900; color: #f2cc60; margin: 5px 0; }}
            .badge-krw {{ background: #238636; color: white; padding: 8px 16px; border-radius: 30px; font-weight: bold; font-size: 0.9em; }}
            .data-table {{ width: 100%; border-collapse: separate; border-spacing: 0 10px; }}
            .data-table td {{ background: #161b22; padding: 20px; border-top: 1px solid #30363d; border-bottom: 1px solid #30363d; }}
            .data-table td:first-child {{ border-left: 1px solid #30363d; border-radius: 15px 0 0 15px; }}
            .data-table td:last-child {{ border-right: 1px solid #30363d; border-radius: 0 15px 15px 0; }}
            .live-dot {{ color: #3fb950; font-size: 0.8em; margin-right: 5px; }}
            .fixed-dot {{ color: #484f58; font-size: 0.8em; margin-right: 5px; }}
            .status-btn {{ padding: 5px 12px; border-radius: 6px; font-size: 0.8em; font-weight: bold; }}
            .status-cheap {{ background: rgba(63, 185, 80, 0.15); color: #3fb950; }}
            .status-expensive {{ background: rgba(248, 81, 73, 0.15); color: #f85149; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <div style="color: #8b949e; margin-bottom: 10px;">📍 서울 휘발유 추정가</div>
                <div class="seoul-price">{d['seoul']:,.0f}원</div>
                <div style="margin: 20px 0;"><span class="badge-krw">{d['krw_val']}</span></div>
                <div style="color: #8b949e; font-size: 0.85em;">DXY: {d['dxy']:.2f} | USD: {d['usd']:,.1f}원</div>
            </div>

            <table class="data-table">
                <tbody>
                    {"".join([f'''
                    <tr>
                        <td width="35%">
                            <span class="{"live-dot" if x['is_live'] else "fixed-dot"}">{"●" if x['is_live'] else "○"}</span>
                            <b style="font-size:1.1em;">{x['name']}</b><br>
                            <small style="color:#8b949e;">{x['local']}</small>
                        </td>
                        <td width="35%" style="text-align:center;">
                            <span style="color:#f2cc60; font-size:1.3em; font-weight:bold;">{x['krw']:,.0f}원</span>
                        </td>
                        <td width="30%" style="text-align:right;">
                            <span class="status-btn {"status-cheap" if "저렴" in x['status'] else "status-expensive"}">
                                {x['status']}
                            </span>
                        </td>
                    </tr>
                    ''' for x in d['oil_list']])}
                </tbody>
            </table>
            <div style="text-align: center; color: #484f58; font-size: 0.8em; margin-top: 30px;">
                ● 실시간 데이터 수집됨 | ○ 내부 예비 데이터 사용
            </div>
        </div>
    </body>
    </html>
    """)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)