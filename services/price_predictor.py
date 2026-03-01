import os
import pandas as pd
import psycopg2
from prophet import Prophet
from dotenv import load_dotenv
import logging

# Prophetのログがうるさいので少し黙らせます
logging.getLogger('cmdstanpy').setLevel(logging.WARNING)
logging.getLogger('prophet').setLevel(logging.WARNING)

load_dotenv()

class PricePredictor:
    def __init__(self):
        self.db_url = os.getenv("DATA_SOURCE_URL") or os.getenv("DATABASE_URL")
        
        # 🥦 野菜ごとの規格定義（Prophet版でも必要）
        # box_kg: 市場データの1箱/1束の重さ
        # unit_kg: スーパーで売る1個/1袋の重さ
        self.vege_specs = {
            # --- 葉物 (束単位のデータが多いものは box_kg = unit_kg にする) ---
            "ほうれんそう": {"box_kg": 0.2, "unit_kg": 0.2, "margin": 1.8},
            "こまつな":    {"box_kg": 0.2, "unit_kg": 0.2, "margin": 1.8},
            "キャベツ":    {"box_kg": 10.0, "unit_kg": 1.2, "margin": 1.5},
            "レタス":      {"box_kg": 10.0, "unit_kg": 0.5, "margin": 1.6},
            "はくさい":    {"box_kg": 15.0, "unit_kg": 2.5, "margin": 1.5},
            "ねぎ":        {"box_kg": 5.0,  "unit_kg": 0.3, "margin": 1.5},
            "ブロッコリー": {"box_kg": 4.0,  "unit_kg": 0.3, "margin": 1.6},

            # --- 実物 ---
            "トマト":   {"box_kg": 4.0,  "unit_kg": 0.2, "margin": 1.5},
            "きゅうり": {"box_kg": 5.0,  "unit_kg": 0.1, "margin": 1.5},
            "なす":     {"box_kg": 5.0,  "unit_kg": 0.4, "margin": 1.5},
            "ピーマン": {"box_kg": 3.0,  "unit_kg": 0.15, "margin": 1.6},

            # --- 根菜 ---
            "だいこん":   {"box_kg": 10.0, "unit_kg": 1.2, "margin": 1.5},
            "にんじん":   {"box_kg": 10.0, "unit_kg": 0.4, "margin": 1.5},
            "たまねぎ":   {"box_kg": 20.0, "unit_kg": 0.8, "margin": 1.4},
            "じゃがいも": {"box_kg": 10.0, "unit_kg": 0.8, "margin": 1.4},
        }

    def predict_tomorrow(self, vegetable_name):
        """Prophetを使って明日の価格を予測する"""
        
        # 1. 規格情報の取得
        spec = self.vege_specs.get(vegetable_name, {"box_kg": 10.0, "unit_kg": 1.0, "margin": 1.5})
        
        # 2. データの取得
        with psycopg2.connect(self.db_url) as conn:
            sql = f"""
                SELECT date, AVG(mid_price) as mid_price
                FROM vegetable_prices 
                WHERE item_name LIKE '%{vegetable_name}%' 
                AND mid_price IS NOT NULL
                GROUP BY date
                ORDER BY date ASC;
            """
            df = pd.read_sql(sql, conn)

        # データ不足のガード
        if len(df) < 20: 
            return {"error": "データ不足により予測できません（最低20日分必要）"}

        # 3. Prophet用のデータ形式に変換
        # Prophetは必ずカラム名を 'ds' (日付) と 'y' (予測したい値) にする必要があります
        df['ds'] = pd.to_datetime(df['date'])
        
        # kg単価に換算してから予測させる
        df['y'] = df['mid_price'] / spec['box_kg'] 
        
        # 4. Prophetモデルの構築と学習
        # daily_seasonality=True: 日々の変動パターンを学習
        model = Prophet(daily_seasonality=True, yearly_seasonality=True)
        model.fit(df[['ds', 'y']])

        # 5. 未来のデータフレーム作成（明日1日分）
        future = model.make_future_dataframe(periods=1)
        
        # 予測実行
        forecast = model.predict(future)
        
        # 結果の取り出し
        tomorrow_data = forecast.iloc[-1]
        pred_kg_price = tomorrow_data['yhat'] # yhatが予測値
        
        # 負の値が出ないように補正
        if pred_kg_price < 0: pred_kg_price = 10

        # 6. 小売価格へ換算
        retail_price = pred_kg_price * spec['unit_kg'] * spec['margin']
        retail_price_tax = retail_price * 1.08
        
        # トレンド判定（直近の実測値と比較）
        last_actual_price = df.iloc[-1]['y']
        diff = pred_kg_price - last_actual_price
        
        trend = "UP" if diff > 5 else "DOWN" if diff < -5 else "KEEP"

        return {
            "name": vegetable_name,
            "date": tomorrow_data['ds'].strftime('%Y-%m-%d'),
            "market_price_kg": int(pred_kg_price),
            "retail_price": int(retail_price),
            "retail_price_tax": int(retail_price_tax),
            "trend": trend,
            "message": f"明日は{'上がります' if trend == 'UP' else '下がります' if trend == 'DOWN' else '変わりません'}！"
        }