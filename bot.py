import discord
from discord import app_commands
import json
import os
from typing import List, Dict, Any
from datetime import datetime
import aiohttp
import re
import aiofiles
import asyncio
import logging
from dotenv import load_dotenv

# --- 環境変数の読み込み ---
load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")
APP_ENV = os.getenv("APP_ENV", "development")
DEV_GUILD_ID = os.getenv("DEV_GUILD_ID")

# --- ロギングの設定 ---
logging.basicConfig(
    level=logging.INFO if APP_ENV == "production" else logging.DEBUG,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    handlers=[
        logging.FileHandler("app.log", encoding="utf-8"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("waitingtime_bot")

# -------------------- 設定 --------------------
CONFIG_FILE = "config.json"
AUTOCOMPLETE_FILE = "autocomplete_data.json"
LOG_FILE = "report_log.csv"
# ---------------------------------------------

# ロック機構（ファイル書き込み用）
config_lock = asyncio.Lock()
log_lock = asyncio.Lock()

# --- 非同期ファイルI/O関数 ---
async def load_json_async(file_path: str) -> Dict[str, Any]:
    if not os.path.exists(file_path): 
        return {}
    try:
        async with aiofiles.open(file_path, 'r', encoding='utf-8') as f:
            content = await f.read()
            if not content.strip():
                return {}
            return json.loads(content)
    except (json.JSONDecodeError, FileNotFoundError) as e:
        logger.warning(f"Failed to load JSON from {file_path}: {e}")
        return {}

async def save_json_async(data: dict, file_path: str):
    async with config_lock:
        try:
            async with aiofiles.open(file_path, 'w', encoding='utf-8') as f:
                content = json.dumps(data, indent=4, ensure_ascii=False)
                await f.write(content)
        except Exception as e:
            logger.error(f"Failed to save JSON to {file_path}: {e}")

# --- BOTクライアントの定義 ---
class MyClient(discord.Client):
    def __init__(self, *, intents: discord.Intents):
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)
        self.report_command_id = None
        self.session = None
        
        # インメモリキャッシュ
        self.autocomplete_data = {}
        self.valid_pavilions = []
        self.valid_wait_times = []

    async def load_autocomplete_data(self):
        """起動時にオートコンプリート用データをメモリにキャッシュする"""
        logger.info("Loading autocomplete data into memory...")
        self.autocomplete_data = await load_json_async(AUTOCOMPLETE_FILE)
        pavilions = self.autocomplete_data.get("pavilions", [])
        self.valid_pavilions = [p.get("name") for p in pavilions if "name" in p]
        self.valid_wait_times = self.autocomplete_data.get("wait_times", [])
        logger.info(f"Loaded {len(self.valid_pavilions)} pavilions and {len(self.valid_wait_times)} wait times.")

    async def setup_hook(self):
        self.session = aiohttp.ClientSession()
        await self.load_autocomplete_data()
        
        # 環境に応じたコマンド同期
        if APP_ENV == "development" and DEV_GUILD_ID:
            try:
                guild = discord.Object(id=int(DEV_GUILD_ID))
                self.tree.copy_global_to(guild=guild)
                await self.tree.sync(guild=guild)
                logger.info(f"Commands synced to Dev Guild: {DEV_GUILD_ID}")
            except Exception as e:
                logger.error(f"Failed to sync commands to dev guild: {e}")
        else:
            await self.tree.sync()
            logger.info("Commands synced globally.")

    async def on_ready(self):
        try:
            guild_to_fetch = discord.Object(id=int(DEV_GUILD_ID)) if (APP_ENV == "development" and DEV_GUILD_ID) else None
            registered_commands = await self.tree.fetch_commands(guild=guild_to_fetch)
            for cmd in registered_commands:
                if cmd.name == 'report':
                    self.report_command_id = cmd.id
                    break
        except Exception as e:
            logger.error(f"コマンドの取得中にエラーが発生しました: {e}")

        if self.report_command_id:
            logger.info(f"'report' コマンドのID ({self.report_command_id}) を取得しました。")
        else:
            logger.warning("警告: 'report' コマンドのIDが取得できませんでした。")

        logger.info("---------------------------------")
        logger.info(f"BOT名: {self.user.name}")
        logger.info(f"BOT ID: {self.user.id}")
        logger.info("ステータス: オンライン")
        logger.info("---------------------------------")
    
    async def on_close(self):
        if self.session:
            await self.session.close()

intents = discord.Intents.default()
bot = MyClient(intents=intents)

def format_wait_time_to_minutes(wait_time_str: str) -> str:
    """待ち時間の文字列を分単位の数値に変換する関数"""
    special_cases = ["受付停止", "予約のみ受付", "待ち無し"]
    if wait_time_str in special_cases:
        return wait_time_str

    total_minutes = 0
    hour_match = re.search(r'(\d+)\s*時間', wait_time_str)
    if hour_match:
        total_minutes += int(hour_match.group(1)) * 60

    minute_match = re.search(r'(\d+)\s*分', wait_time_str)
    if minute_match:
        total_minutes += int(minute_match.group(1))

    return str(total_minutes)

async def log_report(pavilion: str, wait_time: str):
    """報告内容をCSVファイルに非同期で記録する"""
    now = datetime.now().strftime('%Y%m%d%H%M')
    formatted_wait_time = format_wait_time_to_minutes(wait_time)
    
    async with log_lock:
        file_exists = os.path.exists(LOG_FILE)
        try:
            async with aiofiles.open(LOG_FILE, 'a', encoding='utf-8-sig') as f:
                if not file_exists:
                    await f.write('DateTime,Pavilion,WaitingTime\n')
                
                # CSVライターの代わりに直接フォーマットして書き込む（aiofilesはcsvモジュールを直接サポートしないため）
                # 値にカンマが含まれる場合の処理を簡易的に実装
                safe_pavilion = f'"{pavilion}"' if ',' in pavilion else pavilion
                safe_wait_time = f'"{formatted_wait_time}"' if ',' in formatted_wait_time else formatted_wait_time
                await f.write(f'{now},{safe_pavilion},{safe_wait_time}\n')
        except Exception as e:
            logger.error(f"Failed to write to log file: {e}")

async def get_or_create_webhook(channel: discord.TextChannel) -> discord.Webhook:
    webhooks = await channel.webhooks()
    for wh in webhooks:
        if wh.user == bot.user:
            return wh
    return await channel.create_webhook(name=f"{bot.user.name} Reporter")

# --- スラッシュコマンドの定義 ---
@bot.tree.command(name="setup", description="BOTの案内メッセージと投稿チャンネルを設定します。(管理者用)")
@app_commands.describe(
    guidance_channel="案内メッセージを投稿するチャンネル",
    post_channel="待ち時間の報告が投稿されるチャンネル"
)
@app_commands.checks.has_permissions(manage_guild=True)
async def setup(interaction: discord.Interaction, guidance_channel: discord.TextChannel, post_channel: discord.TextChannel):
    await interaction.response.defer(ephemeral=True)
    
    try:
        webhook = await get_or_create_webhook(post_channel)
    except discord.Forbidden:
        await interaction.followup.send("エラー: 投稿チャンネルで**「ウェブフックの管理」**権限がありません。", ephemeral=True)
        return
    except Exception as e:
        logger.error(f"Webhook creation error: {e}")
        await interaction.followup.send("内部エラーが発生しました。権限等を確認してください。", ephemeral=True)
        return

    config = await load_json_async(CONFIG_FILE)
    guild_id = str(interaction.guild.id)
    config[guild_id] = {
        "guidance_channel_id": guidance_channel.id,
        "post_channel_id": post_channel.id,
        "webhook_url": webhook.url,
    }
    await save_json_async(config, CONFIG_FILE)

    command_mention = f"</report:{bot.report_command_id}>" if bot.report_command_id else "`/report`"
    
    try:
        await guidance_channel.send(f"**パビリオンの待ち時間を報告するには、下のコマンドをクリック！**\n{command_mention}")
        embed = discord.Embed(
            title="✅ 設定完了",
            description=f"案内メッセージを {guidance_channel.mention} に投稿しました。\n報告内容は {post_channel.mention} に投稿されます。",
            color=discord.Color.blue()
        )
        await interaction.followup.send(embed=embed, ephemeral=True)
    except discord.Forbidden:
        await interaction.followup.send(f"エラー: {guidance_channel.mention} にメッセージを送信する権限がありません。", ephemeral=True)
    except Exception as e:
        logger.error(f"Setup message send error: {e}")
        await interaction.followup.send("案内メッセージの送信中にエラーが発生しました。", ephemeral=True)


@bot.tree.command(name="report", description="パビリオンの待ち時間を報告します。")
@app_commands.describe(pavilion="パビリオン名を入力し候補から選択してください。", wait_time="待ち時間を入力し候補から選択してください。")
async def report(interaction: discord.Interaction, pavilion: str, wait_time: str):
    # 厳格なサーバー側バリデーション
    if pavilion not in bot.valid_pavilions:
        logger.warning(f"Invalid pavilion reported by {interaction.user.id}: {pavilion}")
        await interaction.response.send_message(f"エラー：「{pavilion}」は登録されていないパビリオン名です。サジェストから選択してください。", ephemeral=True)
        return
    
    if wait_time not in bot.valid_wait_times:
        logger.warning(f"Invalid wait time reported by {interaction.user.id}: {wait_time}")
        await interaction.response.send_message(f"エラー：「{wait_time}」は無効な待ち時間です。サジェストから選択してください。", ephemeral=True)
        return
    
    config = await load_json_async(CONFIG_FILE)
    guild_config = config.get(str(interaction.guild.id))

    if not guild_config or "webhook_url" not in guild_config:
        return await interaction.response.send_message("エラー: 報告先が設定されていません。管理者に連絡してください。", ephemeral=True)
    
    webhook_url = guild_config["webhook_url"]
    
    message_content = f"**{pavilion}**：`{wait_time}`"
    special_cases = ["受付停止", "予約のみ受付", "待ち無し"]
    if wait_time not in special_cases:
        message_content += "待ち"

    try:
        webhook = discord.Webhook.from_url(webhook_url, session=bot.session)
        await webhook.send(
            content=message_content,
            username=interaction.user.display_name,
            avatar_url=interaction.user.display_avatar.url or interaction.user.default_avatar.url
        )
        
        # ログ記録も非同期で行う
        asyncio.create_task(log_report(pavilion, wait_time))
        await interaction.response.send_message("✅ 報告しました！ありがとうございます。", ephemeral=True)

    except discord.NotFound:
        logger.error(f"Webhook not found for guild {interaction.guild.id}")
        await interaction.response.send_message("報告エラー: Webhookが削除されている可能性があります。再度 `/setup` を実行してください。", ephemeral=True)
    except Exception as e:
        logger.error(f"Webhook送信エラー: {e}")
        await interaction.response.send_message("内部エラーが発生しました。しばらく経ってからお試しください。", ephemeral=True)

# --- オートコンプリートの定義 ---
@report.autocomplete('pavilion')
async def pavilion_autocomplete(interaction: discord.Interaction, current: str) -> List[app_commands.Choice[str]]:
    # メモリキャッシュから取得
    pavilions_data = bot.autocomplete_data.get("pavilions", [])
    choices = []
    current_lower = current.lower()
    
    for pavilion_obj in pavilions_data:
        name = pavilion_obj.get("name", "")
        aliases = pavilion_obj.get("aliases", [])
        if current_lower in name.lower() or any(current_lower in alias.lower() for alias in aliases):
            choices.append(app_commands.Choice(name=name, value=name))
            if len(choices) >= 25:
                break
    return choices

@report.autocomplete('wait_time')
async def wait_time_autocomplete(interaction: discord.Interaction, current: str) -> List[app_commands.Choice[str]]:
    # メモリキャッシュから取得
    wait_times = bot.valid_wait_times
    current_lower = current.lower()
    
    choices = [app_commands.Choice(name=t, value=t) for t in wait_times if current_lower in t.lower()]
    return choices[:25]
    
# --- エラーハンドリング ---
@bot.tree.error
async def on_app_command_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    logger.error(f"コマンド実行中にエラーが発生しました: {error}", exc_info=True)
    
    error_message = "内部エラーが発生しました。しばらく経ってから再度お試しください。"
    
    if isinstance(error, app_commands.MissingPermissions):
        error_message = "❌ このコマンドを実行するには、サーバーの管理権限が必要です。"
    
    try:
        if interaction.response.is_done():
            await interaction.followup.send(error_message, ephemeral=True)
        else:
            await interaction.response.send_message(error_message, ephemeral=True)
    except Exception as e:
        logger.error(f"エラーメッセージの送信にも失敗しました: {e}")

# --- BOTの実行 ---
if __name__ == "__main__":
    if not TOKEN:
        logger.critical("DISCORD_TOKENが環境変数に設定されていません。")
        exit(1)
    
    bot.run(TOKEN)