import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestRegressor
import psycopg2
import os
from dotenv import load_dotenv
from datetime import timedelta, datetime

load_dotenv()

def get_db_connection():
    return psycopg2.connect(os.getenv("DATABASE_URL"))

def analyze_price(item_id: str):
    """
    scikit-learn (RandomForest) を使用した価格予測ロジック
    """
    conn = get_db_connection()
    
    # 1. データを取得
    query = """
        SELECT price_date as ds, price as y
        FROM prices
        WHERE vegetable_id = %s
        ORDER BY price_date ASC
    """
    
    try:
        # Warning回避のためのおまじない（warningsを無視）
        import warnings
        warnings.filterwarnings("ignore")
        
        df = pd.read_sql(query, conn, params=(item_id,))
    finally:
        conn.close()

    if len(df) < 30:
        return {
            "status": "error",
            "message": f"データ不足（{len(df)}件）のため予測できません。"
        }

    # 型変換
    df['ds'] = pd.to_datetime(df['ds'])
    df['y'] = df['y'].astype(float)

    # --- 2. 特徴量エンジニアリング（AIにヒントを与える） ---
    # 日付そのままだと計算できないので、「月」「日」「曜日」「基準日からの日数」に分解します
    df['month'] = df['ds'].dt.month
    df['day'] = df['ds'].dt.day
    df['weekday'] = df['ds'].dt.weekday
    start_date = df['ds'].min()
    df['days_elapsed'] = (df['ds'] - start_date).dt.days

    # 学習用データ作成
    X = df[['month', 'day', 'weekday', 'days_elapsed']]
    y = df['y']

    # --- 3. AI学習 (RandomForest) ---
    # 過去のパターン（季節や曜日）を学習させます
    model = RandomForestRegressor(n_estimators=100, random_state=42)
    model.fit(X, y)

    # --- 4. 未来予測（向こう14日間） ---
    last_date = df['ds'].max()
    last_days_elapsed = df['days_elapsed'].max()
    
    future_dates = []
    future_X = []
    
    for i in range(1, 15): # 明日から14日分
        future_date = last_date + timedelta(days=i)
        future_dates.append(future_date)
        future_X.append([
            future_date.month,
            future_date.day,
            future_date.weekday(),
            last_days_elapsed + i
        ])
    
    # 予測実行
    future_preds = model.predict(future_X)

    # --- 5. 結果の整形 ---
    current_price = df.iloc[-1]['y']
    tomorrow_price = future_preds[0]
    next_week_price = future_preds[6]

    # アドバイス生成
    diff_percent = ((next_week_price - current_price) / current_price) * 100
    advice = "平年並みの価格推移です。"
    badge_color = "green"

    if diff_percent < -5:
        advice = "📉 来週は安くなる予報！買い控えてもいいかも。"
        badge_color = "blue"
    elif diff_percent > 5:
        advice = "🚀 今後値上がりの予感。今のうちに確保を！"
        badge_color = "red"

    # グラフ用データ
    graph_data = []
    
    # 過去1年分（365日）に変更
    # データが多すぎると重くなるので、適度に間引くか、1年分くらいがちょうど良いです
    for _, row in df.tail(365).iterrows():
        graph_data.append({
            "date": row['ds'].strftime('%Y-%m-%d'),
            "price": round(row['y']),
            "type": "history"
        })
    
    # 未来14日
    for date, price in zip(future_dates, future_preds):
        graph_data.append({
            "date": date.strftime('%Y-%m-%d'),
            "price": round(price),
            "type": "forecast"
        })

    return {
        "status": "success",
        "current_price": round(current_price),
        "tomorrow_price": round(tomorrow_price),
        "next_week_price": round(next_week_price),
        "advice": advice,
        "badge_color": badge_color,
        "graph_data": graph_data
    }