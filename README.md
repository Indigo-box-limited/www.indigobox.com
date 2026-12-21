# www.indigobox.com

Indigo Launcher の公開用のウェブサイト。GitHub Pages の Jekyll で、ヘッダー・ナビ・フッターなどの共通部分をレイアウトにまとめてビルドする。

## 構成

| パス | 中身 |
|---|---|
| `index.html` | トップ・機能紹介と、無料版・Pro 版・APK 版の比較表 |
| `faq.html` | 使い方・FAQ (権限が要る理由・Google との連携・APK 版の手動更新と Play プロテクトの警告) |
| `privacy.html` | プライバシー ポリシー |
| `contact.html` | フィードバックとお問い合わせ |
| `feedback.html` | フィードバックの送り方 (アプリの設定の「フィードバックを送る」と、連絡先のメールアドレス)。`/feedback` で開ける |
| `international/<言語>/` | 上の 5 ページの翻訳 (同じファイル名)。`en` (英語)・`zh-cn` (中国語 簡体字)・`ko` (韓国語)・`es` (スペイン語)・`pt` (ポルトガル語)・`hi` (ヒンディー語)。日本語が原文で、ほかは AI による翻訳 |
| `_config.yml` | Jekyll の設定。公開する URL・連絡先のメールアドレス (`site.contact_email`)・フォルダごとの言語 (`defaults`)・古い URL の転送 (`jekyll-redirect-from`)・出力から外すファイル |
| `_layouts/default.html` | すべてのページの `<head>` (title・description・CSS・全言語の hreflang と x-default)・ヘッダー・翻訳の注記・フッター |
| `_includes/` | ナビ (`nav.html`) と言語の切り替え (`lang-switch.html`、全言語の一覧) |
| `_data/languages.yml` | サイトの言語の一覧 (言語コード・フォルダ・言語の名前)。言語の切り替え・hreflang・`assets/lang.js` はここから作る |
| `_data/nav.yml` | ナビの項目と、その全言語の文言。フッターにも出すものは `footer: true` |
| `_data/i18n.yml` | 共通部分の言語ごとの文言 (言語の切り替えの見出し・フッターの一文・翻訳の注記・プライバシー ポリシーの注記) |
| `assets/style.css` | すべてのページで使う見た目 (端末のダークモードに合わせる) |
| `assets/lang.js` | 言語の自動の出し分け (下の「言語の出し分け」) |
| `scripts/check.py` | 検査: ビルドした `_site/` の全言語の各ページの `lang`・`title`・hreflang・言語の切り替え・ナビ・翻訳の注記・内部リンク・連絡先・仮置きや Liquid の消し忘れ、古い `/en/` からの転送、`assets/lang.js` の動き (Node で試す)、元のページがレイアウトを使っているか、サイトの言語がランチャー (隣の `flexible-launcher` の `res/values*/strings.xml`) の言語と同じか |
| `Gemfile` | 手元でビルドするための `github-pages` gem (GitHub Pages と同じ版の Jekyll とプラグイン) |

## ページの直し方

各ページは、front matter (`title`・`description`) と本文 (`<main>` など) だけを書く。`lang` は `_config.yml` で決まり (ルートは `ja`、`international/<言語>/` はその言語)、ほかの言語のページへのリンクは同じファイル名から作る。

- **本文を変えたら、全言語 (日本語と `international/` の 6 言語) を同じ変更で直す。** 日本語を原文として直し、ほかの言語はそれを訳す (AI による翻訳でよい)。一部の言語だけ古いままにしない
- 機能名・設定名などの用語は、アプリのその言語の `strings.xml` (`values-ja`・`values`・`values-zh-rCN`・`values-ko`・`values-es`・`values-pt`・`values-hi`) の訳にそろえる
- ナビの項目を足すときは `_data/nav.yml` に全言語の文言で 1 つ足すだけでよい (全ページのナビに出る)
- ページを足すときは、ルートと `international/` の全言語に同じファイル名で作り、`scripts/check.py` の `PAGES` に足す
- 翻訳の注記 (AI による翻訳であること。プライバシー ポリシーでは日本語の原文が正であること) はレイアウトが出すので、本文には書かない

## 言語の足し方

アプリに言語が増えたら (`values-*` が増えたら) サイトも同じ言語を足す。`scripts/check.py` はランチャーとサイトの言語が違うと失敗する。

1. `_data/languages.yml` に言語コード (`lang`・hreflang に使う。例 `zh-CN`)・フォルダ (`international/<小文字のコード>/`)・その言語での名前を足す
2. `_config.yml` の `defaults` に、そのフォルダの `lang` を足す
3. `_data/i18n.yml` (共通部分の文言・翻訳の注記) と `_data/nav.yml` (ナビ) にその言語の文言を足す
4. `international/<フォルダ>/` に 5 ページを訳して作る (front matter の `title` には「Indigo Launcher」を入れる)
5. `scripts/check.py` の `LANGS` に足し、ビルドして検査を通す (`assets/lang.js` の言語の一覧は `_data/languages.yml` から作られる)

## 言語の出し分け

GitHub Pages ではサーバーで `Accept-Language` を見られないので、`assets/lang.js` が JavaScript で出し分ける。

- 動くのはトップ (`/`、`<html data-auto-lang>`) だけ。サイトの外から来た人を、言語の切り替えで前に選んだ言語 (`localStorage`) か、なければブラウザーの言語 (`navigator.languages`) のうちサイトにある最初の言語へ移す。どれもなければ英語。日本語なら移さない
- 言語の切り替えで選んだ言語は覚えておき、ブラウザーの言語より優先する (日本語を選んだ人はもう移さない)
- サイトの中からトップに戻ったとき・クローラー・JavaScript が無効なときは移さない。各言語のページは hreflang (x-default はトップ) で見つけてもらう
- 古い英語の URL (`/en/*.html`) は、`international/en/` の各ページの `redirect_from` で新しい URL へ転送する
- 連絡先のメールアドレスは `{{ site.contact_email }}` と書く (`_config.yml` で変える)。本文に `{{` `}}` や `{%` `%}` を文字として書くと Liquid として扱われるので注意する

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

トップの「入手する」は、配信を始めたら Google Play と APK の入手先に書き換える。

## プライバシー ポリシーの元

`privacy.html` はアプリのリポジトリ (indigo-launcher) の `docs/play-store/privacy-policy.md` を HTML にしたもの。
アプリの権限や通信先が変わってそちらを直したら、このサイトの全言語のプライバシー ポリシーも合わせて直し、最終更新日を改める。正は日本語版で、翻訳のページにはその旨をレイアウトが書く。

## 公開

GitHub Pages で、`develop` ブランチの一番上 (`/`) を Jekyll でビルドして `https://www.indigobox.co.nz/` に公開する。Actions のワークフローは使わず、ブランチを置けば GitHub Pages がビルドする。`CNAME` に `www.indigobox.co.nz` を書いてある。
`develop` にマージした時点でサイトが変わるので、手元でビルドして `python3 scripts/check.py` が通ってからマージする。
