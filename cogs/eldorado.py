import discord
from discord.ext import commands
from discord import app_commands
import aiosqlite
import aiohttp
import asyncio
import hmac
import hashlib
import json
import os
from datetime import datetime

DB_PATH = "data/pandastore.db"
ORANGE = 0xe8620a
GREEN = 0x2ecc71
RED = 0xe74c3c
GOLD = 0xc9922a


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


class Eldorado(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.polling_task = None

    async def cog_load(self):
        self.polling_task = self.bot.loop.create_task(self.poll_eldorado())

    async def cog_unload(self):
        if self.polling_task:
            self.polling_task.cancel()

    async def get_config(self):
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT api_key, api_secret, seller_id, is_active FROM eldorado_config LIMIT 1") as cur:
                return await cur.fetchone()

    def sign_request(self, api_secret: str, payload: str) -> str:
        return hmac.new(api_secret.encode(), payload.encode(), hashlib.sha256).hexdigest()

    async def poll_eldorado(self):
        await self.bot.wait_until_ready()
        while not self.bot.is_closed():
            try:
                cfg = await self.get_config()
                if cfg and cfg[3] == 1 and cfg[0] and cfg[1]:
                    await self.sync_orders(cfg)
            except Exception as e:
                print(f"[ELDORADO] Polling error: {e}")
            await asyncio.sleep(60)

    async def sync_orders(self, cfg):
        api_key, api_secret, seller_id, _ = cfg
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"https://www.eldorado.gg/api/v1/seller/{seller_id}/orders?status=pending",
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=10)
                ) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        orders = data.get("orders", [])
                        for order in orders:
                            await self.process_eldorado_order(order)
                        async with aiosqlite.connect(DB_PATH) as db:
                            await db.execute("UPDATE eldorado_config SET last_sync=CURRENT_TIMESTAMP")
                            await db.commit()
        except Exception as e:
            print(f"[ELDORADO] Sync error: {e}")

    async def process_eldorado_order(self, order_data):
        eid = str(order_data.get("id", ""))
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT id FROM orders WHERE eldorado_order_id=?", (eid,)) as cur:
                existing = await cur.fetchone()
            if existing:
                return

            status = order_data.get("status", "pending")
            async with db.execute("SELECT id FROM orders WHERE eldorado_order_id=?", (eid,)) as cur:
                if await cur.fetchone():
                    return

            await db.execute(
                "INSERT OR IGNORE INTO orders (order_code, buyer_discord_id, item_id, quantity, total_price, status, payment_method, eldorado_order_id) VALUES (?,?,?,?,?,?,?,?)",
                (
                    f"ELD-{eid[:8]}",
                    "eldorado",
                    1,
                    order_data.get("quantity", 1),
                    float(order_data.get("price", 0)),
                    status,
                    "eldorado",
                    eid
                )
            )
            await db.commit()
        print(f"[ELDORADO] Processed order {eid}")

    eld_group = app_commands.Group(name="eldorado", description="Eldorado.gg integration management")

    @eld_group.command(name="setup", description="[Admin] Configure Eldorado.gg credentials")
    @app_commands.describe(api_key="Your Eldorado API key", api_secret="Your Eldorado API secret", seller_id="Your seller ID")
    @is_admin()
    async def eld_setup(self, interaction: discord.Interaction, api_key: str, api_secret: str, seller_id: str):
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT id FROM eldorado_config LIMIT 1") as cur:
                existing = await cur.fetchone()
            if existing:
                await db.execute(
                    "UPDATE eldorado_config SET api_key=?, api_secret=?, seller_id=?, is_active=1",
                    (api_key, api_secret, seller_id)
                )
            else:
                await db.execute(
                    "INSERT INTO eldorado_config (api_key, api_secret, seller_id, is_active) VALUES (?,?,?,1)",
                    (api_key, api_secret, seller_id)
                )
            await db.commit()

        embed = discord.Embed(
            title="✅ Eldorado.gg Configured",
            description=f"» Integration is now **active**.\n» Seller ID: `{seller_id}`\n{sep()}",
            color=GREEN
        )
        embed.set_footer(text="PandaStore • Eldorado Integration")
        await interaction.followup.send(embed=embed, ephemeral=True)

    @eld_group.command(name="status", description="Check Eldorado.gg integration status")
    async def eld_status(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT seller_id, is_active, last_sync FROM eldorado_config LIMIT 1") as cur:
                cfg = await cur.fetchone()
            async with db.execute("SELECT COUNT(*) FROM orders WHERE payment_method='eldorado'") as cur:
                eld_orders = (await cur.fetchone())[0]

        if not cfg:
            await interaction.followup.send("❌ Eldorado.gg is not configured.", ephemeral=True)
            return

        status_text = "🟢 Active" if cfg[1] else "🔴 Inactive"
        embed = discord.Embed(
            title="🔌 Eldorado.gg Status",
            description=f"» Status: **{status_text}**\n» Seller ID: `{cfg[0]}`\n» Last Sync: {cfg[2] or 'Never'}\n» Eldorado Orders: **{eld_orders}**\n{sep()}",
            color=GREEN if cfg[1] else RED
        )
        embed.set_footer(text="PandaStore • Eldorado Integration")
        await interaction.followup.send(embed=embed, ephemeral=True)

    @eld_group.command(name="disable", description="[Admin] Disable Eldorado.gg integration")
    @is_admin()
    async def eld_disable(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("UPDATE eldorado_config SET is_active=0")
            await db.commit()

        embed = discord.Embed(
            title="🔴 Eldorado.gg Disabled",
            description=f"» Integration has been disabled.\n{sep()}",
            color=RED
        )
        await interaction.followup.send(embed=embed, ephemeral=True)

    @eld_group.command(name="sync", description="[Admin] Manually trigger Eldorado order sync")
    @is_admin()
    async def eld_sync(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        cfg = await self.get_config()
        if not cfg or not cfg[3]:
            await interaction.followup.send("❌ Eldorado.gg is not active.", ephemeral=True)
            return
        await self.sync_orders(cfg)
        embed = discord.Embed(
            title="🔄 Sync Complete",
            description=f"» Orders synced from Eldorado.gg\n{sep()}",
            color=GREEN
        )
        await interaction.followup.send(embed=embed, ephemeral=True)


async def setup(bot):
    await bot.add_cog(Eldorado(bot))
