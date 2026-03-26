from .user_commands import setup_user_commands
from .admin_commands import setup_admin_commands

def setup_commands(bot):
    """全コマンドのセットアップ"""
    setup_user_commands(bot)
    setup_admin_commands(bot)
    
    @bot.event
    async def on_ready():
        from ui import HotelButtonView
        bot.add_view(HotelButtonView(category_id=1355769666676592770))
        print(f"Logged in as {bot.user} and views are registered.")