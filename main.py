from fastapi import FastAPI, HTTPException
from services.price_predictor import PricePredictor
import uvicorn

# アプリケーションの定義
app = FastAPI(
    title="Vegetable Price AI API 🥦",
    description="野菜価格予測AIのバックエンドAPI",
    version="1.0.0"
)

# 予測エンジンの準備
predictor = PricePredictor()

@app.get("/")
def read_root():
    return {"message": "Vegetable Price AI API is running! 🚀"}

# ... (既存のコード)

# 🆕 追加: 対応している野菜の一覧を返すAPI
@app.get("/api/vegetables")
def get_vegetables():
    """予測可能な野菜のリストを返します"""
    return {"vegetables": list(predictor.vege_specs.keys())}

# ... (既存のpredictなどのコード)

# ... (既存のコード)

# 🆕 追加: グラフ描画用の詳細データを返すAPI
@app.get("/api/history/{vegetable_name}")
def get_price_history(vegetable_name: str):
    """
    過去30日分の実績と、未来7日分の予測データを返します
    """
    try:
        # DB接続してデータを取得
        # ※本来はPredictorクラスにメソッドを作るべきですが、今回は簡易的にここに書きます
        import pandas as pd
        import psycopg2
        import os
        from datetime import timedelta
        
        db_url = os.getenv("DATA_SOURCE_URL") or os.getenv("DATABASE_URL")
        
        # 過去データ取得
        sql = f"""
            SELECT date, AVG(mid_price) as price
            FROM vegetable_prices 
            WHERE item_name LIKE '%{vegetable_name}%' 
            GROUP BY date
            ORDER BY date DESC
            LIMIT 30;
        """
        with psycopg2.connect(db_url) as conn:
            df = pd.read_sql(sql, conn)
        
        # 日付順に戻す
        df = df.sort_values('date')
        
        # データ整形
        history = []
        for _, row in df.iterrows():
            # 簡易的に、葉物などのために規格調整が必要ですが、
            # ここでは「トレンド（形）」を見るためのグラフとして生の市場値を返します
            history.append({
                "date": row['date'].strftime('%m/%d'),
                "price": int(row['price']) 
            })
            
        return {"history": history, "vegetable": vegetable_name}

    except Exception as e:
        print(f"History Error: {e}")
        return {"history": [], "error": str(e)}
    
# ... (既存のコードの続き)

# 🆕 追加: グラフ描画用の詳細データを返すAPI
@app.get("/api/history/{vegetable_name}")
def get_price_history(vegetable_name: str):
    """
    指定された野菜の過去30日分の価格推移データを返します
    """
    try:
        # 必要なライブラリをインポート（簡易的にここで）
        import pandas as pd
        import psycopg2
        import os
        
        db_url = os.getenv("DATA_SOURCE_URL") or os.getenv("DATABASE_URL")
        
        # データベースから過去30日分の平均価格を取得
        # ※トレンドを見るためのグラフなので、市場の生データ（mid_price）をそのまま使います
        sql = f"""
            SELECT date, AVG(mid_price) as price
            FROM vegetable_prices 
            WHERE item_name LIKE '%{vegetable_name}%' 
            GROUP BY date
            ORDER BY date DESC
            LIMIT 30;
        """
        with psycopg2.connect(db_url) as conn:
            df = pd.read_sql(sql, conn)
        
        # 日付が古い順になるように並び替え
        df = df.sort_values('date')
        
        # JSON形式に変換してリストに格納
        history = []
        for _, row in df.iterrows():
            history.append({
                "date": row['date'].strftime('%m/%d'), # 日付を短い形式に
                "price": int(row['price'])             # 価格を整数に
            })
            
        return {"history": history, "vegetable": vegetable_name}

    except Exception as e:
        # エラーが発生した場合は空のリストとエラー内容を返す
        print(f"History Error: {e}")
        return {"history": [], "error": str(e)}

@app.get("/api/predict/{vegetable_name}")
def predict_price(vegetable_name: str):
    """
    指定された野菜の明日の価格を予測して返すAPI
    """
    try:
        # AI予測を実行
        result = predictor.predict_tomorrow(vegetable_name)
        
        # データ不足などのエラーチェック
        if "error" in result:
            raise HTTPException(status_code=404, detail=result["error"])
            
        return result

    except Exception as e:
        print(f"Error: {e}")
        raise HTTPException(status_code=500, detail="Internal Server Error")

# 開発用サーバー起動設定
if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)