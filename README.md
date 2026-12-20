# www.indigobox.com

Indigo Launcher の公開用の静的ウェブサイト。ビルドは要らず、HTML と CSS をそのまま置けば動く。

## 構成

| パス | 中身 |
|---|---|
| `index.html` | トップ・機能紹介と、無料版・Pro 版・APK 版の比較表 |
| `faq.html` | 使い方・FAQ (権限が要る理由・Google との連携・APK 版の手動更新と Play プロテクトの警告) |
| `privacy.html` | プライバシー ポリシー |
| `contact.html` | フィードバックとお問い合わせ |
| `en/` | 上の 4 ページの英語版 (同じファイル名) |
| `assets/style.css` | すべてのページで使う見た目 (端末のダークモードに合わせる) |
| `scripts/check.py` | 検査: 日本語と英語のページがそろっているか、内部リンクが切れていないか、言語の切り替えリンクがあるか、仮置きが残っていないか |

ページを変えたら、日本語と英語の両方を直してから検査する:

```sh
python3 scripts/check.py
```

## 仮置き (公開前に決めること)

次の 2 つはまだ決まっていないので、`{{名前}}` のまま置いてある。決まったらすべてのページで置き換え、`scripts/check.py` の `ALLOWED_PLACEHOLDERS` から消す。

- `{{CONTACT_EMAIL}}`: 問い合わせとプライバシー ポリシーの連絡先のメールアドレス (`privacy.html`・`contact.html` と英語版)
- `{{FEEDBACK_FORM_URL}}`: フィードバックのフォーム (Google フォームなど) の URL (`contact.html` と英語版)

トップの「入手する」は、配信を始めたら Google Play と APK の入手先に書き換える。

## プライバシー ポリシーの元

`privacy.html` はアプリのリポジトリ (indigo-launcher) の `docs/play-store/privacy-policy.md` を HTML にしたもの。
アプリの権限や通信先が変わってそちらを直したら、このサイトの日本語版と英語版も合わせて直し、最終更新日を改める。

## 公開

公開の方法 (GitHub Pages など) とドメインの設定はまだしていない。
