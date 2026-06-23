import discord
from discord.ext import commands
from discord import app_commands
import aiosqlite
import random
import string
from datetime import datetime

DB_PATH = "data/pandastore.db"
ORANGE = 0xe8620a
GOLD = 0xc9922a
GREEN = 0x2ecc71
RED = 0xe74c3c
PURPLE = 0x7c3aed


def sep():
    return "─" * 30


class RegisterView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="📝 Register", style=discord.ButtonStyle.primary, custom_id="register_btn")
    async def register_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = RegisterModal()
        await interaction.response.send_modal(modal)


class RegisterModal(discord.ui.Modal, title="Register for PandaStore"):
    username = discord.ui.TextInput(label="Preferred Username", placeholder="Your display name in the store", max_length=32)

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        discord_id = str(interaction.user.id)

        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT id FROM users WHERE discord_id=?", (discord_id,)) as cur:
                existing = await cur.fetchone()
            if existing:
                await interaction.followup.send("❌ You are already registered.", ephemeral=True)
                return

            await db.execute(
                "INSERT INTO users (discord_id, username) VALUES (?,?)",
                (discord_id, self.username.value)
            )
            await db.execute(
                "INSERT OR IGNORE INTO verification (discord_id, verified) VALUES (?,0)",
                (discord_id,)
            )
            await db.commit()

            async with db.execute("SELECT customer_role_id, verified_role_id FROM guild_config WHERE guild_id=?", (str(interaction.guild_id),)) as cur:
                cfg = await cur.fetchone()

        if cfg and cfg[0]:
            role = interaction.guild.get_role(int(cfg[0]))
            if role:
                try:
                    await interaction.user.add_roles(role)
                except discord.Forbidden:
                    pass

        embed = discord.Embed(
            title="✅ Registration Complete",
            description=f"» Welcome, **{self.username.value}**!\n» You can now shop at PandaStore.\n{sep()}",
            color=GREEN
        )
        embed.add_field(name="Starting Balance", value="$0.00", inline=True)
        embed.add_field(name="Status", value="Active", inline=True)
        embed.set_footer(text="PandaStore • ARC Raiders Marketplace")
        await interaction.followup.send(embed=embed, ephemeral=True)


class Verification(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        bot.add_view(RegisterView())

    @app_commands.command(name="register", description="Register to use PandaStore")
    async def register(self, interaction: discord.Interaction):
        discord_id = str(interaction.user.id)
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT id FROM users WHERE discord_id=?", (discord_id,)) as cur:
                existing = await cur.fetchone()
        if existing:
            await interaction.response.send_message("❌ You are already registered.", ephemeral=True)
            return
        modal = RegisterModal()
        await interaction.response.send_modal(modal)

    @app_commands.command(name="profile", description="View your PandaStore profile")
    async def profile(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        discord_id = str(interaction.user.id)
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT username, balance, total_spent, total_orders, reputation, registered_at FROM users WHERE discord_id=?",
                (discord_id,)
            ) as cur:
                user = await cur.fetchone()

        if not user:
            await interaction.followup.send("❌ Not registered. Use `/register` to get started.", ephemeral=True)
            return

        embed = discord.Embed(
            title=f"👤 {user[0]}",
            description=sep(),
            color=ORANGE
        )
        embed.set_thumbnail(url=interaction.user.display_avatar.url)
        embed.add_field(name="💰 Balance", value=f"${user[1]:.2f}", inline=True)
        embed.add_field(name="💸 Total Spent", value=f"${user[2]:.2f}", inline=True)
        embed.add_field(name="📦 Orders", value=str(user[3]), inline=True)
        embed.add_field(name="⭐ Reputation", value=str(user[4]), inline=True)
        embed.add_field(name="📅 Registered", value=user[5][:10], inline=True)
        embed.set_footer(text="PandaStore • ARC Raiders Marketplace")
        await interaction.followup.send(embed=embed, ephemeral=True)

    @app_commands.command(name="verify", description="[Admin] Send the registration panel")
    async def verify_panel(self, interaction: discord.Interaction):
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Admins only.", ephemeral=True)
            return
        embed = discord.Embed(
            title="🎮 Welcome to PandaStore",
            description=f"The #1 ARC Raiders Marketplace on Discord.\n{sep()}\nClick below to create your account and start shopping.\n{sep()}",
            color=ORANGE
        )
        embed.set_footer(text="PandaStore • ARC Raiders Marketplace")
        await interaction.channel.send(embed=embed, view=RegisterView())
        await interaction.response.send_message("✅ Registration panel sent.", ephemeral=True)

    @app_commands.command(name="ban", description="[Admin] Ban a user from the store")
    @app_commands.describe(user="User to ban", reason="Reason for ban")
    async def ban_user(self, interaction: discord.Interaction, user: discord.Member, reason: str = "No reason provided"):
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Admins only.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("UPDATE users SET is_banned=1, notes=? WHERE discord_id=?", (reason, str(user.id)))
            await db.commit()

        embed = discord.Embed(
            title="🚫 User Banned",
            description=f"» {user.mention} has been banned.\n» Reason: {reason}\n{sep()}",
            color=RED
        )
        await interaction.followup.send(embed=embed, ephemeral=True)

    @app_commands.command(name="unban", description="[Admin] Unban a user from the store")
    @app_commands.describe(user="User to unban")
    async def unban_user(self, interaction: discord.Interaction, user: discord.Member):
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Admins only.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("UPDATE users SET is_banned=0 WHERE discord_id=?", (str(user.id),))
            await db.commit()

        embed = discord.Embed(
            title="✅ User Unbanned",
            description=f"» {user.mention} has been unbanned.\n{sep()}",
            color=GREEN
        )
        await interaction.followup.send(embed=embed, ephemeral=True)


async def setup(bot):
    await bot.add_cog(Verification(bot))
