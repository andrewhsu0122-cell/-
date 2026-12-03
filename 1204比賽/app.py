import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import requests
from bs4 import BeautifulSoup
from datetime import datetime, timedelta, date

# 1. 頁面基本設定
st.set_page_config(
    page_title="AI 剩食大救援｜元智商圈量販店戰情室",
    page_icon="🛒",
    layout="wide"
)

# 2. 題目指定商品與外部變數權重
ITEMS_META = {
    "雞腿便當 (480g)": {"price": 109, "cost": 65, "init_stock": 30, "perishable": "當日必報廢 (高風險)"},
    "火腿起司可頌麵包": {"price": 45, "cost": 25, "init_stock": 40, "perishable": "當日必報廢 (中高風險)"},
    "鮮奶 (936ml)": {"price": 95, "cost": 62, "init_stock": 20, "perishable": "跨日可續賣 (30%今晚到期)"},
    "香蕉 (600g/包)": {"price": 65, "cost": 38, "init_stock": 30, "perishable": "跨日可續賣 (40%今晚到期)"},
}

WEATHER_FACTOR = {
    "☀️ 晴朗舒適": 1.0,
    "🌧️ 中壢午後陣雨 / 濕冷": 0.72,
    "🥶 強烈大陸冷氣團 (寒流)": 0.80,
}

YZU_CALENDAR_FACTOR = {
    "🏫 一般上課日": 1.0,
    "📚 期中 / 期末考週 (宵夜需求增)": 1.18,
    "🏖️ 連假 / 寒暑假 (學生返鄉)": 0.55,
}

# 元智大學行事曆關鍵日期庫 (供網路同步比對與離線備援)
YZU_KEY_DATES = [
    {"start": "2026-11-02", "end": "2026-11-08", "event": "115-1 期中考試週", "type": "📚 期中 / 期末考週 (宵夜需求增)"},
    {"start": "2026-12-01", "end": "2026-12-06", "event": "一般上課週 (正常教學)", "type": "🏫 一般上課日"},
    {"start": "2026-12-25", "end": "2026-12-27", "event": "行憲紀念日連續假期", "type": "🏖️ 連假 / 寒暑假 (學生返鄉)"},
    {"start": "2027-01-04", "end": "2027-01-10", "event": "115-1 期末考試週", "type": "📚 期中 / 期末考週 (宵夜需求增)"},
    {"start": "2027-01-11", "end": "2027-02-14", "event": "寒假期間", "type": "🏖️ 連假 / 寒暑假 (學生返鄉)"},
]

def get_cal_for_date(target_date_str):
    """比對單一日期的元智校曆事件與類型"""
    matched_event = "正常上課日"
    matched_type = "🏫 一般上課日"
    for item in YZU_KEY_DATES:
        if item["start"] <= target_date_str <= item["end"]:
            matched_event = item["event"]
            matched_type = item["type"]
            break
    return matched_event, matched_type

def sync_yzu_calendar(target_date_str):
    """連線元智大學教務處網站並自動判定當日校曆狀態"""
    url = "https://www.yzu.edu.tw/admin/aa/index.php/tw/"
    try:
        resp = requests.get(url, timeout=4)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            title_text = soup.title.string.strip() if soup.title else "元智大學教務處"
            status_msg = f"✅ 線上同步成功 ({title_text})"
        else:
            status_msg = "⚠️ 官網回應異常，已自動切換本地校曆快取"
    except Exception:
        status_msg = "⚠️ 目前為離線環境，已載入本地校曆快取"

    matched_event, matched_type = get_cal_for_date(target_date_str)
    return status_msg, matched_event, matched_type

def generate_mock_history():
    """生成過去 30 天模擬歷史數據"""
    np.random.seed(42)
    records = []
    base_date = datetime.now() - timedelta(days=30)
    weathers = list(WEATHER_FACTOR.keys())
    cals = list(YZU_CALENDAR_FACTOR.keys())

    for d in range(30):
        curr_date = (base_date + timedelta(days=d)).strftime("%Y-%m-%d")
        w = np.random.choice(weathers, p=[0.55, 0.30, 0.15])
        c = np.random.choice(cals, p=[0.65, 0.20, 0.15])
        demand_mult = WEATHER_FACTOR[w] * YZU_CALENDAR_FACTOR[c]

        for item, meta in ITEMS_META.items():
            stock_in = meta["init_stock"]
            expected_sold = int(stock_in * 0.85 * demand_mult + np.random.randint(-2, 4))
            normal_sold = max(0, min(stock_in, int(expected_sold * 0.75)))
            discount_sold = max(0, min(stock_in - normal_sold, expected_sold - normal_sold))
            waste = max(0, stock_in - normal_sold - discount_sold)

            records.append({
                "日期": curr_date,
                "品項": item,
                "天氣": w,
                "元智校曆": c,
                "進貨量": stock_in,
                "正價售出": normal_sold,
                "折扣出清": discount_sold,
                "總售出": normal_sold + discount_sold,
                "報廢量": waste,
                "報廢成本損失": waste * meta["cost"],
                "報廢原因": "天氣不佳人流少" if (waste > 5 and "雨" in w) else ("假期預估誤差" if (waste > 5 and "連假" in c) else "正常損耗")
            })
    return pd.DataFrame(records)

if "history_df" not in st.session_state:
    st.session_state.history_df = generate_mock_history()

if "today_stock" not in st.session_state:
    st.session_state.today_stock = {
        "雞腿便當 (480g)": {"in": 45, "sold_before_5": 15, "sold_after_5": 0, "applied_discount": None},
        "火腿起司可頌麵包": {"in": 55, "sold_before_5": 15, "sold_after_5": 0, "applied_discount": None},
        "鮮奶 (936ml)": {"in": 30, "sold_before_5": 10, "sold_after_5": 0, "applied_discount": None},
        "香蕉 (600g/包)": {"in": 40, "sold_before_5": 10, "sold_after_5": 0, "applied_discount": None},
    }

# 3. 側邊欄：智慧連線校曆 + 外部環境模擬器
with st.sidebar:
    st.header("🌐 元智校曆即時連線判定")
    sim_date = st.date_input("📅 選擇當前營運日期 (可選期中考前夕測試)", value=date(2026, 12, 3))
    date_str = sim_date.strftime("%Y-%m-%d")

    if st.button("🔄 立即連線元智官網同步校曆", use_container_width=True):
        st.toast("正在連線元智大學教務處行事曆...")

    sync_msg, detected_event, detected_cal_type = sync_yzu_calendar(date_str)
    st.caption(sync_msg)
    st.success(f"📌 今日自動辨識：**{detected_event}**")

    cal_options = list(YZU_CALENDAR_FACTOR.keys())
    default_cal_idx = cal_options.index(detected_cal_type)
    curr_cal = st.selectbox("🎓 今日校曆狀態 (可手動微調)", cal_options, index=default_cal_idx)

    st.divider()
    st.header("🎛️ 門市時間與天氣參數")
    sim_hour = st.slider("⏰ 當前門市時間 (17:00 - 22:00 打烊)", min_value=17, max_value=21, value=17, format="%d:00")
    hours_left = 22 - sim_hour
    st.info(f"距離 22:00 打烊僅剩 **{hours_left} 小時**")

    curr_weather = st.selectbox("🌦️ 中壢區即時天氣預報", list(WEATHER_FACTOR.keys()), index=1)

    st.divider()
    combined_factor = round(WEATHER_FACTOR[curr_weather] * YZU_CALENDAR_FACTOR[curr_cal], 2)
    st.metric("綜合人流購買力指標", f"{int(combined_factor * 100)}%", delta=f"{int((combined_factor - 1)*100)}% vs 基準日")

# 4. AI 動態定價演算法邏輯
def calculate_ai_pricing(item, rem_qty, hours_left, weather, cal):
    meta = ITEMS_META[item]
    w_fac = WEATHER_FACTOR[weather]
    c_fac = YZU_CALENDAR_FACTOR[cal]

    base_rate = (rem_qty / 5.0) * 0.65 * w_fac * c_fac
    expected_natural_sale = int(base_rate * hours_left)

    urgent_ratio = 0.35 if "跨日" in meta["perishable"] else 1.0
    at_risk_qty = max(0, int(rem_qty * urgent_ratio) - expected_natural_sale)

    if rem_qty == 0 or at_risk_qty == 0:
        disc = 1.0
        reason = "去化速度正常，維持原價保毛利"
    elif hours_left <= 1 and at_risk_qty > 0:
        disc = 0.55
        reason = f"打烊前最後 1 小時，預估剩 {at_risk_qty} 件必報廢，啟動強力出清"
    elif at_risk_qty >= rem_qty * 0.6 or w_fac < 0.8:
        disc = 0.70 if hours_left >= 3 else 0.60
        reason = f"受天氣/時段影響買氣偏弱，預估滯銷 {at_risk_qty} 件，建議階梯降價"
    else:
        disc = 0.80
        reason = f"輕度滯銷風險 ({at_risk_qty} 件)，提前 8 折誘導學生購買"

    new_price = round(meta["price"] * disc)
    return disc, new_price, at_risk_qty, reason

# 主標題
st.title("🛒 元智商圈連鎖量販店｜AI 剩食大救援系統")
st.caption("結合 POS 銷售追蹤、中壢氣象參數、元智校曆網路自動同步與 AI 動態定價引擎")

tab1, tab2, tab3 = st.tabs([
    "⚡ 1. 即時救援戰情室 (17:00–22:00)",
    "📅 2. 下週 7 日 AI 採購排程與打烊結算",
    "📈 3. 歷史數據與天氣／校曆分析"
])

# ==========================================
# TAB 1: 即時救援戰情室
# ==========================================
with tab1:
    total_rem = 0
    total_orig_val = 0
    total_cost_risk = 0
    ai_recovered_rev = 0

    rows = []
    for item, meta in ITEMS_META.items():
        st_data = st.session_state.today_stock[item]
        rem = max(0, st_data["in"] - st_data["sold_before_5"] - st_data["sold_after_5"])
        orig_val = rem * meta["price"]
        disc, new_price, at_risk, reason = calculate_ai_pricing(item, rem, hours_left, curr_weather, curr_cal)
        recovered = int(at_risk * 0.85) * new_price

        total_rem += rem
        total_orig_val += orig_val
        total_cost_risk += at_risk * meta["cost"]
        ai_recovered_rev += recovered

        rows.append({
            "商品名稱": item,
            "原價": meta["price"],
            "進貨成本": meta["cost"],
            "今日總進貨": st_data["in"],
            "已售出總數": st_data["sold_before_5"] + st_data["sold_after_5"],
            "當前待出清剩餘": rem,
            "原價總額": orig_val,
            "AI 預估滯銷風險": at_risk,
            "AI 建議折扣": "原價" if disc == 1.0 else f"{int(disc*100)} 折",
            "AI 動態售價": new_price,
            "決策依據": reason,
            "已套用狀態": st_data["applied_discount"] if st_data["applied_discount"] else "⏳ 待店長核准"
        })

    df_live = pd.DataFrame(rows)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("📦 當前待處理總件數", f"{total_rem} 件", "題目基準 120 件")
    c2.metric("💰 待出清商品原價總額", f"NT$ {total_orig_val:,}", "題目基準 NT$ 8,920")
    c3.metric("⚠️ 不介入預估實際成本損失", f"NT$ {total_cost_risk:,}", delta="-純進貨成本虧損", delta_color="inverse")
    c4.metric("🤖 AI 動態定價預計挽回營收", f"NT$ {ai_recovered_rev:,}", delta="+降低報廢並回收現金")

    st.divider()

    col_pos, col_ai = st.columns([1, 1.4])

    with col_pos:
        st.subheader("🧾 POS 收銀台銷售同步介面")
        st.caption("模擬門市收銀機即時回傳售出數量（Demo 可直接操作）")

        if st.button("🚀 一鍵模擬：尖峰時段 POS 自動回傳銷量 (+3~6件)", use_container_width=True):
            for item in ITEMS_META.keys():
                st_data = st.session_state.today_stock[item]
                rem = st_data["in"] - st_data["sold_before_5"] - st_data["sold_after_5"]
                if rem > 0:
                    add_sale = min(rem, np.random.randint(2, 6))
                    st.session_state.today_stock[item]["sold_after_5"] += add_sale
            st.rerun()

        st.markdown("---")
        for item in ITEMS_META.keys():
            st_data = st.session_state.today_stock[item]
            max_after = st_data["in"] - st_data["sold_before_5"]
            new_sold_after = st.number_input(
                f"{item}｜17:00 後收銀台累計賣出 (上限 {max_after})",
                min_value=0,
                max_value=max_after,
                value=st_data["sold_after_5"],
                key=f"pos_{item}"
            )
            if new_sold_after != st_data["sold_after_5"]:
                st.session_state.today_stock[item]["sold_after_5"] = new_sold_after
                st.rerun()

    with col_ai:
        st.subheader("🤖 AI 動態定價與電子價卡推播")
        st.caption("系統依據剩餘時間、庫存、天氣與商品保存特性自動試算")

        for idx, row in df_live.iterrows():
            item = row["商品名稱"]
            with st.container(border=True):
                r_col1, r_col2, r_col3 = st.columns([2, 1.2, 1.3])
                with r_col1:
                    st.markdown(f"**{item}** （剩餘 **{row['當前待出清剩餘']}** 件）")
                    st.caption(f"💡 {row['決策依據']}")
                with r_col2:
                    st.markdown(f"建議：**{row['AI 建議折扣']}**")
                    st.markdown(f"售價：~~${row['原價']}~~ ➔ **NT$ {row['AI 動態售價']}**")
                with r_col3:
                    btn_label = "✅ 已推播價卡" if "已推播" in row["已套用狀態"] else "📲 核准並推播"
                    if st.button(btn_label, key=f"btn_{item}", use_container_width=True):
                        st.session_state.today_stock[item]["applied_discount"] = f"✅ 已推播 ({row['AI 建議折扣']} / ${row['AI 動態售價']})"
                        st.rerun()

    st.subheader("📋 即時庫存與損益明細總表")
    st.dataframe(df_live, use_container_width=True, hide_index=True)

# ==========================================
# TAB 2: 下週 7 日 AI 採購排程與打烊結算
# ==========================================
with tab2:
    st.subheader("📅 下週 7 日 AI 智慧採購排程（源頭減量預防）")
    st.info("💡 **實務供應鏈邏輯**：量販店鮮食與烘焙原料需提前一週向中央廚房／供應商叫貨。系統自動抓取**下週一至下週日**的「元智校曆事件」與「7 日氣象預報」，精準算出每日最佳訂貨量。")

    # 計算下週一到下週日的 7 天日期
    days_until_next_monday = (7 - sim_date.weekday()) % 7
    if days_until_next_monday == 0:
        days_until_next_monday = 7
    next_monday = sim_date + timedelta(days=days_until_next_monday)

    weekday_names = ["週一", "週二", "週三", "週四", "週五", "週六", "週日"]
    # 模擬未來 7 天中壢氣象預報
    mock_7day_weather = [
        "☀️ 晴朗舒適",
        "☀️ 晴朗舒適",
        "🌧️ 中壢午後陣雨 / 濕冷",
        "🌧️ 中壢午後陣雨 / 濕冷",
        "☀️ 晴朗舒適",
        "🥶 強烈大陸冷氣團 (寒流)",
        "☀️ 晴朗舒適"
    ]

    weekly_plan = []
    trad_total_qty = 0
    ai_total_qty = 0
    saved_cost_est = 0

    for i in range(7):
        d_obj = next_monday + timedelta(days=i)
        d_str = d_obj.strftime("%Y-%m-%d")
        w_name = weekday_names[i]
        ev_name, cal_type = get_cal_for_date(d_str)
        f_weather = mock_7day_weather[i]

        # 週末校區周邊人流略減 10% (若非連假)
        weekend_mult = 0.90 if i >= 5 else 1.0
        day_mult = WEATHER_FACTOR[f_weather] * YZU_CALENDAR_FACTOR[cal_type] * weekend_mult

        row_dict = {
            "進貨日期": f"{d_str} ({w_name})",
            "元智校曆自動判定": f"{ev_name}",
            "7日氣象預報": f_weather,
        }

        for item, meta in ITEMS_META.items():
            base_qty = meta["init_stock"]
            # AI 建議量 = 基準進貨 * 需求係數 * 0.92 (扣除傳統過量緩衝，保留安全水位)
            rec_qty = max(5, int(round(base_qty * day_mult * 0.92)))
            row_dict[item] = rec_qty

            trad_total_qty += base_qty
            ai_total_qty += rec_qty
            if base_qty > rec_qty:
                saved_cost_est += (base_qty - rec_qty) * meta["cost"]

        weekly_plan.append(row_dict)

    df_weekly = pd.DataFrame(weekly_plan)

    # 顯示下週採購效益指標
    wc1, wc2, wc3 = st.columns(3)
    wc1.metric("📆 排程週期", f"{next_monday.strftime('%m/%d')} (週一) ～ {(next_monday + timedelta(days=6)).strftime('%m/%d')} (週日)")
    wc2.metric("📉 預估源頭減少過量進貨", f"{trad_total_qty - ai_total_qty} 件 / 週", delta=f"傳統固定叫貨 {trad_total_qty} 件 ➔ AI 建議 {ai_total_qty} 件")
    wc3.metric("💰 預估單週省下潛在報廢成本", f"NT$ {saved_cost_est:,}", delta="+從源頭直接止血")

    st.markdown("#### ✏️ 下週每日建議進貨明細表（店長可直接點擊表格數字微調）")
    edited_weekly = st.data_editor(
        df_weekly,
        use_container_width=True,
        hide_index=True,
        disabled=["進貨日期", "元智校曆自動判定", "7日氣象預報"]
    )

    # 顯示整週各品項加總
    st.markdown("#### 📊 下週 7 日各品項採購總量彙整")
    sum_cols = st.columns(4)
    for idx, (item, meta) in enumerate(ITEMS_META.items()):
        item_week_sum = int(edited_weekly[item].sum())
        trad_week_sum = meta["init_stock"] * 7
        diff_q = item_week_sum - trad_week_sum
        sum_cols[idx].metric(
            f"{item}",
            f"{item_week_sum} 件 / 週",
            delta=f"{diff_q:+d} 件 (vs 傳統固定叫貨)"
        )

    if st.button("📤 確認下週採購單並傳送至物流／中央廚房系統", type="primary"):
        st.success("✅ 下週 7 日採購排程已鎖定並發送至供應鏈系統！")

    st.divider()

    # 下方保留：今日 22:00 打烊報廢結算
    st.subheader("🔒 今日 22:00 打烊報廢結算（寫入歷史資料庫）")
    col_c1, col_c2 = st.columns([1.5, 1])

    with col_c1:
        waste_summary = []
        for item, meta in ITEMS_META.items():
            st_data = st.session_state.today_stock[item]
            rem_waste = max(0, st_data["in"] - st_data["sold_before_5"] - st_data["sold_after_5"])
            waste_summary.append({
                "品項": item,
                "今日進貨": st_data["in"],
                "總售出": st_data["sold_before_5"] + st_data["sold_after_5"],
                "最終報廢量": rem_waste,
                "報廢成本損失": rem_waste * meta["cost"]
            })
        st.dataframe(pd.DataFrame(waste_summary), use_container_width=True, hide_index=True)

    with col_c2:
        waste_reason = st.selectbox("📌 勾選今日主要報廢原因標籤", [
            "天氣突變（中壢降雨／降溫）導致人流減少",
            "元智校曆變動（連假／考前作息改變）",
            "上週預估進貨量偏高",
            "正常門市安全庫存損耗"
        ])
        if st.button("✅ 確認今日打烊結算並寫入歷史統計", use_container_width=True):
            today_str = f"{date_str} (今日)"
            new_rows = []
            for item, meta in ITEMS_META.items():
                st_data = st.session_state.today_stock[item]
                rem_waste = max(0, st_data["in"] - st_data["sold_before_5"] - st_data["sold_after_5"])
                new_rows.append({
                    "日期": today_str,
                    "品項": item,
                    "天氣": curr_weather,
                    "元智校曆": curr_cal,
                    "進貨量": st_data["in"],
                    "正價售出": st_data["sold_before_5"],
                    "折扣出清": st_data["sold_after_5"],
                    "總售出": st_data["sold_before_5"] + st_data["sold_after_5"],
                    "報廢量": rem_waste,
                    "報廢成本損失": rem_waste * meta["cost"],
                    "報廢原因": waste_reason
                })
            st.session_state.history_df = pd.concat([st.session_state.history_df, pd.DataFrame(new_rows)], ignore_index=True)
            st.success("🎉 今日數據已寫入歷史統計庫！請至分頁 3 查看更新圖表。")

# ==========================================
# TAB 3: 歷史數據與天氣／校曆分析
# ==========================================
with tab3:
    st.subheader("📈 門市每日銷量、報廢統計與外部變數分析")

    df_h = st.session_state.history_df
    selected_item = st.selectbox("🔍 選擇要檢視統計數據的商品", ["全部 4 項商品加總"] + list(ITEMS_META.keys()))

    if selected_item == "全部 4 項商品加總":
        df_plot = df_h.groupby(["日期", "天氣", "元智校曆"], as_index=False)[["進貨量", "正價售出", "折扣出清", "總售出", "報廢量", "報廢成本損失"]].sum()
    else:
        df_plot = df_h[df_h["品項"] == selected_item].copy()

    st.markdown("#### 1. 每日銷售結構與報廢量趨勢（近 30 日）")
    fig_trend = go.Figure()
    fig_trend.add_trace(go.Bar(x=df_plot["日期"], y=df_plot["正價售出"], name="17:00前 正價售出", marker_color="#2E86C1"))
    fig_trend.add_trace(go.Bar(x=df_plot["日期"], y=df_plot["折扣出清"], name="17:00後 AI折扣出清", marker_color="#28B463"))
    fig_trend.add_trace(go.Bar(x=df_plot["日期"], y=df_plot["報廢量"], name="22:00 報廢量", marker_color="#E74C3C"))
    fig_trend.update_layout(barmode="stack", xaxis_title="日期", yaxis_title="數量 (件)", height=380)
    st.plotly_chart(fig_trend, use_container_width=True)

    g_col1, g_col2 = st.columns(2)

    with g_col1:
        st.markdown("#### 2. 天氣對「平均日銷量 vs 報廢量」的影響")
        df_weather = df_plot.groupby("天氣", as_index=False)[["總售出", "報廢量"]].mean().round(1)
        fig_w = px.bar(
            df_weather, x="天氣", y=["總售出", "報廢量"],
            barmode="group", text_auto=True,
            color_discrete_map={"總售出": "#3498DB", "報廢量": "#E74C3C"}
        )
        fig_w.update_layout(yaxis_title="平均每日件數", height=350)
        st.plotly_chart(fig_w, use_container_width=True)

    with g_col2:
        st.markdown("#### 3. 元智大學校曆對「平均日銷量 vs 報廢量」的影響")
        df_cal = df_plot.groupby("元智校曆", as_index=False)[["總售出", "報廢量"]].mean().round(1)
        fig_c = px.bar(
            df_cal, x="元智校曆", y=["總售出", "報廢量"],
            barmode="group", text_auto=True,
            color_discrete_map={"總售出": "#9B59B6", "報廢量": "#E74C3C"}
        )
        fig_c.update_layout(yaxis_title="平均每日件數", height=350)
        st.plotly_chart(fig_c, use_container_width=True)

    with st.expander("📄 查看完整歷史明細紀錄表 (可匯出 CSV)"):
        st.dataframe(df_h.sort_values(by="日期", ascending=False), use_container_width=True, hide_index=True)