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
| `en/` | 上の 5 ページの英語版 (同じファイル名) |
| `_config.yml` | Jekyll の設定。公開する URL・連絡先のメールアドレス (`site.contact_email`)・ページの既定の言語・出力から外すファイル |
| `_layouts/default.html` | すべてのページの `<head>` (title・description・CSS・hreflang)・ヘッダー・フッター |
| `_includes/` | ナビ (`nav.html`) と言語の切り替え (`lang-switch.html`) |
| `_data/nav.yml` | ナビの項目と、その日本語・英語の文言。フッターにも出すものは `footer: true` |
| `_data/i18n.yml` | 共通部分の言語ごとの文言 (言語の切り替えの表示・フッターの一文) |
| `assets/style.css` | すべてのページで使う見た目 (端末のダークモードに合わせる) |
| `scripts/check.py` | 検査: ビルドした `_site/` の各ページの `lang`・`title`・相互の言語リンク・ナビ・内部リンク・連絡先・仮置きや Liquid の消し忘れと、元のページがレイアウトを使っているか |
| `Gemfile` | 手元でビルドするための `github-pages` gem (GitHub Pages と同じ版の Jekyll とプラグイン) |

## ページの直し方

各ページは、front matter (`title`・`description`) と本文 (`<main>` など) だけを書く。`lang` は `_config.yml` で決まり (ルートは `ja`、`en/` は `en`)、もう一方の言語のページへのリンクは同じファイル名から作る。

- 本文を変えたら、日本語と英語の両方を直す
- ナビの項目を足すときは `_data/nav.yml` に 1 つ足すだけでよい (全ページのナビに出る)
- ページを足すときは、ルートと `en/` に同じファイル名で作り、`scripts/check.py` の `PAGES` に足す
- 連絡先のメールアドレスは `{{ site.contact_email }}` と書く (`_config.yml` で変える)。本文に `{{` `}}` や `{%` `%}` を文字として書くと Liquid として扱われるので注意する

## 手元でのビルドと検査

Ruby と Bundler があれば:

```sh
bundle install
bundle exec jekyll build      # _site/ に出力する (bundle exec jekyll serve で http://localhost:4000 で見られる)
python3 scripts/check.py      # _site/ を検査する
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
アプリの権限や通信先が変わってそちらを直したら、このサイトの日本語版と英語版も合わせて直し、最終更新日を改める。

## 公開

GitHub Pages で、`develop` ブランチの一番上 (`/`) を Jekyll でビルドして `https://www.indigobox.co.nz/` に公開する。Actions のワークフローは使わず、ブランチを置けば GitHub Pages がビルドする。`CNAME` に `www.indigobox.co.nz` を書いてある。
`develop` にマージした時点でサイトが変わるので、手元でビルドして `python3 scripts/check.py` が通ってからマージする。
