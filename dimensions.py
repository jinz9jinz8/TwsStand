"""組立座標の共通寸法。単位は mm、+Y がケーブル側、Z が上。"""
from math import sqrt

DESK_Z = 2.0
LOWER_Z = DESK_Z
TOP_Z = 23.9
END_Y = 32.0
END_RADIUS = 12.0  # 前後の上角を同じ円弧でつなぐ
END_WALL = 2.0
SIDE_CLEARANCE = 0.30
LOWER_WIDTH = 12.1
OPEN_WIDTH = LOWER_WIDTH + 2 * SIDE_CLEARANCE
LOWER_BACK = -END_Y + END_WALL + SIDE_CLEARANCE

SOCKET_Y = 20.3
STOP_Y = SOCKET_Y - 1.0
SOCKET_Z = 19.15
CABLE_HEIGHT = 6.5
CABLE_BOTTOM = SOCKET_Z - CABLE_HEIGHT / 2
SHELF_Z = CABLE_BOTTOM - 1.97

STAND_CENTERS = (-55.5, -18.5, 18.5, 55.5)  # 4台連結の描画例
RAIL_Y = (-23.9, 25.1)
RAIL_Z = 8.0
RAIL_R = 3.0
LOWER_BORE_R = 3.15
OUTER_BORE_R = 3.30
SEAL_SECTION = 1.0  # SS-060-1A、内径6
GROOVE_R = RAIL_R + SEAL_SECTION * .90  # 半径方向に10%圧縮
GROOVE_WIDTH = 1.50
SEAL_ENTRY_WIDTH = 5.60  # 底面のOリング挿入口（Y方向）

# 四隅ネジ式。X方向はアダプタ側から外周へ積み上げる。
ADAPTER_W = 12.3
POCKET_W = ADAPTER_W + 2 * SIDE_CLEARANCE
# M2並目の六角穴付きボルト。寸法単位はmm。
SCREW_R = 1.0
SCREW_LENGTH = 14
BORE_R = 1.25
HEAD_R = 4.4 / 2  # 座ぐり半径
HEAD_HEIGHT = 2.0
NUT_FLATS = 4.0
NUT_HEIGHT = 1.6
SLOT_Z = 16.0
SLOT_HEIGHT = 2.0
NUT_RECESS = .30  # 裏返したカバーでナットが落ち込む深さ（+Z）
NUT_RECESS_CLEARANCE = .10  # ネジ軸中心の六角形の各面に追加する逃げ
NUT_CATCH = .10  # ナット中心がネジ軸を越えてから両側のテーパーに当たる距離
NUT_STOP = .40  # 公称ナットの先端がV字に届く中心位置（締結位置ではない）
NUT_TAPER_RUN = .30  # 保持開始の手前から傾斜を強める距離
NUT_TAPER_WIDTH = NUT_FLATS + .10  # 傾斜の切り替え位置の幅
NUT_POCKET = NUT_FLATS + .3
LID_WEB = 2.5  # アダプタ側壁から底面座ぐりまでのX方向の設計余裕
LID_ROOT_R = 1.0
SCREW_X = POCKET_W / 2 + max(HEAD_R + LID_WEB, NUT_POCKET / sqrt(3) + 1.0)
LID_W = 2 * (SCREW_X + HEAD_R + 1.5)
LID_GAP = .25
STAND_W = LID_W  # カバー側面を台と面一にする
LID_BOTTOM = TOP_Z - 13.0
LID_RELIEF = 0.50  # アダプタを挟むため台の左右と中央を下げる
LID_LEDGE_Z = TOP_Z - 5.25  # アダプタ受け両脇の段差面
LID_CHANNEL_W = POCKET_W + 2 * (1.30 + LID_GAP)  # 受けの両脇に1.30残す
LID_Y0 = -STOP_Y  # 前後の継ぎ目を原点に対して対称にする
LID_INNER_Y = -6.8  # アダプタに合わせた後壁内面は維持
LID_WALL_Y = LID_INNER_Y - 1.5  # 後壁のスリット入口
EXTENSION_TOP = 2.0  # 後方延長部の天板
EXTENSION_SIDE = LID_W/2 - (SCREW_X + NUT_POCKET/2)  # 1.55。内面をスリット入口に揃える
EXTENSION_INNER_W = LID_W - 2*EXTENSION_SIDE
EXTENSION_CEILING = TOP_Z - EXTENSION_TOP
SCREW_YS = (LID_WALL_Y + 4.8, STOP_Y - 4.8)
FASTENERS = tuple((x, y) for y in SCREW_YS for x in (-SCREW_X, SCREW_X))
