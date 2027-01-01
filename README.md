# www.indigobox.com

Indigo Box のウェブサイト。会社のトップページと、アプリごとのページ (今は Indigo Launcher) を載せる。GitHub Pages の Jekyll で、ヘッダー・ナビ・フッターなどの共通部分をレイアウトにまとめてビルドする。

## 構成

| パス | 中身 |
|---|---|
| `index.html` | トップ。Indigo Box の紹介と、各アプリ (アイコン・名前・一行の説明) へのリンク (`_includes/app-list.html`) |
| `contact.html` | お問い合わせ (会社のもの。Indigo Launcher のフィードバックの送り方へのリンクも) |
| `apps/indigo-launcher/index.html` | Indigo Launcher の紹介・機能と、無料版・Pro 版 (月額か買い切り)・APK 版 (支援者向け) の比較表 |
| `apps/indigo-launcher/faq.html` | 使い方・FAQ (権限が要る理由・Google との連携・支援者向けの APK 版の入手・支援をやめたあと・手動更新と Play プロテクトの警告・新しい版の通知) |
| `apps/indigo-launcher/changes.html` | 版ごとの変更点。アプリの「変更点を見る」と更新後の通知から開く |
| `apps/indigo-launcher/updates.json` | アプリが読むファイル。APK 版の最新の版 (下の「新しい版を出すとき」) と、安全の警告 (「安全の警告を出すとき」) |
| `apps/indigo-launcher/safety.html` | 安全のお知らせ。アプリの安全の警告の「くわしく見る」から、件の ID のアンカー (`#2026-001` など) で開く |
| `apps/indigo-launcher/privacy.html` | プライバシー ポリシー |
| `apps/indigo-launcher/feedback.html` | フィードバックの送り方 (アプリの設定の「フィードバックを送る」と、連絡先のメールアドレス) |
| `international/<言語>/` | 上の 8 ページの翻訳 (同じパス)。`en` (英語)・`zh-cn` (中国語 簡体字)・`ko` (韓国語)・`es` (スペイン語)・`pt` (ポルトガル語)・`hi` (ヒンディー語)。日本語が原文で、ほかは AI による翻訳 |
| `assets/apps/` | 各アプリのアイコン。`indigo-launcher.svg` (無料版)・`indigo-launcher-pro.svg` (Pro 版)・`indigo-launcher-apk.svg` (APK 版) はランチャーのアイコンを `scripts/app_icon.py` で書き出したもの (手で直さない) |
| `assets/screenshots/<アプリ>/<言語>/` | アプリのスクリーンショット (WebP)。`scripts/screenshots.py` で全言語を撮る (下の「スクリーンショットの撮り方」) |
| `_config.yml` | Jekyll の設定。公開する URL・連絡先のメールアドレス (`site.contact_email`)・フォルダごとの言語 (`defaults`)・古い URL の転送 (`jekyll-redirect-from`)・サイト名 (`Indigo Box`)・出力から外すファイル |
| `_layouts/default.html` | すべてのページの `<head>` (title・description・CSS・全言語の hreflang と x-default)・ヘッダー (Indigo Box とサイトのナビ)・アプリのページのアプリのナビ・翻訳の注記・フッター |
| `_includes/` | ページの位置 (`paths.html`: 言語のフォルダからのパス・トップへの相対パス・属するアプリ)・サイトのナビ (`nav.html`)・アプリのナビ (`app-nav.html`)・トップのアプリの一覧 (`app-list.html`)・言語の切り替え (`lang-switch.html`、全言語の一覧)・スクリーンショット (`screenshot.html`: ページの言語の画像と代替テキスト) |
| `_data/languages.yml` | サイトの言語の一覧 (言語コード・フォルダ・言語の名前)。言語の切り替え・hreflang・`assets/lang.js` はここから作る |
| `_data/nav.yml` | サイトのナビ (トップ / 各アプリ / お問い合わせ) の項目と、その全言語の文言。フッターにも出すものは `footer: true` |
| `_data/apps.yml` | アプリの一覧: 名前・アイコン・全言語の一行の説明 (トップとアプリのページのフッターに出す)・アプリのページの中のナビ (概要 / 使い方・FAQ / 変更点 / 安全のお知らせ / プライバシー ポリシー / フィードバック) |
| `_data/screenshots.yml` | スクリーンショットの大きさと、全言語の代替テキスト |
| `_data/i18n.yml` | 共通部分の言語ごとの文言 (言語の切り替えの見出し・サイトのページのフッターの一文・翻訳の注記・プライバシー ポリシーの注記) |
| `assets/style.css` | すべてのページで使う見た目 (端末のダークモードに合わせる) |
| `assets/lang.js` | 言語の自動の出し分け (下の「言語の出し分け」) |
| `scripts/check.py` | 検査: ビルドした `_site/` の全言語の各ページ (サブフォルダのアプリのページも) の `lang`・`title` (サイトのページは Indigo Box、アプリのページはアプリの名前)・hreflang・言語の切り替え・サイトとアプリのナビ・翻訳の注記・内部リンク (`#` のアンカーの先と、転送を通るリンクがないことも)・連絡先・仮置きや Liquid の消し忘れ、トップのアプリへのリンクとアイコン、アイコンがランチャーのものと同じか、スクリーンショット (ページの言語の画像か・代替テキスト・大きさ・重さ)、古い URL (アプリの下へ移したページと `/en/`) からの転送、`assets/lang.js` の動き (Node で試す)、元のページがレイアウトを使っているか、サイトの言語がランチャー (隣の `flexible-launcher` の各モジュールの `src/main/res/values*/strings.xml`) の言語と同じか、書いてある設定の場所がランチャーの設定のメニューの道筋と同じか、APK 版を支援者向けと書いているか。ランチャーが見つからず照合を飛ばしたときは「skipped: …」と表示する (それだけでは失敗にしない) |
| `scripts/launcher.py` | ランチャーのリポジトリの場所。隣の `flexible-launcher` か、環境変数 `INDIGO_LAUNCHER_DIR` で指定したフォルダ (別の名前で clone したとき。例: `INDIGO_LAUNCHER_DIR=../indigo-launcher python3 scripts/check.py`)。指定したフォルダが無ければ `check.py` は失敗する。ランチャーのファイルと文言は、どのモジュール (`app`・`core` など、直下の `*/src/main`) にあってもここで見つける (同じものがあれば `app` を優先) |
| `scripts/alerts.py` | `updates.json` の安全の警告の検査 (`check.py` から呼ばれる)。文の長さはランチャーと同じく UTF-16 の単位で数える (絵文字は 2) |
| `scripts/test_*.py` | 検査の道具のテスト (`python3 -m unittest discover -s scripts`)。`scripts/fake_launcher.py` はテスト用の小さなランチャー、`scripts/fake_site.py` はテスト用のビルド済みの小さなサイト (どちらも `scripts/fake_folder.py` の一時フォルダに作る) |
| `Gemfile` | 手元でビルドするための `github-pages` gem (GitHub Pages と同じ版の Jekyll とプラグイン) |

## ページの直し方

各ページは、front matter (`title`・`description`) と本文 (`<main>` など) だけを書く。`lang` は `_config.yml` で決まり (ルートは `ja`、`international/<言語>/` はその言語)、ほかの言語のページへのリンクは同じファイル名から作る。

- **本文を変えたら、全言語 (日本語と `international/` の 6 言語) を同じ変更で直す。** 日本語を原文として直し、ほかの言語はそれを訳す (AI による翻訳でよい)。一部の言語だけ古いままにしない
- 機能名・設定名などの用語は、アプリのその言語の `strings.xml` (`values-ja`・`values`・`values-zh-rCN`・`values-ko`・`values-es`・`values-pt`・`values-hi`) の訳にそろえる
- 設定の場所は「見た目 › アイコン › アイコンパック」のように、ランチャーの設定のメニュー (`SettingsMenu.kt`) の道筋をその言語の用語で「›」でつないで書く。メニューと違う道筋や古い名前は `scripts/check.py` が見つける
- ナビの項目を足すときは `_data/nav.yml` に全言語の文言で 1 つ足すだけでよい (全ページのナビに出る)
- ページを足すときは、ルートと `international/` の全言語に同じパスで作り、`scripts/check.py` の `PAGES` (アプリのページなら `APP_PAGES`) に足す
- アプリのページ (`apps/<アプリ>/`) の中のリンクは、同じアプリのページへはファイル名だけ (`faq.html#sideload-update`)、サイトのページへは `../../contact.html` のように書く。転送だけのページ (古い URL) へはリンクしない
- アプリを足すときは、`_data/apps.yml` と `_data/nav.yml` に足し、全言語に `apps/<アプリ>/` のページを作り、アイコンを `assets/apps/` に置いて、`scripts/check.py` の `APPS`・`APP_ICONS` に足す
- ページを移したら、古い URL を新しいページの front matter の `redirect_from` に書いて転送する (外から張られたリンクを切らないため)
- 翻訳の注記 (AI による翻訳であること。プライバシー ポリシーでは日本語の原文が正であること) はレイアウトが出すので、本文には書かない

## 言語の足し方

アプリに言語が増えたら (`values-*` が増えたら) サイトも同じ言語を足す。`scripts/check.py` はランチャーとサイトの言語が違うと失敗する。

1. `_data/languages.yml` に言語コード (`lang`・hreflang に使う。例 `zh-CN`)・フォルダ (`international/<小文字のコード>/`)・その言語での名前を足す
2. `_config.yml` の `defaults` に、そのフォルダの `lang` を足す
3. `_data/i18n.yml` (共通部分の文言・翻訳の注記) と `_data/nav.yml` (ナビ) にその言語の文言を足す
4. `international/<フォルダ>/` に 8 ページを訳して作る (front matter の `title` には、サイトのページは「Indigo Box」、アプリのページはアプリの名前を入れる)。`_data/apps.yml` の `tagline`・`nav` にもその言語の文言を足す
5. `scripts/check.py` の `LANGS` に足し、ビルドして検査を通す (`assets/lang.js` の言語の一覧は `_data/languages.yml` から作られる)

## 言語の出し分け

GitHub Pages ではサーバーで `Accept-Language` を見られないので、`assets/lang.js` が JavaScript で出し分ける。

- 動くのはトップ (`/`、`<html data-auto-lang>`) だけ。サイトの外から来た人を、言語の切り替えで前に選んだ言語 (`localStorage`) か、なければブラウザーの言語 (`navigator.languages`) のうちサイトにある最初の言語へ移す。どれもなければ英語。日本語なら移さない
- 言語の切り替えで選んだ言語は覚えておき、ブラウザーの言語より優先する (日本語を選んだ人はもう移さない)
- サイトの中からトップに戻ったとき・クローラー・JavaScript が無効なときは移さない。各言語のページは hreflang (x-default はトップ) で見つけてもらう
- 古い英語の URL (`/en/*.html`) は、`international/en/` の各ページの `redirect_from` で新しい URL へ転送する
- アプリの下へ移したページの古い URL (`/faq.html`・`/privacy.html`・`/feedback.html` と各言語の同じもの) は、`apps/indigo-launcher/` の各ページの `redirect_from` で転送する。転送ではアンカー (`#sideload-update` など) は引き継がれないので、新しい URL を案内する
- 連絡先のメールアドレスは `{{ site.contact_email }}` と書く (`_config.yml` で変える)。本文に `{{` `}}` や `{%` `%}` を文字として書くと Liquid として扱われるので注意する

## アイコンの書き出し

ランチャーのアイコン (隣の `flexible-launcher` のどれかのモジュールの `res/drawable/` にある `ic_launcher_*.xml`。無料版は `src/main`、Pro 版は `src/store`、APK 版は `src/sideload`) を変えたら、`python3 scripts/app_icon.py` で `assets/apps/` の 3 つを書き出し直す。3 つは製品ページの版の比較表に並べる。`scripts/check.py` はランチャーのアイコンと違うと失敗する。

## スクリーンショットの撮り方

見た目が変わったら、`scripts/screenshots.py` で全言語を撮り直す。新しく入れた状態から、最初の画面でアプリに同梱のホームのプリセットと天気の都市を選び、無料版のまま各画面を撮って WebP で保存する (`widgets`・`theme`・`home` は同じ名前のプリセットそのまま、ほかは `home` のプリセットが元)。配置と壁紙はアプリのプリセットが持ち、スクリプトには書かない。まっさらなエミュレーターだけを写すので、アカウント・連絡先・予定・通知は入らない。

```sh
# root になれる (google_apis の) エミュレーターに、最新の develop の store 版のデバッグ APK を入れておく。Pillow と、都市の検索と天気の予報を読むネットワークが要る
adb -s emulator-5554 install -r ../flexible-launcher/app/build/outputs/apk/store/debug/app-store-debug.apk
python3 scripts/screenshots.py emulator-5554          # 全言語 (ja en のように続けて書くと、その言語だけ)
```

- 本文には `{% include screenshot.html name="home" %}` と書く (ページの最初の画像だけ `eager=true` を付け、ほかは遅延読み込みにする)
- 画像を足すときは、`scripts/screenshots.py` の `capture`・`_data/screenshots.yml` (全言語の代替テキスト)・`scripts/check.py` の `SCREENSHOTS` に足す
- 撮ったら、個人の情報が写っていないことと、ウィジェットの文字が欠けていないこと (起動の直後に、まれに欠ける) を目で確かめる。欠けていたら、その言語を撮り直す

## 手元でのビルドと検査

Ruby と Bundler があれば:

```sh
bundle install
bundle exec jekyll build      # _site/ に出力する (bundle exec jekyll serve で http://localhost:4000 で見られる)
python3 scripts/check.py      # _site/ を検査する (assets/lang.js を試すのに Node が要る)
```

Ruby がない開発機では Docker で同じことができる:

```sh
docker run --rm -u $(id -u):$(id -g) -e HOME=/tmp -e BUNDLE_PATH=/site/vendor/bundle \
  -v "$PWD":/site -w /site ruby:3.3 sh -c 'bundle install && bundle exec jekyll build'
python3 scripts/check.py
```

Indigo Launcher のページの「入手する」は、配信を始めたら Google Play の入手先に書き換える。

APK 版は、プロジェクトを定期的に支援してくれる人だけに配る (一般には配らない)。だれでも入手できると読める説明を書かず、APK の入手先も載せない。見返りがあるので「寄付」ではなく「支援」と書く。支援のページは今は「準備中」とし、配布のサービスが決まったら「入手する」と FAQ の「APK 版を入手するには」(`#sideload-support`) に全言語でリンクを入れ、`scripts/check.py` の `check_apk_supporters` から「準備中」の検査を外す。

## 新しい版を出すとき

1. `apps/indigo-launcher/changes.html` の一番上に、その版の変更点を全言語で書く
2. **APK 版の配布が始まってから** `apps/indigo-launcher/updates.json` の `versionCode`・`versionName` を、配った APK と同じ値にする。先に変えると、まだ入手できない版を知らせてしまう

`updates.json` は APK 版のアプリが 1 日 1 回ほど読み、`versionCode` が端末の版より大きければ知らせる。Google Play 版は、新しい版を Google Play に確かめ、このファイルからは安全の警告だけを読む。

| キー | 中身 |
|---|---|
| `format` | ファイルの形式。`1` のまま変えない (配った版のアプリは `1` しか読まない)。情報を足すときは新しいキーを足す (知らないキーは無視される) |
| `apk.versionCode`・`apk.versionName` | 配っている最新の APK の版 (アプリの `app/build.gradle.kts` の値。`-sideload` は付けない) |
| `apk.changes` | 変更点のページ。言語のフォルダからのパスで書く (アプリが、その言語のフォルダを付けて開く) |
| `alerts` | 安全の警告の一覧 (下の「安全の警告を出すとき」)。無ければ `[]` |

アプリは「入手する」の場所 (`index.html` の `id="get"`) を開くので、この id を消さない。

## 安全の警告を出すとき

セキュリティリスクなどのある版を使っている人に、ホームを開いたときにダイアログを出し、更新・利用の停止・自己責任での継続から選んでもらう。アプリは、更新の通知をオフにしている人の分も含めて 1 日 1 回ほど `updates.json` を読み、入っている版が当てはまるかを端末の中で比べる。

1. 直した版を作り、**配布が始まってから**次へ進む (Google Play で公開され、APK も入手できる)。先に出すと、更新できないのに警告だけが出る。APK 版は、`apk.versionCode` を直した版にしてあること
2. 被害の状況を JVN・NVD・開発元などで確かめる。**確かめた日**を `harm.checked` に書く
3. `safety.html` に、件の ID を付けた `<section id="2026-001">` を**全言語**で書く。ひな形はページのコメントの中にある。ニュース記事や開発元のブログへのリンクは、こちらにだけ載せる
4. `updates.json` の `alerts` に 1 件足す (下の例)
5. ビルドして `python3 scripts/check.py` を通す。確認日の抜けや未来の日付・許可していない行き先のリンク・報告があるのに関連情報がないこと・言語の抜けも見つける
6. 出す前に、当てはまる版のアプリで見え方を確かめる (`SafetyWarningUiTest` の `readSafetyAlerts` に、書いた 1 件を渡しても試せる)。版の範囲を広く書くと、直した版の人にも出てしまうので、もう一度確かめる
7. `develop` にマージして公開する。1 日ほどで届く

```json
"alerts": [{
  "id": "2026-001",
  "kind": "security",
  "play": { "from": 1, "to": 3, "fixedName": "1.0.1" },
  "apk": { "from": 1, "to": 3, "fixedName": "1.0.1" },
  "harm": { "status": "none", "checked": "2026-12-23" },
  "links": [{ "name": { "ja": "JVN の脆弱性情報", "en": "JVN" }, "url": "https://jvn.jp/jp/JVN00000000/" }],
  "texts": {
    "ja": { "risk": "悪意あるユーザーに ○○ をされるおそれがあります。", "cause": "依存ライブラリ ○○ で、CVE-XXXX-XXXXX の脆弱性が発見されました。" },
    "en": { "risk": "…", "cause": "…" }
  }
}]
```

| キー | 中身 |
|---|---|
| `id` | 件の ID (英小文字・数字・`-`)。**出したあとは変えない** (変えると別の件になり、使い続けると選んだ人にもまた出る)。使い回さない |
| `kind` | `security` (セキュリティリスク)・`dataLoss` (データが失われるおそれ)・`defect` (重大な不具合) |
| `play`・`apk` | Google Play 版と APK 版の、当てはまる `versionCode` の範囲 (`from` 以上 `to` 以下) と、直った版の名前 `fixedName`。当てはまらない配り方は書かない |
| `harm.status` | 被害の状況。`none` (報告はない)・`reported` (報告がある)・`unknown` (分かっていない)。`reported` にすると、使い続けると選んだ人にも、もう一度だけダイアログが出る |
| `harm.checked` | 状況を**運営側が確かめた日** (`YYYY-MM-DD`)。`status` が変わらなくても、確かめ直したら更新する (ダイアログは出し直さず、設定の画面の日付だけが変わる) |
| `links` | 関連情報 (3 件まで)。JVN・NVD・CVE・Android の公式のセキュリティ情報・GitHub の脆弱性情報 (`github.com/advisories/`) だけ (`scripts/alerts.py` の `DESTINATIONS`。アプリの `SafetyWarnings.kt` と同じ)。ほかは `safety.html` に載せる。`reported` のときは、ここか `safety.html` に 1 件以上 |
| `texts` | 言語ごとの説明 (キーは `ja` と `international/` のフォルダ名)。`risk` に何が起こりうるかを専門用語を使わずに、`cause` に原因 (ライブラリの名前・CVE の番号) を書く。それぞれ 600 字まで。ただの文字として出る (HTML やリンクは書けない)。アプリは、その言語が無ければ英語を出す |

当てはまる人がいなくなったら `alerts` から消してよい (アプリの警告も消える)。`safety.html` の説明は記録として残す。まちがえて出したときも、`alerts` から消せば次の確認で消える。

## プライバシー ポリシーの元

`apps/indigo-launcher/privacy.html` はアプリのリポジトリ (indigo-launcher) の `docs/play-store/privacy-policy.md` を HTML にしたもの。公開する URL は https://www.indigobox.co.nz/apps/indigo-launcher/privacy.html。
アプリの権限や通信先が変わってそちらを直したら、このサイトの全言語のプライバシー ポリシーも合わせて直し、最終更新日を改める。正は日本語版で、翻訳のページにはその旨をレイアウトが書く。

## 公開

GitHub Pages で、`develop` ブランチの一番上 (`/`) を Jekyll でビルドして `https://www.indigobox.co.nz/` に公開する。Actions のワークフローは使わず、ブランチを置けば GitHub Pages がビルドする。`CNAME` に `www.indigobox.co.nz` を書いてある。
`develop` にマージした時点でサイトが変わるので、手元でビルドして `python3 scripts/check.py` が通ってからマージする。
