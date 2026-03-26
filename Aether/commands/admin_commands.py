import discord
from discord import app_commands, Embed
from typing import Literal
from datetime import datetime

from database import (
    get_balance,
    add_balance,
    remove_balance,
)
from ui import HotelButtonView, HotelSubscriptionView, TwoShotSubscriptionView, BankMenuView


DEFAULT_ADMIN_ROLE_IDS = [
    1436985931403104296,
    1428715246465454120,
]

COMMAND_SPECIFIC_ROLES: dict[str, list[int]] = {
    "残高変更": [],
    "ロール残高変更": [],
    "残高一覧": [],
    "指定残高確認": [],
    "指定ロール残高確認": [],
    "ホテル作成ボタン設置": [],
    "ホテルサブスクボタン設置": [891332546237984819],
    "ツーショサブスクボタン設置": [],
}

BALANCE_LOG_CHANNEL_ID = 1483450969562808370
ADMIN_COMMAND_LOG_CHANNEL_ID = 1483450969562808370


def has_admin_permission(command_name: str | None = None):
    """管理者権限または指定ロールを持っているかチェックするデコレータ"""

    async def predicate(interaction: discord.Interaction) -> bool:
        if interaction.user.guild_permissions.administrator:
            return True

        user_role_ids = [role.id for role in interaction.user.roles]

        if any(role_id in DEFAULT_ADMIN_ROLE_IDS for role_id in user_role_ids):
            return True

        if command_name and command_name in COMMAND_SPECIFIC_ROLES:
            additional_roles = COMMAND_SPECIFIC_ROLES[command_name]
            if any(role_id in additional_roles for role_id in user_role_ids):
                return True

        await interaction.response.send_message(
            "このコマンドを使用する権限がありません。",
            ephemeral=True,
        )
        return False

    return app_commands.check(predicate)


async def log_admin_command(
    interaction: discord.Interaction,
    command_name: str,
    details: str | None = None,
    target_user: discord.abc.User | None = None,
    target_role: discord.Role | None = None,
) -> None:
    """管理用ログチャンネルにEmbedでコマンド実行ログを送信"""

    log_channel = interaction.guild.get_channel(ADMIN_COMMAND_LOG_CHANNEL_ID)
    if not isinstance(log_channel, discord.TextChannel):
        return

    embed = discord.Embed(
        title="**管理コマンド使用ログ**",
        color=discord.Color.purple(),
        timestamp=datetime.now(),
    )

    embed.add_field(name="実行者", value=interaction.user.mention, inline=True)
    embed.add_field(name="コマンド", value=f"`/{command_name}`", inline=True)

    if target_user is not None:
        embed.add_field(name="対象ユーザー", value=target_user.mention, inline=True)

    if target_role is not None:
        embed.add_field(name="対象ロール", value=target_role.mention, inline=True)

    if details:
        embed.add_field(name="詳細", value=details, inline=False)

    embed.set_footer(text=f"実行者ID: {interaction.user.id}")

    await log_channel.send(embed=embed)


def setup_admin_commands(bot: discord.Client) -> None:
    """銀行（残高管理）とホテル関連だけを登録する"""

    tree = bot.tree

    @tree.command(
        name="ホテル作成ボタン設置",
        description="ホテル用のボタン付きメッセージを送信します。（管理者専用）",
    )
    @has_admin_permission("ホテル作成ボタン設置")
    async def send_hotel_message(interaction: discord.Interaction) -> None:
        category_id = 1483481690671288351
        channel_id = 1483451917559529603

        channel = interaction.guild.get_channel(channel_id)
        if not isinstance(channel, discord.TextChannel):
            await interaction.response.send_message("チャンネルが見つかりませんでした。", ephemeral=True)
            return

        view = HotelButtonView(category_id=category_id)

        embed = Embed(
            description=(
                "**ホテル利用案内**\n\n"
                "**ツーショット**：**0 Royal**\n"
                "－ ロール制限を無視して使える2ショット\n\n"
                "**シークレット**：**0 Royal**\n"
                "－ ツーショット ＋ 管理にしか見えない\n\n"
                "**フリーダム**：**100,000 Royal**\n"
                "－ 全てを自由に利用可能\n\n"

            ),
            color=discord.Color.from_str("#9200db"),
        )

        await channel.send(embed=embed, view=view)
        await interaction.response.send_message("ホテル用メッセージを送信しました。", ephemeral=True)

        await log_admin_command(
            interaction,
            "ホテル作成ボタン設置",
            details=f"設置先: {channel.mention}",
        )


    @tree.command(
        name="指定残高確認",
        description="指定ユーザーの残高を確認（管理者専用）",
    )
    @has_admin_permission("指定残高確認")
    async def check_user_balance(
        interaction: discord.Interaction,
        user: discord.User,
    ) -> None:
        balance = get_balance(user.id)
        await interaction.response.send_message(
            f"{user.mention} の残高：**{balance} Royal**",
            ephemeral=True,
        )

        await log_admin_command(
            interaction,
            "指定残高確認",
            target_user=user,
            details=f"残高: {balance} Royal",
        )

    @tree.command(
        name="残高変更",
        description="ユーザーの残高を増減（管理者専用）",
    )
    @has_admin_permission("残高変更")
    async def modify_balance(
        interaction: discord.Interaction,
        action: Literal["増加", "減少"],
        user: discord.User,
        amount: int,
    ) -> None:
        if action == "増加":
            add_balance(user.id, amount)
        else:
            remove_balance(user.id, amount)

        balance = get_balance(user.id)
        await interaction.response.send_message(
            f"{user.mention} の残高を変更しました。",
            ephemeral=True,
        )

        log_channel = interaction.guild.get_channel(BALANCE_LOG_CHANNEL_ID)
        if isinstance(log_channel, discord.TextChannel):
            embed = discord.Embed(
                title="**残高変更ログ（個別）**",
                description=(
                    f"{interaction.user.mention} が {user.mention} の残高を "
                    f"**{action} {amount} Royal** しました。\n"
                    f"現在の残高：**{balance} Royal**"
                ),
                color=discord.Color.from_str("#696969"),
            )
            await log_channel.send(embed=embed)

        await log_admin_command(
            interaction,
            "残高変更",
            target_user=user,
            details=f"操作: {action} {amount} Royal\n現在の残高: {balance} Royal",
        )

    @tree.command(
        name="ロール残高変更",
        description="ロールメンバー全員の残高を増減（管理者専用）",
    )
    @has_admin_permission("ロール残高変更")
    async def modify_role_balance(
        interaction: discord.Interaction,
        action: Literal["増加", "減少"],
        role: discord.Role,
        amount: int,
    ) -> None:
        if not role.members:
            await interaction.response.send_message(
                "そのロールにはメンバーがいません。",
                ephemeral=True,
            )
            return

        member_count = 0
        for member in role.members:
            if member.bot:
                continue
            if action == "増加":
                add_balance(member.id, amount)
            else:
                remove_balance(member.id, amount)
            member_count += 1

        await interaction.response.send_message(
            f"{role.name} ロールの全メンバーの残高を変更しました。",
            ephemeral=True,
        )

        log_channel = interaction.guild.get_channel(BALANCE_LOG_CHANNEL_ID)
        if isinstance(log_channel, discord.TextChannel):
            embed = discord.Embed(
                title="**残高変更ログ（ロール）**",
                description=(
                    f"{interaction.user.mention} がロール **{role.name}** の全メンバーに対し、"
                    f"**{action} {amount} Royal** を実行しました。"
                ),
                color=discord.Color.from_str("#696969"),
            )
            await log_channel.send(embed=embed)

        await log_admin_command(
            interaction,
            "ロール残高変更",
            target_role=role,
            details=f"操作: {action} {amount} Royal\n対象メンバー数: {member_count}人",
        )

    @tree.command(
        name="残高一覧",
        description="サーバーメンバーの残高一覧を表示します（管理者専用）",
    )
    @has_admin_permission("残高一覧")
    async def list_balances(interaction: discord.Interaction) -> None:
        guild = interaction.guild
        if guild is None:
            await interaction.response.send_message(
                "ギルド情報が取得できません。",
                ephemeral=True,
            )
            return

        balances: list[tuple[str, int]] = []
        for member in guild.members:
            if member.bot:
                continue
            balances.append((member.display_name, get_balance(member.id)))

        balances.sort(key=lambda x: x[1], reverse=True)
        if not balances:
            await interaction.response.send_message(
                "残高が登録されているメンバーはいません。",
                ephemeral=True,
            )
            return

        await interaction.response.defer(ephemeral=True)

        header = "**サーバーメンバーの残高一覧**:\n"
        current = header
        for name, value in balances:
            line = f"{name}: {value} Royal\n"
            if len(current) + len(line) > 2000:
                await interaction.followup.send(current, ephemeral=True)
                current = line
            else:
                current += line

        if current.strip():
            await interaction.followup.send(current, ephemeral=True)

    @tree.command(
        name="指定ロール残高確認",
        description="指定したロールに属する全メンバーの残高を表示します。",
    )
    @has_admin_permission("指定ロール残高確認")
    async def list_role_balance(
        interaction: discord.Interaction,
        role: discord.Role,
    ) -> None:
        if interaction.guild is None:
            await interaction.response.send_message(
                "このコマンドはサーバー内でのみ使用できます。",
                ephemeral=True,
            )
            return

        role_members = [m for m in role.members if not m.bot]
        if not role_members:
            await interaction.response.send_message(
                "指定されたロールにメンバーがいません。",
                ephemeral=True,
            )
            return

        data: list[tuple[str, int]] = []
        for member in role_members:
            data.append((member.display_name, get_balance(member.id)))

        data.sort(key=lambda x: x[1], reverse=True)

        lines = [f"{name}: {balance} Royal" for name, balance in data]
        header = f"**指定ロール『{role.name}』のメンバー残高一覧**:\n"

        await interaction.response.defer(ephemeral=True)
        current = header
        for line in lines:
            if len(current) + len(line) + 1 > 2000:
                await interaction.followup.send(current, ephemeral=True)
                current = ""
            current += line + "\n"

        if current.strip():
            await interaction.followup.send(current, ephemeral=True)

