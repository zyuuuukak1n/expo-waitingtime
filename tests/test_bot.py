import pytest
import asyncio
from bot import format_wait_time_to_minutes, MyClient
import discord

def test_format_wait_time_to_minutes():
    # 正常系（特殊ケース）
    assert format_wait_time_to_minutes("受付停止") == "受付停止"
    assert format_wait_time_to_minutes("予約のみ受付") == "予約のみ受付"
    assert format_wait_time_to_minutes("待ち無し") == "待ち無し"
    
    # 正常系（時間）
    assert format_wait_time_to_minutes("10分") == "10"
    assert format_wait_time_to_minutes("1時間") == "60"
    assert format_wait_time_to_minutes("1時間30分") == "90"
    assert format_wait_time_to_minutes("2時間10分") == "130"

    # 異常系・想定外の文字列（パースされない場合は0を返す仕様）
    assert format_wait_time_to_minutes("不明") == "0"
    assert format_wait_time_to_minutes("100") == "0"
    assert format_wait_time_to_minutes("<script>alert(1)</script>") == "0"

@pytest.mark.asyncio
async def test_bot_initialization(mocker):
    """
    Botが起動時に正しくオートコンプリートデータ（JSONキャッシュ）を読み込めるかをテスト
    """
    intents = discord.Intents.default()
    bot = MyClient(intents=intents)
    
    # aiofilesの非同期読み込みをモックして、ダミーデータを返すようにする
    mocker.patch("bot.load_json_async", return_value={
        "pavilions": [{"name": "テスト館", "aliases": ["てすとかん"]}], 
        "wait_times": ["10分", "20分"]
    })
    
    await bot.load_autocomplete_data()
    
    # バリデーション用のキャッシュが正しく生成されているか確認
    assert "テスト館" in bot.valid_pavilions
    assert "10分" in bot.valid_wait_times
    assert "20分" in bot.valid_wait_times
    assert len(bot.valid_pavilions) == 1
    assert len(bot.valid_wait_times) == 2
