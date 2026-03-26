# bot.py
import discord
from discord import app_commands

TOKEN = ""  

class MyClient(discord.Client):
    def __init__(self):
        intents = discord.Intents.default()
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
     
        await self.tree.sync()


client = MyClient()


@client.tree.command(name="ban")
@app_commands.checks.has_permissions(ban_members=True)
async def ban_user(interaction: discord.Interaction, userid: int):
    guild = interaction.guild
    if guild is None:
        await interaction.response.send_message(
            "サーバー内でだけ使えるコマンドです。",
            ephemeral=True,
        )
        return

    target = discord.Object(id=userid)

    try:
        await guild.ban(
            target,
            reason=f"Banned by {interaction.user} via /ban",
            delete_message_days=0,
        )
        await interaction.response.send_message(
            f"ユーザーID {userid} をBANしました。",
            ephemeral=True,
        )

    except discord.NotFound:
        await interaction.response.send_message(
            "ユーザーが見つかりませんでした",
            ephemeral=True,
        )
    except discord.HTTPException:
        await interaction.response.send_message(
            "BAN中にエラーが発生しました。",
            ephemeral=True,
        )


client.run(TOKEN)