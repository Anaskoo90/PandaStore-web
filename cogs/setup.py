import discord
from discord.ext import commands
from discord import app_commands
import aiosqlite

DB_PATH = "data/pandastore.db"
ORANGE = 0xe8620a
GREEN = 0x2ecc71
GOLD = 0xc9922a


def sep():
    return "─" * 30


class Setup(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    setup_group = app_commands.Group(name="setup", description="PandaStore server configuration")

    @setup_group.command(name="init", description="Initialize PandaStore for this server")
    async def setup_init(self, interaction: discord.Interaction):
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Admins only.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        guild_id = str(interaction.guild_id)
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT OR IGNORE INTO guild_config (guild_id) VALUES (?)",
                (guild_id,)
            )
            await db.commit()

        embed = discord.Embed(
            title="✅ PandaStore Initialized",
            description=f"» Server has been registered.\n» Use `/setup channel` to configure channels.\n» Use `/setup roles` to configure roles.\n{sep()}",
            color=GREEN
        )
        embed.set_footer(text="PandaStore • ARC Raiders Marketplace")
        await interaction.followup.send(embed=embed, ephemeral=True)

    @setup_group.command(name="channel", description="Configure PandaStore channels")
    @app_commands.describe(
        orders_channel="Orders notification channel",
        tickets_category="Support tickets category",
        reviews_channel="Reviews channel",
        log_channel="Log channel",
        welcome_channel="Welcome channel",
        shop_channel="Shop channel"
    )
    async def setup_channel(self, interaction: discord.Interaction,
                            orders_channel: discord.TextChannel = None,
                            tickets_category: discord.CategoryChannel = None,
                            reviews_channel: discord.TextChannel = None,
                            log_channel: discord.TextChannel = None,
                            welcome_channel: discord.TextChannel = None,
                            shop_channel: discord.TextChannel = None):
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Admins only.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        guild_id = str(interaction.guild_id)

        async with aiosqlite.connect(DB_PATH) as db:
            if orders_channel:
                await db.execute("UPDATE guild_config SET orders_channel_id=? WHERE guild_id=?", (str(orders_channel.id), guild_id))
            if tickets_category:
                await db.execute("UPDATE guild_config SET tickets_category_id=? WHERE guild_id=?", (str(tickets_category.id), guild_id))
            if reviews_channel:
                await db.execute("UPDATE guild_config SET reviews_channel_id=? WHERE guild_id=?", (str(reviews_channel.id), guild_id))
            if log_channel:
                await db.execute("UPDATE guild_config SET log_channel_id=? WHERE guild_id=?", (str(log_channel.id), guild_id))
            if welcome_channel:
                await db.execute("UPDATE guild_config SET welcome_channel_id=? WHERE guild_id=?", (str(welcome_channel.id), guild_id))
            if shop_channel:
                await db.execute("UPDATE guild_config SET shop_channel_id=? WHERE guild_id=?", (str(shop_channel.id), guild_id))
            await db.commit()

        embed = discord.Embed(
            title="✅ Channels Updated",
            description=f"» Channel configuration saved.\n{sep()}",
            color=GREEN
        )
        await interaction.followup.send(embed=embed, ephemeral=True)

    @setup_group.command(name="roles", description="Configure PandaStore roles")
    @app_commands.describe(
        admin_role="Admin role",
        support_role="Support staff role",
        verified_role="Verified buyer role",
        customer_role="Customer role"
    )
    async def setup_roles(self, interaction: discord.Interaction,
                          admin_role: discord.Role = None,
                          support_role: discord.Role = None,
                          verified_role: discord.Role = None,
                          customer_role: discord.Role = None):
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Admins only.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        guild_id = str(interaction.guild_id)

        async with aiosqlite.connect(DB_PATH) as db:
            if admin_role:
                await db.execute("UPDATE guild_config SET admin_role_id=? WHERE guild_id=?", (str(admin_role.id), guild_id))
            if support_role:
                await db.execute("UPDATE guild_config SET support_role_id=? WHERE guild_id=?", (str(support_role.id), guild_id))
            if verified_role:
                await db.execute("UPDATE guild_config SET verified_role_id=? WHERE guild_id=?", (str(verified_role.id), guild_id))
            if customer_role:
                await db.execute("UPDATE guild_config SET customer_role_id=? WHERE guild_id=?", (str(customer_role.id), guild_id))
            await db.commit()

        embed = discord.Embed(
            title="✅ Roles Updated",
            description=f"» Role configuration saved.\n{sep()}",
            color=GREEN
        )
        await interaction.followup.send(embed=embed, ephemeral=True)

    @setup_group.command(name="view", description="View current server configuration")
    async def setup_view(self, interaction: discord.Interaction):
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Admins only.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        guild_id = str(interaction.guild_id)

        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT * FROM guild_config WHERE guild_id=?", (guild_id,)) as cur:
                cfg = await cur.fetchone()

        if not cfg:
            await interaction.followup.send("❌ Server not initialized. Run `/setup init` first.", ephemeral=True)
            return

        def fmt_ch(cid):
            return f"<#{cid}>" if cid else "Not set"

        def fmt_role(rid):
            return f"<@&{rid}>" if rid else "Not set"

        embed = discord.Embed(
            title="⚙️ PandaStore Configuration",
            description=sep(),
            color=GOLD
        )
        embed.add_field(name="📦 Orders Channel", value=fmt_ch(cfg[2]), inline=True)
        embed.add_field(name="🎫 Tickets Category", value=fmt_ch(cfg[3]), inline=True)
        embed.add_field(name="⭐ Reviews Channel", value=fmt_ch(cfg[4]), inline=True)
        embed.add_field(name="📋 Log Channel", value=fmt_ch(cfg[5]), inline=True)
        embed.add_field(name="👋 Welcome Channel", value=fmt_ch(cfg[10]), inline=True)
        embed.add_field(name="🛒 Shop Channel", value=fmt_ch(cfg[11]) if len(cfg) > 11 else "Not set", inline=True)
        embed.add_field(name="👑 Admin Role", value=fmt_role(cfg[6]), inline=True)
        embed.add_field(name="🛡️ Support Role", value=fmt_role(cfg[7]), inline=True)
        embed.add_field(name="✅ Verified Role", value=fmt_role(cfg[8]), inline=True)
        embed.add_field(name="🛍️ Customer Role", value=fmt_role(cfg[9]), inline=True)
        embed.set_footer(text="PandaStore • ARC Raiders Marketplace")
        await interaction.followup.send(embed=embed, ephemeral=True)


async def setup(bot):
    await bot.add_cog(Setup(bot))
