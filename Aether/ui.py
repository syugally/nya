from datetime import datetime, timedelta
import discord
import discord.ui as ui
from discord.ui import View, Button
from pytz import timezone
from database import add_channel, get_balance, remove_balance
from database import add_secret_subscription, add_twoshot_subscription
from database import add_balance

class HotelButtonView(View):
    def __init__(self, category_id):
        super().__init__(timeout=None)
        self.category_id = category_id
        
    def add_role_assignment_tracking(user_id: int, guild_id: int, role_id: int, expire_time):
        """
        ユーザーにロールを付与した情報を追跡する関数
        :param user_id: ユーザーのID
        :param guild_id: ギルド（サーバー）のID
        :param role_id: 割り当てたロールのID
        :param expire_time: 割り当ての有効期限
        """
        print(f"ロール追跡: user_id={user_id}, guild_id={guild_id}, role_id={role_id}, expire_time={expire_time}")
        
    async def log_action(self, guild: discord.Guild, user: discord.Member, plan_name: str, cost: int, balance: int):
        
        log_channel_id = 1483450969562808370
        log_channel = guild.get_channel(log_channel_id)
        if log_channel and isinstance(log_channel, discord.TextChannel):
            embed = discord.Embed(
                description=(
                    f"**ホテル利用ログ**\n"
                    f"ユーザー: {user.mention}\n"
                    f"プラン: **{plan_name}**\n"
                    f"コスト: **{cost} JOG**\n"
                    f"残高: **{balance} JOG**"
                ),
                color=discord.Color.blue()
            )
            await log_channel.send(embed=embed)

    @discord.ui.button(label="ツーショ", style=discord.ButtonStyle.gray, custom_id="twoshot_button")
    async def two_person_call_button(self, interaction: discord.Interaction, button: Button):
        cost = 0
        plan_name = "ツーショ"
        free_role_id = 1355600795642626228

        user = interaction.user
        if any(role.id == free_role_id for role in user.roles):
            cost = 0


        await self.create_channel_with_cost(interaction, cost, plan_name)

    @discord.ui.button(label="シークレット", style=discord.ButtonStyle.gray, custom_id="secret_button")
    async def secret_button(self, interaction: discord.Interaction, button: Button):
        cost = 0
        from database import has_active_secret_subscription

        user = interaction.user
        if has_active_secret_subscription(user.id):
            cost = 0

        await self.create_channel_with_cost(interaction, cost, "シークレット", secret=True)

    @discord.ui.button(label="フリーダム", style=discord.ButtonStyle.gray, custom_id="freedom_button")
    async def freedom_button(self, interaction: discord.Interaction, button: Button):
        cost = 0
        await self.create_channel_with_cost(interaction, cost, "フリーダム")
    async def create_channel_with_cost(self, interaction: discord.Interaction, cost: int, plan_name: str, secret: bool = False):
        user = interaction.user
        current_balance = get_balance(user.id)
        print(f"[DEBUG] 現在の残高: {current_balance}, コスト: {cost}")

        if cost > 0:
            print(f"[DEBUG] 残高から {cost} 減額を実行")
            remove_balance(user.id, cost)
        else:
            print(f"[DEBUG] コストが0なので残高変更はスキップ")

        new_balance = get_balance(user.id)
        print(f"[DEBUG] 支払後の残高: {new_balance}")

        if new_balance < 0:
            print(f"[DEBUG] new_balance < 0 → handle_negative_balance を呼び出します")
            await self.handle_negative_balance(interaction, user, new_balance)
        else:
            print(f"[DEBUG] new_balance >= 0 → 負債処理スキップ")

        await self.create_voice_channel(interaction, plan_name, cost, new_balance, secret)


    async def handle_negative_balance(self, interaction: discord.Interaction, user: discord.Member, balance: int):
        negative_role_id = 1355604156710125830
        debt_log_channel_id = 1483450969562808370

        guild = interaction.guild or user.guild
        print(f"[DEBUG] Guild: {guild}, User: {user}, Balance: {balance}")

        debt_role = guild.get_role(negative_role_id)
        if not debt_role:
            print(f"[ERROR] 負債ロール（ID: {negative_role_id}）が見つかりませんでした。")
        elif debt_role in user.roles:
            print(f"[INFO] {user.name} はすでに負債ロールを持っています。")
        else:
            await user.add_roles(debt_role)
            print(f"[LOG] {user.name} に負債ロールを付与しました。")

        debt_log_channel = guild.get_channel(debt_log_channel_id)
        if not debt_log_channel:
            print(f"[ERROR] 負債ログチャンネル（ID: {debt_log_channel_id}）が見つかりませんでした。")
        elif not isinstance(debt_log_channel, discord.TextChannel):
            print(f"[ERROR] チャンネルID {debt_log_channel_id} はテキストチャンネルではありません。")
        else:
            embed = discord.Embed(
                description=f"**負債発生通知**\nユーザー: {user.mention}\n現在の残高: **{balance} JOG**",
                color=discord.Color.red()
            )
            print(f"[LOG] Embed送信準備中: {embed.to_dict()}")
            await debt_log_channel.send(embed=embed)
            print(f"[LOG] 負債ログを送信しました。")

    async def ensure_negative_balance_check(self, interaction: discord.Interaction, user: discord.Member, balance: int):
        if balance < 0:
            await self.handle_negative_balance(interaction, user, balance)

    async def create_voice_channel(self, interaction: discord.Interaction, plan_name: str, cost: int, balance: int, secret: bool = False):
        guild = interaction.guild
        if not guild:
            await interaction.response.send_message("サーバーが見つかりませんでした。", ephemeral=True)
            return

        category = guild.get_channel(self.category_id)
        if not category or not isinstance(category, discord.CategoryChannel):
            await interaction.response.send_message("指定されたカテゴリが見つかりませんでした。", ephemeral=True)
            return

        channel_name = f"{plan_name}-{interaction.user.display_name}"
        user_limit = 2 if plan_name in ["ツーショ", "シークレット"] else None

        try:
            voice_channel = await category.create_voice_channel(name=channel_name, user_limit=user_limit)

            if secret:
                await voice_channel.set_permissions(interaction.guild.default_role, view_channel=False)

            if plan_name == "ツーショ":
                await voice_channel.set_permissions(interaction.user, manage_channels=True, connect=True, view_channel=True)
            elif plan_name in ["シークレット", "フリーダム"]:
                await voice_channel.set_permissions(interaction.user, manage_channels=True, manage_permissions=True, connect=True, view_channel=True)

            created_at = datetime.now()
            add_channel(voice_channel.id, guild.id, created_at)

            await interaction.response.send_message(
                f"{voice_channel.mention} を作成しました（{plan_name}）。\n"
                f"残高: **{balance} JOG**",
                ephemeral=True
            )

            await self.log_action(guild, interaction.user, plan_name, cost, balance)

        except Exception as e:
            await interaction.response.send_message(f"通話作成中にエラーが発生しました: {e}", ephemeral=True)

class PlayPaymentView(View):
    """遊戯支払い用のビューは削除済み（銀行・ホテル以外の機能を無効化）"""

    def __init__(self, *args, **kwargs):  # 消すとバグる
        super().__init__(timeout=None)

class HotelSubscriptionView(View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="購入", style=discord.ButtonStyle.gray, custom_id="hotel_sub_purchase")
    async def purchase_subscription(self, interaction: discord.Interaction, button: Button):
        from database import get_balance, remove_balance, add_secret_subscription

        user = interaction.user
        cost = 300000

        remove_balance(user.id, cost)
        new_balance = get_balance(user.id)
        add_secret_subscription(user.id)

        if new_balance < 0:
            handler = HotelButtonView(category_id=0)
            await handler.handle_negative_balance(interaction, user, new_balance)

        await interaction.response.send_message(
            "ホテルを購入しました。30日間シークレット通話が使い放題です。",
            ephemeral=True
        )
            
class TwoShotSubscriptionView(View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="購入", style=discord.ButtonStyle.green, custom_id="twoshot_sub_purchase")
    async def purchase_twoshot_subscription(self, interaction: discord.Interaction, button: Button):
        """
        Handles the purchase of a TwoShot subscription.
        Deducts the cost from the user's balance and activates the subscription.
        """
        from database import add_twoshot_subscription
        
        user = interaction.user
        cost = 150000 
        balance = get_balance(user.id)

        if balance < cost:
            await interaction.response.send_message("残高が不足しています。サブスクリプションを購入できません。", ephemeral=True)
            return

        remove_balance(user.id, cost)

        add_twoshot_subscription(user.id)

        new_balance = get_balance(user.id)

        await interaction.response.send_message(
            f"ツーショサブスクリプションを購入しました！\n"
            f"30日間ツーショ通話が使い放題です。\n"
            f"現在の残高: **{new_balance} JOG**",
            ephemeral=True
        )



class BankMenuView(ui.View):
    def __init__(self):
        super().__init__(timeout=None)
    
    @ui.button(label="送金", style=discord. ButtonStyle.green, custom_id="bank_transfer")
    async def transfer_button(self, interaction: discord. Interaction, button: ui.Button):
        # ユーザー選択ビュー表示
        view = TransferSelectUserView(interaction.user)
        
        embed = discord.Embed(
            title="送金",
            description="送金先のユーザーを下のメニューから選択してください",
            color=discord. Color.green()
        )
        
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

    @ui.button(label="残高確認", style=discord. ButtonStyle.primary, custom_id="bank_check_balance")
    async def check_balance_button(self, interaction: discord. Interaction, button: ui.Button):
        balance = get_balance(interaction.user.id)
        
        embed = discord.Embed(
            title="残高確認",
            description=f"あなたの現在の残高",
            color=discord.Color. green()
        )
        embed.add_field(name="残高", value=f"**{balance:,} JOG**", inline=False)
        
        await interaction.response.send_message(embed=embed, ephemeral=True)
    



class TransferSelectUserView(ui.View):
    def __init__(self, sender):
        super().__init__(timeout=180)
        self.sender = sender
        self.add_item(UserSelectMenu(sender))


class UserSelectMenu(ui.UserSelect):
    def __init__(self, sender):
        super().__init__(
            placeholder="送金先のユーザーを選択してください",
            min_values=1,
            max_values=1
        )
        self.sender = sender
    
    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.sender.id:
            await interaction.response.send_message("このメニューは送金を開始した人のみ使用できます。", ephemeral=True)
            return
        
        selected_user = self.values[0]
        if selected_user.id == self.sender.id:
            await interaction.response.send_message("❌ 自分自身には送金できません。", ephemeral=True)
            return
        
        if selected_user.bot:
            await interaction.response. send_message("❌ ボットには送金できません。", ephemeral=True)
            return
        
        modal = TransferModal(self.sender, selected_user)
        await interaction.response.send_modal(modal)



class TransferModal(ui. Modal):
    def __init__(self, sender, recipient):
        super().__init__(title=f"{recipient.display_name} に送金")
        self.sender = sender
        self.recipient = recipient
        
        self.amount = ui.TextInput(
            label="送金額",
            placeholder="送金する金額を入力してください",
            required=True,
            max_length=10
        )
        self.add_item(self.amount)
        
        self.note = ui.TextInput(
            label="備考（任意）",
            placeholder="メモや備考を入力してください",
            required=False,
            style=discord.TextStyle.paragraph,
            max_length=200
        )
        self.add_item(self.note)
    
    async def on_submit(self, interaction: discord. Interaction):
        try:
            transfer_amount = int(self.amount.value. strip())
        except ValueError:
            await interaction. response.send_message(
                "❌ 送金額が正しくありません。数字で入力してください。",
                ephemeral=True
            )
            return
        
        if transfer_amount <= 0:
            await interaction.response.send_message("❌ 送金額は1以上にしてください。", ephemeral=True)
            return
        
        sender_balance = get_balance(self.sender.id)
        if sender_balance < transfer_amount: 
            await interaction.response.send_message(
                f"❌ 残高が足りません。\n現在の残高: **{sender_balance:,} JOG**",
                ephemeral=True
            )
            return
        
        remove_balance(self.sender.id, transfer_amount)
        add_balance(self.recipient.id, transfer_amount)
        
        new_sender_balance = get_balance(self.sender.id)
        recipient_balance = get_balance(self.recipient.id)
        
        embed = discord.Embed(
            title="✅ 送金完了",
            color=discord.Color.green()
        )
        embed.add_field(name="送金先", value=self.recipient.mention, inline=True)
        embed.add_field(name="送金額", value=f"**{transfer_amount:,} JOG**", inline=True)
        embed.add_field(name="残高", value=f"**{new_sender_balance:,} JOG**", inline=False)
        
        if self.note.value:
            embed.add_field(name="備考", value=self.note.value, inline=False)
        
        await interaction.response.send_message(embed=embed, ephemeral=True)
        

        target_user_id = 1373300473242849280
        special_log_channel_id = 1483450969562808370
        default_log_channel_id = 1483450969562808370
        log_channel_id = special_log_channel_id if self.recipient.id == target_user_id else default_log_channel_id
        log_channel = interaction.guild.get_channel(log_channel_id)
        
        if log_channel:  
            log_embed = discord.Embed(
                title="**送金ログ**",
                description=f"{self. sender.mention} が {self. recipient.mention} に **{transfer_amount:,} JOG** を送金しました。",
                color=discord.Color. from_str("#202020")
            )
            if self.note.value:
                log_embed.add_field(name="備考", value=self.note. value, inline=False)
            await log_channel.send(embed=log_embed)
        
        try: 
            sender_dm = (
                f"あなたは {self.recipient.mention} に **{transfer_amount:,} JOG** を送金しました。\n"
                f"現在の残高: **{new_sender_balance:,} JOG**"
            )
            if self.note. value:
                sender_dm += f"\n備考: {self.note.value}"
            await self.sender.send(sender_dm)
        except discord. Forbidden:
            print(f"送金者 {self. sender} にDMを送信できませんでした。")
        
        try:  
            recipient_dm = (
                f"{self.sender. mention} から **{transfer_amount:,} JOG** が送金されました。\n"
                f"現在の残高: **{recipient_balance: ,} JOG**"
            )
            if self.note.value:
                recipient_dm += f"\n備考: {self.note.value}"
            await self.recipient.send(recipient_dm)
        except discord. Forbidden:
            print(f"受取者 {self. recipient} にDMを送信できませんでした。")



    class ExpenseTransferSelectUserView(discord.ui.View):
        def __init__(self, sender):
            super().__init__(timeout=180)
            self.sender = sender
            self.add_item(ExpenseUserSelectMenu(sender))


    class ExpenseUserSelectMenu(discord.ui.UserSelect):
        def __init__(self, sender):
            super().__init__(
                placeholder="送金先のユーザーを選択してください",
                min_values=1,
                max_values=1
            )
            self.sender = sender
    
        async def callback(self, interaction: discord.Interaction):
            if interaction.user.id != self.sender.id:
                await interaction. response.send_message("このメニューは送金を開始した人のみ使用できます。", ephemeral=True)
                return
        
            selected_user = self.values[0]
        
            if selected_user. id == self.sender.id:
                await interaction.response.send_message("❌ 自分自身には送金できません。", ephemeral=True)
                return
        

        
            modal = ExpenseTransferModal(self.sender, selected_user)
            await interaction.response.send_modal(modal)

    class ExpenseTransferModal(discord.ui.Modal):
        def __init__(self, sender, recipient):
            super().__init__(title=f" {recipient.display_name} に経費から送金")
            self.sender = sender
            self. recipient = recipient
        
            self.amount = discord.ui.TextInput(
                label="送金額",
                placeholder="送金する金額を入力してください",
                required=True,
                max_length=10
            )
            self.add_item(self.amount)
        
            self.note = discord.ui. TextInput(
                label="備考（任意）",
                placeholder="メモや備考を入力してください",
                required=False,
                style=discord.TextStyle.paragraph,
                max_length=200
            )
            self.add_item(self.note)
    
        async def on_submit(self, interaction: discord.Interaction):
            from database import remove_expense, get_expense_balance, add_balance, get_balance
        
            try:
                transfer_amount = int(self.amount.value.strip())
            except ValueError:
                await interaction.response.send_message(
                    "❌ 送金額が正しくありません。数字で入力してください。",
                    ephemeral=True
                )
                return
        
            if transfer_amount <= 0:
                await interaction.response.send_message("❌ 送金額は1以上にしてください。", ephemeral=True)
                return
        
            expense_balance = get_expense_balance(self.sender.id)
            if expense_balance < transfer_amount:
                await interaction.response.send_message(
                    f"❌ 経費残高が足りません。\n現在の経費残高:  **{expense_balance: ,} JOG**",
                    ephemeral=True
                )
                return
        
            remove_expense(self.sender.id, transfer_amount, f"送金:  {self.recipient.display_name}" + (f" - {self.note.value}" if self.note. value else ""))
            add_balance(self.recipient.id, transfer_amount)
        
            new_expense_balance = get_expense_balance(self.sender.id)
            recipient_balance = get_balance(self.recipient.id)
        
            # 送金者への通知
            embed = discord. Embed(
                title=" 経費から送金完了",
                color=discord.Color.green()
            )
            embed.add_field(name="送金先", value=self.recipient.mention, inline=True)
            embed.add_field(name="送金額", value=f"**{transfer_amount:,} JOG**", inline=True)
            embed.add_field(name="経費残高", value=f"**{new_expense_balance: ,} JOG**", inline=False)
        
            if self.note.value:
                embed.add_field(name="備考", value=self.note.value, inline=False)
        
            await interaction. response.send_message(embed=embed, ephemeral=True)
        
            target_user_id = 1373300473242849280
            special_log_channel_id = 1483450969562808370
            default_log_channel_id = 1483450969562808370
            log_channel_id = special_log_channel_id if self.recipient.id == target_user_id else default_log_channel_id
            log_channel = interaction.guild.get_channel(log_channel_id)
        
            if log_channel:
                log_embed = discord.Embed(
                    title="**経費送金ログ**",
                    description=f"{self.sender.mention} が経費から {self.recipient.mention} に **{transfer_amount:,} JOG** を送金しました。",
                    color=discord.Color.from_str("#FFD700")
                )
                if self.note.value:
                    log_embed.add_field(name="備考", value=self.note.value, inline=False)
                await log_channel.send(embed=log_embed)
        
            try:
                sender_dm = (
                    f"経費から {self.recipient.mention} に **{transfer_amount:,} JOG** を送金しました。\n"
                    f"現在の経費残高: **{new_expense_balance:,} JOG**"
                )
                if self.note.value:
                    sender_dm += f"\n備考: {self.note.value}"
                await self.sender.send(sender_dm)
            except discord.Forbidden:
                print(f"送金者 {self.sender} にDMを送信できませんでした。")
        
            try: 
                recipient_dm = (
                    f"{self.sender.mention} から **{transfer_amount:,} JOG** が送金されました（経費）。\n"
                    f"現在の残高: **{recipient_balance:,} JOG**"
                )
                if self.note.value:
                    recipient_dm += f"\n備考: {self.note.value}"
                await self.recipient. send(recipient_dm)
            except discord.Forbidden:
                print(f"受取者 {self.recipient} にDMを送信できませんでした。")


    class ExpenseUseModal(discord. ui.Modal):
        def __init__(self, manager):
            super().__init__(title=" 経費使用")
            self.manager = manager
        
            self.amount = discord. ui.TextInput(
                label="使用額",
                placeholder="使用する経費の金額を入力してください",
                required=True,
                max_length=10
            )
            self.add_item(self.amount)
        
            self.note = discord.ui. TextInput(
                label="用途（任意）",
                placeholder="使用用途を入力してください",
                required=False,
                style=discord. TextStyle.paragraph,
                max_length=200
            )
            self.add_item(self.note)
    
        async def on_submit(self, interaction: discord.Interaction):
            from database import remove_expense, get_expense_balance, add_balance, get_balance
        
            try:
                amount = int(self.amount.value.strip())
            except ValueError:
                await interaction.response.send_message("❌ 金額が正しくありません。数字で入力してください。", ephemeral=True)
                return
        
            if amount <= 0:
                await interaction.response.send_message("❌ 金額は1以上にしてください。", ephemeral=True)
                return
        
            current_expense_balance = get_expense_balance(self. manager.id)
            if current_expense_balance < amount: 
                await interaction.response.send_message(
                    f"❌ 経費残高が足りません。\n現在の経費残高:  **{current_expense_balance: ,} JOG**",
                    ephemeral=True
                )
                return
        
            remove_expense(self.manager.id, amount, self.note.value)
            new_expense_balance = get_expense_balance(self.manager.id)
        
            # 通常残高に追加
            add_balance(self.manager.id, amount)
            new_balance = get_balance(self.manager.id)
        
            embed = discord.Embed(
                title="✅ 経費使用完了",
                description="経費から通常残高に移動しました",
                color=discord.Color.green()
            )
            embed.add_field(name="使用額", value=f"**{amount:,} JOG**", inline=False)
            embed.add_field(name="経費残高", value=f"**{new_expense_balance:,} JOG**", inline=True)
            embed.add_field(name="通常残高", value=f"**{new_balance:,} JOG**", inline=True)
        
            if self.note.value:
                embed.add_field(name="用途", value=self.note.value, inline=False)




class ExpenseMainView(discord.ui.View):
    """経費メニューは無効化されています（銀行・ホテル機能のみ運用）。"""

    def __init__(self):
        super().__init__(timeout=None)


# ============================================
# 経費から送金:  ユーザー選択ビュー
# ============================================

class ExpenseTransferSelectUserView(discord.ui.View):
    def __init__(self, sender):
        super().__init__(timeout=180)
        self.sender = sender
        self. add_item(ExpenseUserSelectMenu(sender))


class ExpenseUserSelectMenu(discord.ui. UserSelect):
    def __init__(self, sender):
        super().__init__(
            placeholder="送金先のユーザーを選択してください",
            min_values=1,
            max_values=1
        )
        self.sender = sender
    
    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.sender.id:
            await interaction.response. send_message("このメニューは送金を開始した人のみ使用できます。", ephemeral=True)
            return
        
        selected_user = self.values[0]
        
        # 自分自身への送金を防止
        if selected_user. id == self.sender.id:
            await interaction.response.send_message("❌ 自分自身には送金できません。", ephemeral=True)
            return
        
        
        # 金額入力モーダルを表示
        modal = ExpenseTransferModal(self.sender, selected_user)
        await interaction.response.send_modal(modal)


# ============================================
# 経費から送金モーダル
# ============================================

class ExpenseTransferModal(discord.ui.Modal):
    def __init__(self, sender, recipient):
        super().__init__(title=f"💸 {recipient.display_name} に経費から送金")
        self.sender = sender
        self.recipient = recipient
        
        self.amount = discord.ui.TextInput(
            label="送金額",
            placeholder="送金する金額を入力してください",
            required=True,
            max_length=10
        )
        self.add_item(self.amount)
        
        self.note = discord.ui.TextInput(
            label="備考（任意）",
            placeholder="メモや備考を入力してください",
            required=False,
            style=discord.TextStyle.paragraph,
            max_length=200
        )
        self.add_item(self.note)
    
    async def on_submit(self, interaction: discord.Interaction):
        from database import remove_expense, get_expense_balance, add_balance, get_balance
        
        try:
            transfer_amount = int(self.amount.value. strip())
        except ValueError:
            await interaction. response.send_message(
                "❌ 送金額が正しくありません。数字で入力してください。",
                ephemeral=True
            )
            return
        
        # 送金額のバリデーション
        if transfer_amount <= 0:
            await interaction.response.send_message("❌ 送金額は1以上にしてください。", ephemeral=True)
            return
        
        # 経費残高確認
        expense_balance = get_expense_balance(self.sender.id)
        if expense_balance < transfer_amount: 
            await interaction.response.send_message(
                f"❌ 経費残高が足りません。\n現在の経費残高: **{expense_balance:,} JOG**",
                ephemeral=True
            )
            return
        
        # 経費から送金実行
        remove_expense(self.sender.id, transfer_amount, f"送金:  {self.recipient.display_name}" + (f" - {self.note.value}" if self.note.value else ""))
        add_balance(self.recipient.id, transfer_amount)
        
        new_expense_balance = get_expense_balance(self.sender.id)
        recipient_balance = get_balance(self.recipient.id)
        
        # 送金者への通知
        embed = discord. Embed(
            title=" 経費から送金完了",
            color=discord.Color.green()
        )
        embed.add_field(name="送金先", value=self.recipient.mention, inline=True)
        embed.add_field(name="送金額", value=f"**{transfer_amount:,} JOG**", inline=True)
        embed.add_field(name="経費残高", value=f"**{new_expense_balance:,} JOG**", inline=False)
        
        if self. note.value:
            embed. add_field(name="備考", value=self.note.value, inline=False)
        
        await interaction.response.send_message(embed=embed, ephemeral=True)
        
        # ログチャンネルに記録
        target_user_id = 1373300473242849280
        special_log_channel_id = 1450059846316593284
        default_log_channel_id = 1450059846316593284
        log_channel_id = special_log_channel_id if self.recipient.id == target_user_id else default_log_channel_id
        log_channel = interaction.guild.get_channel(log_channel_id)
        
        if log_channel:
            log_embed = discord.Embed(
                title="**経費送金ログ**",
                description=f"{self.sender.mention} が経費から {self.recipient.mention} に **{transfer_amount:,} JOG** を送金しました。",
                color=discord.Color.from_str("#FFD700")
            )
            if self.note.value:
                log_embed.add_field(name="備考", value=self.note.value, inline=False)
            await log_channel.send(embed=log_embed)
        
        # 送金者へのDM
        try:
            sender_dm = (
                f"経費から {self.recipient.mention} に **{transfer_amount:,} JOG** を送金しました。\n"
                f"現在の経費残高: **{new_expense_balance:,} JOG**"
            )
            if self.note.value:
                sender_dm += f"\n備考: {self.note.value}"
            await self.sender.send(sender_dm)
        except discord.Forbidden:
            print(f"送金者 {self.sender} にDMを送信できませんでした。")
        
        # 受取者へのDM
        try:
            recipient_dm = (
                f"{self.sender.mention} から **{transfer_amount:,} JOG** が送金されました（経費）。\n"
                f"現在の残高: **{recipient_balance: ,} JOG**"
            )
            if self.note.value:
                recipient_dm += f"\n備考: {self.note.value}"
            await self.recipient.send(recipient_dm)
        except discord. Forbidden:
            print(f"受取者 {self. recipient} にDMを送信できませんでした。")




class ExpenseUseModal(discord.ui. Modal):
    def __init__(self, manager):
        super().__init__(title=" 経費使用")
        self.manager = manager
        
        self.amount = discord.ui. TextInput(
            label="使用額",
            placeholder="使用する経費の金額を入力してください",
            required=True,
            max_length=10
        )
        self.add_item(self.amount)
        
        self.note = discord.ui. TextInput(
            label="用途（任意）",
            placeholder="使用用途を入力してください",
            required=False,
            style=discord.TextStyle.paragraph,
            max_length=200
        )
        self.add_item(self.note)
    
    async def on_submit(self, interaction: discord.Interaction):
        from database import remove_expense, get_expense_balance, add_balance, get_balance
        
        try:
            amount = int(self.amount.value.strip())
        except ValueError:
            await interaction.response.send_message("❌ 金額が正しくありません。数字で入力してください。", ephemeral=True)
            return
        
        if amount <= 0:
            await interaction.response.send_message("❌ 金額は1以上にしてください。", ephemeral=True)
            return
        
        # 経費残高確認
        current_expense_balance = get_expense_balance(self.manager.id)
        if current_expense_balance < amount:
            await interaction.response.send_message(
                f"❌ 経費残高が足りません。\n現在の経費残高: **{current_expense_balance:,} JOG**",
                ephemeral=True
            )
            return
        
        # 経費を使用（減算）
        remove_expense(self.manager.id, amount, self.note.value)
        new_expense_balance = get_expense_balance(self.manager.id)
        
        # 通常残高に追加
        add_balance(self.manager.id, amount)
        new_balance = get_balance(self.manager.id)
        
        embed = discord.Embed(
            title="✅ 経費使用完了",
            description="経費から通常残高に移動しました",
            color=discord.Color.green()
        )
        embed.add_field(name="使用額", value=f"**{amount:,} JOG**", inline=False)
        embed.add_field(name="経費残高", value=f"**{new_expense_balance: ,} JOG**", inline=True)
        embed.add_field(name="通常残高", value=f"**{new_balance:,} JOG**", inline=True)
        
        if self.note.value:
            embed.add_field(name="用途", value=self.note.value, inline=False)
        
        await interaction. response.send_message(embed=embed, ephemeral=True)        