# パビリオン待ち時間報告BOT (expo-waitingtime)

<div align="center">
  <img src="bot-icon.jpg" alt="Bot Icon" width="150" height="150" />
  <h3>🎉 スムーズなパビリオン体験をサポートするDiscord BOT 🎉</h3>
</div>

## 📖 プロジェクト概要
**expo-waitingtime** は、Discord上でパビリオンの「現在の待ち時間」を報告し、リアルタイムに情報を共有するためのBOTアプリケーションです！
ユーザーがスラッシュコマンドを使って直感的にパビリオン名と待ち時間を入力でき、入力の際にはオートコンプリート（入力候補サジェスト）が強力にサポートします。報告されたデータは指定されたチャンネルへ瞬時に連携され、さらにCSV形式でログとして蓄積されるため、あとからの分析にも役立ちます。

> [!NOTE]
> 本プロジェクトは、元々ローカル環境での運用を想定していたものを、GitHub公開に向けてセキュリティ・パフォーマンス・防御的設計の観点から全面的にリファクタリングしたものです。シークレット情報の環境変数化、厳密なサーバー側バリデーション、非同期処理による高速化が施されています。

## ✨ 主な機能
- ⏱️ **待ち時間報告（`/report`）**: パビリオン名と待ち時間を選択して簡単に報告できます。
- 🪄 **高度なオートコンプリート**: パビリオン名の「ひらがな」や「略称（エイリアス）」からの検索に対応。ユーザーの入力ミスを削減します。
- 🛡️ **堅牢なサーバー側検証**: 不正な文字列やコマンドをブロックするホワイトリスト方式のバリデーションを搭載。
- 📝 **ログ出力とWebhook連携**: 設定したチャンネルへ自動投稿され、同時に `report_log.csv` へフォーマットされたデータが記録されます。
- ⚡ **高速・安全な非同期処理**: ファイルアクセス時の競合を防ぐロック機構と、インメモリキャッシュによる高速なレスポンスを実現しています。

## 🚀 使用技術
- **言語**: Python 3.10+
- **ライブラリ**: 
  - `discord.py` (Discord APIの操作)
  - `python-dotenv` (環境変数の管理)
  - `aiofiles` (非同期ファイルI/O)
  - `aiohttp` (非同期HTTP通信)
  - `pytest`, `pytest-asyncio` (テスト自動化)

## 🛠️ セットアップ手順

1. **リポジトリのクローン**
   ```bash
   git clone https://github.com/zyuuuukak1n/expo-waitingtime.git
   cd expo-waitingtime
   ```

2. **依存関係のインストール**
   ```bash
   pip install -r requirements.txt
   ```
   *(※ `requirements.txt` がない場合は `pip install discord.py python-dotenv aiofiles aiohttp` を実行してください)*

3. **環境変数の設定**
   `.env.example` をコピーして `.env` ファイルを作成し、DiscordのBOTトークンを設定してください。
   ```bash
   cp .env.example .env
   ```
   `.env` ファイルの内容例:
   ```env
   DISCORD_TOKEN=あなたの_BOT_TOKEN
   APP_ENV=development
   DEV_GUILD_ID=テスト用サーバーのID
   ```

4. **初期設定ファイルの準備**
   ```bash
   cp config.example.json config.json
   ```

5. **BOTの起動**
   ```bash
   python bot.py
   ```

## 🎮 使い方
BOTをサーバーに導入後、管理者権限を持つユーザーが以下のコマンドを実行して初期設定を行います。

- **`/setup [案内チャンネル] [投稿チャンネル]`**
  ユーザー向けに「報告はこちらから」という案内メッセージを送信し、同時に報告を受け取るチャンネルを設定します。

- **`/report [パビリオン名] [待ち時間]`**
  一般ユーザーがパビリオンの待ち時間を報告するコマンドです。入力欄ではオートコンプリートが動作します。

## 🧪 テストの実行
本プロジェクトは `pytest` を用いた自動テストを組み込んでいます。
```bash
pip install pytest pytest-asyncio pytest-mock
pytest tests/
```

## 📄 ライセンス
This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---
**作成者:** zyuuuukak1n  
**GitHub:** [https://github.com/zyuuuukak1n](https://github.com/zyuuuukak1n)
