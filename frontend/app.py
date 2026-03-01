import flet as ft
import requests

# APIのエンドポイント（バックエンドのURL）
API_BASE_URL = "http://127.0.0.1:8000/api/predict"

def main(page: ft.Page):
    # 📱 アプリ設定
    page.title = "AIお買い物サポーター 🥦"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = ft.Colors.GREY_100
    page.padding = 20
    page.scroll = ft.ScrollMode.AUTO

    # モバイル対応: 画面サイズ検出（修正: page.window.widthを使用）
    is_mobile = False  # 初期値
    def update_mobile_flag():
        nonlocal is_mobile
        try:
            is_mobile = page.window.width < 600 if page.window else False
        except AttributeError:
            # 古いFletバージョン対応: page.widthを使用
            is_mobile = page.width < 600 if hasattr(page, 'width') else False
    
    update_mobile_flag()  # 初期設定

    # ウィンドウリサイズ時に更新
    def on_resize(e):
        update_mobile_flag()
        page.update()
    
    page.on_resize = on_resize

    # 🆕 修正: APIから野菜リストを取得して全種類表示する
    target_veggies = []
    try:
        # 野菜リストAPIを叩く
        # ※URLは適宜 main.py の設定に合わせてください (例: /api/vegetables)
        list_url = "http://127.0.0.1:8000/api/vegetables"
        res = requests.get(list_url)
        if res.status_code == 200:
            target_veggies = res.json()["vegetables"]
        else:
            # 取得失敗時のフォールバック（最低限のリスト）
            target_veggies = ["キャベツ", "トマト", "きゅうり"]
    except Exception as e:
        print(f"野菜リスト取得エラー: {e}")
        target_veggies = ["キャベツ", "トマト"]

    # 🆕 修正: グラフ描画時のクラッシュを防ぐ「安全対策版」
    def show_detail_dialog(vege_name):
        print(f"DEBUG: {vege_name} のグラフを表示します")

        # 1. APIから履歴データを取得
        history_data = []
        try:
            base = API_BASE_URL.replace("/api/predict", "") 
            api_url = f"{base}/api/history/{vege_name}"
            
            res = requests.get(api_url, timeout=5)
            if res.status_code == 200:
                history_data = res.json().get("history", [])
            else:
                print(f"API Error: {res.status_code}")
        except Exception as e:
            print(f"Connection Error: {e}")

        # データがない場合
        if not history_data:
            page.snack_bar = ft.SnackBar(ft.Text("データの取得に失敗しました"))
            page.snack_bar.open = True
            page.update()
            return

        # 2. データを安全に数値化する
        try:
            # 強制的に float に変換し、Noneなどは除外
            prices = []
            valid_points = []
            
            for i, item in enumerate(history_data):
                p = item.get("price")
                if p is not None:
                    p_val = float(p)
                    prices.append(p_val)
                    valid_points.append(
                        ft.LineChartDataPoint(
                            x=float(i), 
                            y=p_val,
                            tooltip=f"{item['date']}: {int(p_val)}円"
                        )
                    )

            if not prices:
                print("有効な価格データがありません")
                return

            # 3. グラフの軸設定（ここがエラーの原因になりやすい）
            min_y = min(prices)
            max_y = max(prices)
            
            # 最大と最小が同じ（価格変動なし）だとグラフが潰れるので補正
            if min_y == max_y:
                min_y -= 10
                max_y += 10
            else:
                # 上下に少し余白を持たせる
                margin = (max_y - min_y) * 0.1
                min_y -= margin
                max_y += margin
            
            # 負の値にならないようにガード
            if min_y < 0: min_y = 0

            # モバイル対応: グラフサイズ調整
            chart_width = 400 if not is_mobile else page.window.width * 0.9 if page.window else 300
            chart_height = 250 if not is_mobile else 200

            # 4. グラフコンポーネント作成
            chart = ft.LineChart(
                data_series=[
                    ft.LineChartData(
                        data_points=valid_points,
                        stroke_width=3,
                        color=ft.Colors.GREEN,
                        curved=True,
                        stroke_cap_round=True,
                        below_line_bgcolor=ft.Colors.with_opacity(0.2, ft.Colors.GREEN),
                    )
                ],
                min_y=min_y,
                max_y=max_y,
                min_x=0,
                max_x=len(valid_points)-1,
                # グリッド線
                horizontal_grid_lines=ft.ChartGridLines(interval=(max_y-min_y)/5, color=ft.Colors.GREY_100, width=1),
                border=ft.border.all(1, ft.Colors.GREY_200),
                
                # 軸ラベル
                left_axis=ft.ChartAxis(
                    labels_size=40,
                    title=ft.Text("円", size=10),
                ),
                bottom_axis=ft.ChartAxis(
                    labels=[
                        ft.ChartAxisLabel(value=0, label=ft.Text(history_data[0]['date'], size=10)),
                        ft.ChartAxisLabel(value=len(valid_points)-1, label=ft.Text(history_data[-1]['date'], size=10)),
                    ],
                    labels_size=20,
                ),
                tooltip_bgcolor=ft.Colors.with_opacity(0.8, ft.Colors.BLACK),
            )

            # 5. ダイアログの表示設定
            
            # まずダイアログの箱を作ります
            dlg = ft.AlertDialog(
                title=ft.Row([ft.Icon(ft.Icons.SHOW_CHART), ft.Text(f"{vege_name}の推移")]),
                content=ft.Container(
                    width=chart_width,
                    height=chart_height,
                    padding=10,
                    content=chart
                ),
                # actionsはここで定義せず、下で後付けします
            )

            # 「閉じる」ボタンの動作を設定
            # page.open(dlg) で開いたものは page.close(dlg) で閉じます
            dlg.actions = [
                ft.TextButton("閉じる", on_click=lambda e: page.close(dlg))
            ]

            # ダイアログを強制的に開く
            page.open(dlg)
            
        except Exception as e:
            # 万が一ここでもエラーが出たらコンソールに出す
            print(f"GRAPH ERROR: {e}")
            import traceback
            traceback.print_exc()

    # --- 部品: 野菜カードを作る関数 ---
    def create_vege_card(vege_name):
        
        # 🌐 APIからデータを取得
        data = {}
        try:
            # バックエンドAPI呼び出し
            response = requests.get(f"{API_BASE_URL}/{vege_name}")
            if response.status_code == 200:
                data = response.json()
            else:
                return ft.Card(content=ft.Container(padding=20, content=ft.Text(f"{vege_name}: データ取得失敗")))
        except Exception:
            return ft.Card(content=ft.Container(padding=20, content=ft.Text(f"{vege_name}: API接続エラー", color=ft.Colors.RED)))

        # トレンドの判定
        trend = data.get("trend", "KEEP")
        
        if trend == 'UP':
            trend_icon = ft.Icons.TRENDING_UP
            trend_color = ft.Colors.RED
            trend_text = "値上がり注意"
            bg_color = ft.Colors.RED_50
        elif trend == 'DOWN':
            trend_icon = ft.Icons.TRENDING_DOWN
            trend_color = ft.Colors.BLUE
            trend_text = "お買い得！"
            bg_color = ft.Colors.BLUE_50
        else:
            trend_icon = ft.Icons.TRENDING_FLAT
            trend_color = ft.Colors.GREY
            trend_text = "横ばい"
            bg_color = ft.Colors.WHITE

        # モバイル対応: カードサイズ調整
        card_width = 160 if not is_mobile else (page.window.width * 0.4 if page.window else 120)

        # カードUI構築
        return ft.Card(
            elevation=4,
            content=ft.Container(
                bgcolor=bg_color,
                padding=15,
                width=card_width,
                border_radius=10,
                on_click=lambda e: show_detail_dialog(vege_name),  # ← ここでクリック検知！
                content=ft.Column(
                    spacing=5,
                    controls=[
                        # ヘッダー
                        ft.Row([
                            ft.Icon(ft.Icons.ECO, color=ft.Colors.GREEN),
                            ft.Text(vege_name, size=16, weight="bold"),
                        ], alignment=ft.MainAxisAlignment.CENTER),
                        
                        ft.Divider(height=10, thickness=1),

                        # 価格表示
                        ft.Container(
                            content=ft.Column([
                                ft.Text("明日の予想 (税込)", size=10, color=ft.Colors.GREY_700),
                                ft.Row([
                                    ft.Text(f"¥{data.get('retail_price_tax', '---')}", size=28, weight="bold"),
                                ], alignment=ft.MainAxisAlignment.CENTER),
                            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER)
                        ),

                        # トレンドバッジ
                        ft.Container(
                            bgcolor=ft.Colors.WHITE,
                            padding=5,
                            border_radius=5,
                            content=ft.Row([
                                ft.Icon(trend_icon, color=trend_color, size=16),
                                ft.Text(trend_text, size=11, color=trend_color, weight="bold"),
                            ], alignment=ft.MainAxisAlignment.CENTER)
                        ),
                        
                        # メッセージ
                        ft.Text(data.get('message', ''), size=10, color=ft.Colors.GREY_700, text_align="center"),
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                )
            )
        )

    # --- メイン画面レイアウト ---
    header = ft.Container(
        padding=20,
        content=ft.Row([
            # 【修正点】ft.icons -> ft.Icons
            ft.Icon(ft.Icons.SHOPPING_BAG, size=40, color=ft.Colors.GREEN_700),
            ft.Column([
                ft.Text("AIお買い物サポーター", size=24, weight="bold", color=ft.Colors.GREEN_800),
                ft.Text("明日の野菜価格をAIが予測します", size=12, color=ft.Colors.GREY_600),
            ])
        ], alignment=ft.MainAxisAlignment.CENTER)
    )

    # モバイル対応: グリッドレイアウト調整
    cards_view = ft.Row(
        wrap=True,
        spacing=20 if not is_mobile else 10,  # モバイル時は間隔狭く
        run_spacing=20 if not is_mobile else 10,
        alignment=ft.MainAxisAlignment.CENTER,
        controls=[create_vege_card(v) for v in target_veggies]
    )

    # リロードボタン
    refresh_btn = ft.FloatingActionButton(
        icon=ft.Icons.REFRESH,  # 【修正点】ft.icons -> ft.Icons
        on_click=lambda e: page.go("/")
    )

    page.add(header, cards_view)
    page.floating_action_button = refresh_btn

if __name__ == "__main__":
    ft.app(target=main)