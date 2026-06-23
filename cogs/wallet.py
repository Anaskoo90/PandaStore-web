import discord
from discord.ext import commands
from discord import app_commands
import aiosqlite

DB_PATH = "data/pandastore.db"
ORANGE = 0xe8620a
GOLD = 0xc9922a
GREEN = 0x2ecc71
RED = 0xe74c3c


def sep():
    return "─" * 30


def is_admin():
    async def predicate(interaction: discord.Interaction):
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT admin_role_id FROM guild_config WHERE guild_id=?", (str(interaction.guild_id),)) as cur:
                row = await cur.fetchone()
        if row and row[0]:
            role = interaction.guild.get_role(int(row[0]))
            if role and role in interaction.user.roles:
                return True
        return interaction.user.guild_permissions.administrator
    return app_commands.check(predicate)


class Wallet(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    wallet_group = app_commands.Group(name="wallet", description="Wallet management commands")

    @wallet_group.command(name="balance", description="Check your wallet balance")
    async def wallet_balance(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT balance, total_spent, total_orders FROM users WHERE discord_id=?", (str(interaction.user.id),)) as cur:
                user = await cur.fetchone()

        if not user:
            await interaction.followup.send("❌ Not registered. Use `/register` first.", ephemeral=True)
            return

        embed = discord.Embed(
            title="💰 Your Wallet",
            description=sep(),
            color=GOLD
        )
        embed.add_field(name="Balance", value=f"**${user[0]:.2f}**", inline=True)
        embed.add_field(name="Total Spent", value=f"${user[1]:.2f}", inline=True)
        embed.add_field(name="Total Orders", value=str(user[2]), inline=True)
        embed.set_footer(text="PandaStore • ARC Raiders Marketplace")
        await interaction.followup.send(embed=embed, ephemeral=True)

    @wallet_group.command(name="add", description="[Admin] Add funds to a user's wallet")
    @app_commands.describe(user="Target user", amount="Amount to add")
    @is_admin()
    async def wallet_add(self, interaction: discord.Interaction, user: discord.Member, amount: float):
        await interaction.response.defer(ephemeral=True)
        if amount <= 0:
            await interaction.followup.send("❌ Amount must be positive.", ephemeral=True)
            return
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT id FROM users WHERE discord_id=?", (str(user.id),)) as cur:
                exists = await cur.fetchone()
            if not exists:
                await interaction.followup.send("❌ User not registered.", ephemeral=True)
                return
            await db.execute("UPDATE users SET balance=balance+? WHERE discord_id=?", (amount, str(user.id)))
            await db.execute(
                "INSERT INTO wallet_transactions (discord_id, amount, type, description) VALUES (?,?,?,?)",
                (str(user.id), amount, "deposit", f"Manual deposit by {interaction.user}")
            )
            await db.commit()

        embed = discord.Embed(
            title="💰 Funds Added",
            description=f"» Added **${amount:.2f}** to {user.mention}\n{sep()}",
            color=GREEN
        )
        await interaction.followup.send(embed=embed, ephemeral=True)

        try:
            dm_embed = discord.Embed(
                title="💰 Funds Added to Your Wallet",
                description=f"» **${amount:.2f}** has been added to your PandaStore wallet.\n{sep()}",
                color=GREEN
            )
            await user.send(embed=dm_embed)
        except discord.Forbidden:
            pass

    @wallet_group.command(name="remove", description="[Admin] Remove funds from a user's wallet")
    @app_commands.describe(user="Target user", amount="Amount to remove")
    @is_admin()
    async def wallet_remove(self, interaction: discord.Interaction, user: discord.Member, amount: float):
        await interaction.response.defer(ephemeral=True)
        if amount <= 0:
            await interaction.followup.send("❌ Amount must be positive.", ephemeral=True)
            return
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT balance FROM users WHERE discord_id=?", (str(user.id),)) as cur:
                row = await cur.fetchone()
            if not row or row[0] < amount:
                await interaction.followup.send("❌ Insufficient balance.", ephemeral=True)
                return
            await db.execute("UPDATE users SET balance=balance-? WHERE discord_id=?", (amount, str(user.id)))
            await db.execute(
                "INSERT INTO wallet_transactions (discord_id, amount, type, description) VALUES (?,?,?,?)",
                (str(user.id), -amount, "deduction", f"Manual deduction by {interaction.user}")
            )
            await db.commit()

        embed = discord.Embed(
            title="💸 Funds Removed",
            description=f"» Removed **${amount:.2f}** from {user.mention}\n{sep()}",
            color=RED
        )
        await interaction.followup.send(embed=embed, ephemeral=True)

    @wallet_group.command(name="history", description="View your wallet transaction history")
    async def wallet_history(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT amount, type, description, created_at FROM wallet_transactions WHERE discord_id=? ORDER BY created_at DESC LIMIT 15",
                (str(interaction.user.id),)
            ) as cur:
                txns = await cur.fetchall()

        if not txns:
            await interaction.followup.send("📭 No transactions yet.", ephemeral=True)
            return

        lines = []
        for t in txns:
            sign = "+" if t[0] > 0 else ""
            lines.append(f"» {sign}${t[0]:.2f} — {t[1].capitalize()} — {t[2][:40]}")

        embed = discord.Embed(
            title="📋 Transaction History",
            description=sep() + "\n" + "\n".join(lines) + "\n" + sep(),
            color=GOLD
        )
        embed.set_footer(text="PandaStore • Showing last 15 transactions")
        await interaction.followup.send(embed=embed, ephemeral=True)

    @wallet_group.command(name="transfer", description="Transfer funds to another user")
    @app_commands.describe(user="Recipient", amount="Amount to transfer")
    async def wallet_transfer(self, interaction: discord.Interaction, user: discord.Member, amount: float):
        await interaction.response.defer(ephemeral=True)
        if user.id == interaction.user.id:
            await interaction.followup.send("❌ Cannot transfer to yourself.", ephemeral=True)
            return
        if amount <= 0:
            await interaction.followup.send("❌ Amount must be positive.", ephemeral=True)
            return

        sender_id = str(interaction.user.id)
        receiver_id = str(user.id)

        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT balance FROM users WHERE discord_id=?", (sender_id,)) as cur:
                sender = await cur.fetchone()
            if not sender or sender[0] < amount:
                await interaction.followup.send("❌ Insufficient balance.", ephemeral=True)
                return
            async with db.execute("SELECT id FROM users WHERE discord_id=?", (receiver_id,)) as cur:
                receiver = await cur.fetchone()
            if not receiver:
                await interaction.followup.send("❌ Recipient is not registered.", ephemeral=True)
                return

            await db.execute("UPDATE users SET balance=balance-? WHERE discord_id=?", (amount, sender_id))
            await db.execute("UPDATE users SET balance=balance+? WHERE discord_id=?", (amount, receiver_id))
            await db.execute(
                "INSERT INTO wallet_transactions (discord_id, amount, type, description) VALUES (?,?,?,?)",
                (sender_id, -amount, "transfer_out", f"Transfer to {user}")
            )
            await db.execute(
                "INSERT INTO wallet_transactions (discord_id, amount, type, description) VALUES (?,?,?,?)",
                (receiver_id, amount, "transfer_in", f"Transfer from {interaction.user}")
            )
            await db.commit()

        embed = discord.Embed(
            title="💸 Transfer Complete",
            description=f"» Sent **${amount:.2f}** to {user.mention}\n{sep()}",
            color=GREEN
        )
        await interaction.followup.send(embed=embed, ephemeral=True)


async def setup(bot):
    await bot.add_cog(Wallet(bot))
