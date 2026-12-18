# TWS充電スタンド

- 日本語で簡潔に回答
- 寸法はmm。推定値、CAD検証、実測、実機試験を区別する
- CAD・ビルド・描画処理の変更後はビルドを実行して検証結果を報告。
- 文書・画像のみの変更ではビルド不要。必要に応じてリンク切れや画像の表示を確認する。

## ファイル構成

### 文書と設定

| パス | 内容 |
| --- | --- |
| `AGENTS.md` | AIの作業方針とファイル構成 |
| `README.md` | 利用者向けの製作・カスタマイズ手順 |
| `CHANGELOG.md` | 版ごとの変更履歴 |
| `AD-USB36CCFLT.md`、`AD-USB36CCFLT.pdf` | 基準アダプタの採寸記録と図面 |
| `docs/diary.md` | 開発日誌と引き継ぎ事項 |
| `docs/REVIEW.md` | 設計レビュー |
| `docs/強度計算.md` | 荷重・支持条件、解析結果、実機検証の記録 |
| `docs/note-0.0.9.md` | 0.0.9用のメモ |
| `requirements.txt`、`.gitignore` | Pythonの依存パッケージとGitの除外設定 |

### CADとビルド

現行のM2ナット式を変更するときは、まず `top_cover.py` を確認する。リポジトリのルートで仮想環境を有効にし、`python build.py` を実行する。

AIからの実行時は、ユーザー用systemdが使える環境では次の方法でビルドを起動する。起動コマンドや進捗確認が終了してもビルドを継続できる。仮想環境は移動前のパスを参照することがあるため、Pythonを直接指定する。

```bash
mkdir -p output
log=$(mktemp "$PWD/output/tws-build-XXXXXXXX.log") && echo "$log" &&
systemd-run --user --unit=tws-stand-build --collect --service-type=exec \
  --working-directory="$PWD" --property="StandardOutput=append:$log" \
  --property=StandardError=inherit "$PWD/.venv/bin/python" -u "$PWD/build.py"
```

起動成功後は表示されたログの先頭行で今回の出力先を確認し、同じフォルダの `images/` で進捗、`build.json` で完了を確認する。待機が切れても再起動せず、先に同じログと出力先を確認する。異常終了時は `journalctl --user -u tws-stand-build.service -n 15 --no-pager` も確認する。systemdが使えない環境では `.venv/bin/python -u build.py` で実行する。

| パス | 役割 |
| --- | --- |
| `build.py` | `top_cover.py` → `cup_washer.py` → `nut_jig.py` → `seal_gauge.py` → `float_model.py` → `shaft_stand.py` の順に実行し、ADMeshで各印刷用STLのY-up版を生成・検査し、断面図2枚、治具説明図2枚とBlenderの画像26枚を生成・検査 |
| `build_runs.py` | Gitタグとコミットの取得、出力先の採番、成功したビルドの選択 |
| `test_build_runs.py` | 同秒の採番、ブランチの分離、未完了ビルドの除外を検査 |
| `build_paths.py` | ビルド内の共通パスとファイル名の管理 |
| `dimensions.py` | 組立座標と共通寸法 |
| `design.py` | 外装・下固定具・アダプタの共通形状と干渉検査 |
| `verify.py` | STLのメッシュ検査。現行モデルでも検査関数を使用 |
| `top_cover.py` | 四隅ネジ式の上面カバー・本体・カバー前後のナット用スリットの生成と組立検証 |
| `shaft_stand.py`、`shaft_view.py` | 机に置くシャフト受けの共通脚、従来型との組立と検査、フレーム・机上例2方向の描画 |
| `organizer.py` | コの字アクリル台に従来型4台を載せ、下段の充電器に接続した机上例の任意描画 |
| `float_model.py`、`float_view.py` | TwoFloorsのFloat半体・C字型スペーサー・組立モデルの生成、積層と配線の検査、組立図・側面図・分解図・スペーサー図の描画 |
| `cup_washer.py` | シャフト端のオプション部品、カップワッシャーの生成と寸法検査 |
| `nut_jig.py`、`nut_jig_figure.py` | 任意印刷のナットスリット治具、3種類の先端と4溝の干渉検査、説明図の生成 |
| `seal_gauge.py` | Oリング挿入口ゲージ・溝回転チェッカー・挿入サポートを兼ねるT字治具、アリ溝の摺動検査、前後2か所の挿入・回転検査と説明図 |

検査・断面図・画像・解析を個別に実行すると、現在のブランチで最後に開始した成功済みビルドを使います。個別に再生成した画像はそのフォルダ内で更新されます。


### 出力先

`build.py` は毎回 `output/YYYYMMDD-HHMMSS-ブランチ名-連番/` を新規作成する。日本時間、ブランチ名の `/` などファイル名に使えない文字は `-` に変換、同秒の連番は001から。子プロセスには `TWS_BUILD_DIR` で同じ出力先を渡す。検査・描画・解析の単独実行時は現ブランチで開始日時が最新の成功分（`build.json` あり）を使う。部品だけの単独生成は別フォルダに保存する。生成物はGit管理外。

| 配下のパス | 内容と生成元 |
| --- | --- |
| `print/` | `top_cover.py` の OuterPrint.stl・LowerPrint.stl、`cup_washer.py` の CupWasherPrint.stl、`nut_jig.py` の NutJigPrint.stl、`seal_gauge.py` の SealJigPrint.stl・SealSliderPrint.stl、`float_model.py` の FloatHalfPrint.stl・FloatSpacer05Print.stl・FloatSpacer10Print.stl・FloatSpacer20Print.stl、`shaft_stand.py` の ShaftFootPrint.stl と各部品の `.Y-UP.stl` |
| `assembly/` | 組立用 TopCover.step、解析用 Cover.step・Sleeper.step、オプションの CupWasher.step・NutJig.step・SealJig.step・SealSlider.step、T字治具組立用 SealJigPair.step、Float.step・FloatHalf.step・FloatSpacer05.step・FloatSpacer10.step・FloatSpacer20.step、ShaftFoot.step・ShaftStand.step |
| `render/` | `top_cover.py`、`float_model.py`、`shaft_stand.py` の部品別STLと支持脚用Support.json。Blender用 |
| `images/` | `section.py` の断面図、`nut_jig_figure.py`、`seal_gauge.py` の治具説明図、`scene.py`、`four.py`、`presentation.py`、`float_view.py`、`shaft_view.py` のレンダリング画像 |
| `analysis/` | `strength.py --legacy-m3 --plot` の応力分布図 |

### 画像を個別に再生成する（任意）

ビルド後に `blender -b -P presentation.py` で4台連結の全景とケース装着例（5配色×2方向）、配線例2枚の計13枚、`python section.py` で断面図2枚を再生成できます。ケースは外観確認用の参考モデルです。


### 個別に実行する解析・描画

通常ビルドで単体図4枚、分解図、前後図、4台連結の全景、ケース装着例10枚（5配色×2方向）、配線例2枚、断面図2枚、治具説明図2枚、Floatの4枚、シャフト受けの3枚を生成する。分解図だけを再生成する場合は `blender -b -P presentation.py -- --assembly` を実行する。以下は個別の実行方法。解析や描画の前に入力モデルが対象の設計と一致するか確認する。

- `python shaft_stand.py --length 180` で長さ180 mmの組立例を単独生成。印刷用の脚はシャフト長によらず同形。単独生成先を `TWS_BUILD_DIR` に指定して `blender -b --python-exit-code 1 -P shaft_view.py` で画像3枚とビルド直下の ShaftDesk.blend を作成。通常ビルドは長さ150 mmで生成する。
- `blender -b --python-exit-code 1 -P organizer.py` で通常ビルド後に机上例を追加描画する。出力はビルド直下の Organizer.blend と images/Organizer.png（配線側）・OrganizerFront.png（正面）・OrganizerRouting.png（スタンドを非表示にした配線図）。末尾に `-- --draft` を付けるとビルド直下に低解像度PNGだけを出力する。
- `python float_model.py` でFloat単体を別フォルダに生成する。`blender -b -P float_view.py` は成功済みビルドのFloat.png、FloatSide.png、FloatExploded.png、FloatSpacers.pngを再生成する。
- `strength.py` で四隅M2式の挿抜4条件を解析する。ビルド後に `uv run strength.py`。例は `uv run strength.py --case cable-out --force 10`。旧M3用STEPには `--legacy-m3` を付ける。
- `washer_strength.py` はカップワッシャー座面の接触を軸対称モデルで比較する。
- `section.py` は組立STEPから中央断面とナット経路を描画する。
- `scene.py` と `four.py` はBlenderでそれぞれ単体の各方向と4台連結時の画像を生成する。
- `presentation.py` は `blender -b -P presentation.py` で4台連結とケース装着例、配線例を生成する。配線例だけなら `blender -b -P presentation.py -- --desk` を実行する。

## リリース管理

リリースは `v0.0.9` のようなGitタグで管理する。変更内容は `CHANGELOG.md` に記録する。通常のビルドにタグは不要。成功時に `build.json` へブランチ名、コミット、当該コミットを直接指すタグ一覧、未コミット変更の有無を保存する。過去のタグを開発中のコミットの版番号に使わない。

## README.md と docs/diary.md の使い分け

- README.md は公開後の利用者向け。対応部品、印刷・組み立て・使用方法、カスタマイズ手順、利用判断に必要な制約や未検証事項を書く。
- 組み立て手順では「前後とも」のように向きだけで対象を示さず、初めて部品を手にする人が見分けられるよう、部位の名前、箇所数、各箇所に使う数量を明記する。例「本体底面の2か所の挿入口に、Oリングを1個ずつ入れます。」
- docs/diary.md は開発者とAIの引き継ぎ用。作業再開時に最新の記録を読み、進捗、発注状況、設計判断、検証結果、未確定案、次の確認事項を日付と対象バージョンを付けて記録する。
- 試作中の案をREADME.mdで組み立て手順として案内しない。仕様が確定したら利用者に必要な内容をREADME.mdに反映し、検討経緯はdocs/diary.mdに残す。

## リリース管理
リリースはGitタグで管理します。成功したビルドの `build.json` にはブランチ名、コミット、そのコミットに付いたタグ一覧（`tags`）、未コミット変更の有無を記録します。タグがない場合は空の配列になります。Git情報がなくてもビルドできます。

## レビュー

依頼されたら製品をレビューして docs/REVIEW.md を更新する。「デザイン、強度計算、印刷難易度、READMEのプレゼンテーション」確認事項列挙で終わるのではなく、各視点での決定の良し悪しを論じること。

- デザイン — 造形の完成度、連結構造の美しさ、収納密度と操作性のトレードオフ
- 強度計算 — 解析結果の説得力、荷重条件の妥当性、解析手法の限界
- 印刷難易度 — 造形誤差に対する敏感さと組み立てやすさ
- プレゼンテーション — 読者への訴求力、画像構成、製作意欲につながる説明

## ビルドで出力される画像

表のファイル名はビルドで生成するPNG、リンク先はリポジトリに収録したWebPの縮小版です。

| 画像 | 内容 |
| --- | --- |
| [RoundFront.png](images/RoundFront.webp) | 使用者側から見た本体の丸み |
| [CoverUnderside.png](images/CoverUnderside.webp) | カバーの裏面と後壁のナット挿入口 |
| [Side.png](images/Side.webp) | カバーと台の継ぎ目が見える側面図 |
| [TopCover.png](images/TopCover.webp) | 単体の上面とケーブル側 |
| [SealGauges.png](images/SealGauges.webp) | Oリング用T字治具での挿入口・環状溝の検査と挿入補助 |
| [NutJig.png](images/NutJig.webp) | ナットスリット治具の平面図と使用時の断面 |
| [NutPaths.png](images/NutPaths.webp) | ナットの挿入経路とネジ軸断面 |
| [Assembly.png](images/Assembly.webp) | 1台分の分解図 |
| [FrontBack.png](images/FrontBack.webp) | 黒い4台連結スタンドの使用者側とケーブル側 |
| [FourStands.png](images/FourStands.webp) | 4台連結の全景 |
| [FourStandsInUse.png](images/FourStandsInUse.webp)、[FourStandsLow.png](images/FourStandsLow.webp) | ブラックのケース装着例（斜め上・低い視点） |
| [FourStandsInUseWhiteSteel.png](images/FourStandsInUseWhiteSteel.webp)、[FourStandsLowWhiteSteel.png](images/FourStandsLowWhiteSteel.webp) | ホワイト＆スチールのケース装着例 |
| [FourStandsInUseWoodBrick.png](images/FourStandsInUseWoodBrick.webp)、[FourStandsLowWoodBrick.png](images/FourStandsLowWoodBrick.webp) | ウッドブリックのケース装着例 |
| [FourStandsInUseTranslucent.png](images/FourStandsInUseTranslucent.webp)、[FourStandsLowTranslucent.png](images/FourStandsLowTranslucent.webp) | トランスルーセントのケース装着例 |
| [FourStandsInUseGlow.png](images/FourStandsInUseGlow.webp)、[FourStandsLowGlow.png](images/FourStandsLowGlow.webp) | 蓄光のケース装着例（暗所） |
| [Desk.png](images/Desk.webp)、[DeskRear.png](images/DeskRear.webp) | 異なるサイズのケース3個と空きスタンド1台、右側で束ねたケーブル4本の配置例（正面・背面） |
| [Section.png](images/Section.webp) | 中央断面とメス端子周辺の隙間 |
