import discord
from discord import app_commands, Embed
from database import get_balance, remove_balance, add_balance, get_total_call_time

def setup_user_commands(bot):
    """一般ユーザー用コマンドのセットアップ"""
    
    @bot.tree.command(name="残高確認", description="あなたの現在の残高を確認します")
    async def check_balance(interaction: discord.Interaction):
        balance = get_balance(interaction.user.id)
        await interaction.response.send_message(f"残高：**{balance} Royal**", ephemeral=True)

    @bot.tree.command(name="送金", description="他のユーザーに送金します")
    @app_commands.describe(user="送金先のユーザー", amount="送金する額", note="備考（任意）")
    async def send_money(interaction: discord. Interaction, user: discord.Member, amount: int, note: str = None):
        if amount <= 0:
            await interaction.response.send_message("送金額は1以上にしてください。", ephemeral=True)
            return

        sender_balance = get_balance(interaction.user.id)
        if sender_balance < amount:
            await interaction.response.send_message("残高が足りません。", ephemeral=True)
            return

        remove_balance(interaction.user.id, amount)
        add_balance(user.id, amount)

        sender_balance = get_balance(interaction.user.id)

        await interaction.response.send_message(
            f"{user.mention} に **{amount} Royal** を送金しました。\n"
            f"あなたの現在の残高:  **{sender_balance} Royal**",
            ephemeral=True
        )

        target_user_id = 1373300473242849280

        special_log_channel_id = 1483450969562808370
        default_log_channel_id = 1483450969562808370
        log_channel_id = special_log_channel_id if user.id == target_user_id else default_log_channel_id
        log_channel = interaction.guild.get_channel(log_channel_id)

        if log_channel:
            embed = discord.Embed(
                title="**送金ログ**",
                description=f"{interaction.user.mention} が {user.mention} に **{amount} Royal** を送金しました。",
                color=discord.Color.from_str("#202020")
            )
            if note:
                embed.add_field(name="備考", value=note, inline=False)
            await log_channel.send(embed=embed)

        try:
            sender_dm = (
                f"あなたは {user.mention} に **{amount} Royal** を送金しました。\n"
                f"現在の残高: **{sender_balance} Royal**"
            )
            if note:
                sender_dm += f"\n備考: {note}"
            await interaction.user.send(sender_dm)
        except discord. Forbidden:
            print(f"送金者 {interaction.user} にDMを送信できませんでした。")

        try:
            recipient_balance = get_balance(user.id)
            recipient_dm = (
                f"{interaction.user.mention} から **{amount} Royal** が送金されました。\n"
                f"現在の残高: **{recipient_balance} Royal**"
            )
            if note:
                recipient_dm += f"\n備考:  {note}"
            await user.send(recipient_dm)
        except discord.Forbidden:
            print(f"受取者 {user} にDMを送信できませんでした。")

    @bot.tree.command(name="ホテル利用", description="指定したユーザーに通話参加権限を与えます。")
    async def hotel_use(interaction: discord.Interaction, user: discord.Member):
        if not interaction.user.voice or not interaction.user.voice.channel: 
            await interaction.response.send_message("現在、ボイスチャンネルに参加していません。", ephemeral=True)
            return

        voice_channel = interaction.user.voice. channel

        allowed_users = [
            member for member, permissions in voice_channel.overwrites.items()
            if isinstance(member, discord.Member) and permissions.connect
        ]

        if len(allowed_users) >= 2:
            await interaction. response.send_message(
                f"この通話はすでに2人までの制限に達しています。", ephemeral=True
            )
            return

        await voice_channel.set_permissions(user, connect=True, view_channel=True)
        await interaction.response.send_message(
            f"{user.display_name} に通話チャンネルへの参加権限を付与しました。", ephemeral=True
        )

    @bot.tree.command(name="累計通話時間", description="あなたの累計通話時間を表示します")
    async def total_call_time_command(interaction: discord.Interaction):
        total = get_total_call_time(interaction.user.id)
        await interaction.response.send_message(
            f"あなたの累計通話時間は **{total}** です。",
            ephemeral=True,
        )

