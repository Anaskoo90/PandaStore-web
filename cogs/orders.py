import discord
from discord.ext import commands
from discord import app_commands
import aiosqlite
import os
import random
import string
from datetime import datetime

DB_PATH = "data/pandastore.db"
ORANGE = 0xe8620a
GOLD = 0xc9922a
GREEN = 0x2ecc71
RED = 0xe74c3c


def gen_code(prefix="ORD"):
    return prefix + "-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=8))


def sep():
    return "─" * 30


class OrderConfirmView(discord.ui.View):
    def __init__(self, buyer_id, item, quantity):
        super().__init__(timeout=120)
        self.buyer_id = buyer_id
        self.item = item
        self.quantity = quantity
        self.confirmed = False

    @discord.ui.button(label="✅ Confirm Order", style=discord.ButtonStyle.success)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.buyer_id:
            await interaction.response.send_message("❌ This is not your order confirmation.", ephemeral=True)
            return
        self.confirmed = True
        self.stop()
        await interaction.response.defer()

    @discord.ui.button(label="❌ Cancel", style=discord.ButtonStyle.danger)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.buyer_id:
            await interaction.response.send_message("❌ Not your order.", ephemeral=True)
            return
        self.confirmed = False
        self.stop()
        await interaction.response.send_message("🚫 Order cancelled.", ephemeral=True)


class OrderManageView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="✅ Complete", style=discord.ButtonStyle.success, custom_id="order_complete")
    async def complete(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("🔧 Use `/order complete <order_code>` to complete an order.", ephemeral=True)

    @discord.ui.button(label="❌ Cancel", style=discord.ButtonStyle.danger, custom_id="order_cancel")
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("🔧 Use `/order cancel <order_code>` to cancel an order.", ephemeral=True)


class Orders(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    def is_admin():
        async def predicate(interaction: discord.Interaction):
            async with aiosqlite.connect(DB_PATH) as db:
                async with db.execute(
                    "SELECT admin_role_id FROM guild_config WHERE guild_id=?",
                    (str(interaction.guild_id),)
                ) as cur:
                    row = await cur.fetchone()
            if row and row[0]:
                role = interaction.guild.get_role(int(row[0]))
                if role and role in interaction.user.roles:
                    return True
            return interaction.user.guild_permissions.administrator
        return app_commands.check(predicate)

    order_group = app_commands.Group(name="order", description="Order management commands")

    @order_group.command(name="buy", description="Purchase an item from the shop")
    @app_commands.describe(item_id="Item ID to purchase", quantity="Quantity to buy")
    async def order_buy(self, interaction: discord.Interaction, item_id: int, quantity: int = 1):
        await interaction.response.defer(ephemeral=True)
        discord_id = str(interaction.user.id)

        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT * FROM items WHERE id=? AND is_active=1", (item_id,)) as cur:
                item = await cur.fetchone()
            if not item:
                await interaction.followup.send("❌ Item not found or unavailable.", ephemeral=True)
                return

            if item[3] < quantity:  # stock
                await interaction.followup.send(f"❌ Insufficient stock. Available: **{item[3]}**", ephemeral=True)
                return

            async with db.execute("SELECT balance FROM users WHERE discord_id=?", (discord_id,)) as cur:
                user = await cur.fetchone()
            if not user:
                await interaction.followup.send("❌ You are not registered. Use `/register` first.", ephemeral=True)
                return

            total = item[4] * quantity  # price * qty
            if user[0] < total:
                await interaction.followup.send(
                    f"❌ Insufficient balance.\n» Balance: **${user[0]:.2f}**\n» Required: **${total:.2f}**",
                    ephemeral=True
                )
                return

        embed = discord.Embed(
            title="🛒 Order Confirmation",
            description=f"» **{item[1]}**\n{sep()}",
            color=ORANGE
        )
        embed.add_field(name="Quantity", value=str(quantity), inline=True)
        embed.add_field(name="Unit Price", value=f"${item[4]:.2f}", inline=True)
        embed.add_field(name="Total", value=f"${total:.2f}", inline=True)
        embed.set_footer(text="Confirm within 2 minutes • PandaStore")

        view = OrderConfirmView(interaction.user.id, item, quantity)
        msg = await interaction.followup.send(embed=embed, view=view, ephemeral=True)
        await view.wait()

        if not view.confirmed:
            return

        order_code = gen_code("ORD")
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE users SET balance=balance-?, total_spent=total_spent+?, total_orders=total_orders+1 WHERE discord_id=?",
                (total, total, discord_id)
            )
            await db.execute(
                "UPDATE items SET stock=stock-? WHERE id=?",
                (quantity, item_id)
            )
            await db.execute(
                """INSERT INTO orders (order_code, buyer_discord_id, item_id, quantity, total_price, status, payment_method)
                   VALUES (?,?,?,?,?,'pending','wallet')""",
                (order_code, discord_id, item_id, quantity, total)
            )
            await db.execute(
                "INSERT INTO wallet_transactions (discord_id, amount, type, description, reference) VALUES (?,?,?,?,?)",
                (discord_id, -total, "purchase", f"Order {order_code}: {item[1]}", order_code)
            )
            await db.commit()

            async with db.execute("SELECT orders_channel_id FROM guild_config WHERE guild_id=?", (str(interaction.guild_id),)) as cur:
                cfg = await cur.fetchone()

        success_embed = discord.Embed(
            title="✅ Order Placed Successfully",
            description=f"» Order Code: **`{order_code}`**\n{sep()}",
            color=GREEN
        )
        success_embed.add_field(name="Item", value=item[1], inline=True)
        success_embed.add_field(name="Total Paid", value=f"${total:.2f}", inline=True)
        success_embed.set_footer(text="PandaStore • ARC Raiders Marketplace")
        await interaction.followup.send(embed=success_embed, ephemeral=True)

        if cfg and cfg[0]:
            ch = interaction.guild.get_channel(int(cfg[0]))
            if ch:
                notify = discord.Embed(
                    title="📦 New Order",
                    description=f"» Code: **`{order_code}`**\n» Buyer: {interaction.user.mention}\n» Item: **{item[1]}**\n» Total: **${total:.2f}**\n{sep()}",
                    color=ORANGE,
                    timestamp=datetime.utcnow()
                )
                notify.set_footer(text="PandaStore Order System")
                await ch.send(embed=notify, view=OrderManageView())

    @order_group.command(name="status", description="Check your order status")
    @app_commands.describe(order_code="Your order code (e.g. ORD-XXXXXXXX)")
    async def order_status(self, interaction: discord.Interaction, order_code: str):
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                """SELECT o.*, i.name FROM orders o
                   JOIN items i ON o.item_id=i.id
                   WHERE o.order_code=? AND o.buyer_discord_id=?""",
                (order_code.upper(), str(interaction.user.id))
            ) as cur:
                order = await cur.fetchone()

        if not order:
            await interaction.followup.send("❌ Order not found.", ephemeral=True)
            return

        status_colors = {"pending": ORANGE, "processing": GOLD, "completed": GREEN, "cancelled": RED}
        color = status_colors.get(order[6], ORANGE)

        embed = discord.Embed(
            title=f"📋 Order {order[1]}",
            description=sep(),
            color=color
        )
        embed.add_field(name="Item", value=order[13], inline=True)
        embed.add_field(name="Qty", value=str(order[4]), inline=True)
        embed.add_field(name="Total", value=f"${order[5]:.2f}", inline=True)
        embed.add_field(name="Status", value=order[6].capitalize(), inline=True)
        embed.add_field(name="Payment", value=order[7].capitalize(), inline=True)
        embed.add_field(name="Date", value=order[9][:10], inline=True)
        embed.set_footer(text="PandaStore • ARC Raiders Marketplace")
        await interaction.followup.send(embed=embed, ephemeral=True)

    @order_group.command(name="complete", description="[Admin] Mark an order as completed")
    @app_commands.describe(order_code="Order code to complete")
    @is_admin()
    async def order_complete(self, interaction: discord.Interaction, order_code: str):
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT * FROM orders WHERE order_code=?", (order_code.upper(),)) as cur:
                order = await cur.fetchone()
            if not order:
                await interaction.followup.send("❌ Order not found.", ephemeral=True)
                return
            await db.execute(
                "UPDATE orders SET status='completed', completed_at=CURRENT_TIMESTAMP WHERE order_code=?",
                (order_code.upper(),)
            )
            await db.commit()

        embed = discord.Embed(
            title="✅ Order Completed",
            description=f"» **{order_code.upper()}** marked as completed.\n{sep()}",
            color=GREEN
        )
        await interaction.followup.send(embed=embed, ephemeral=True)

    @order_group.command(name="cancel", description="[Admin] Cancel an order")
    @app_commands.describe(order_code="Order code to cancel")
    @is_admin()
    async def order_cancel(self, interaction: discord.Interaction, order_code: str):
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT * FROM orders WHERE order_code=? AND status='pending'", (order_code.upper(),)) as cur:
                order = await cur.fetchone()
            if not order:
                await interaction.followup.send("❌ Order not found or already processed.", ephemeral=True)
                return
            await db.execute(
                "UPDATE orders SET status='cancelled' WHERE order_code=?",
                (order_code.upper(),)
            )
            await db.execute(
                "UPDATE users SET balance=balance+? WHERE discord_id=?",
                (order[5], order[2])
            )
            await db.execute(
                "INSERT INTO wallet_transactions (discord_id, amount, type, description, reference) VALUES (?,?,?,?,?)",
                (order[2], order[5], "refund", f"Refund for cancelled order {order_code.upper()}", order_code.upper())
            )
            await db.commit()

        embed = discord.Embed(
            title="🚫 Order Cancelled",
            description=f"» **{order_code.upper()}** cancelled. Refund issued: **${order[5]:.2f}**\n{sep()}",
            color=RED
        )
        await interaction.followup.send(embed=embed, ephemeral=True)

    @order_group.command(name="list", description="View your recent orders")
    async def order_list(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                """SELECT o.order_code, i.name, o.total_price, o.status, o.created_at
                   FROM orders o JOIN items i ON o.item_id=i.id
                   WHERE o.buyer_discord_id=? ORDER BY o.created_at DESC LIMIT 10""",
                (str(interaction.user.id),)
            ) as cur:
                orders = await cur.fetchall()

        if not orders:
            await interaction.followup.send("📭 You have no orders yet.", ephemeral=True)
            return

        lines = []
        for o in orders:
            lines.append(f"» `{o[0]}` — **{o[1]}** — ${o[2]:.2f} — {o[3].capitalize()}")

        embed = discord.Embed(
            title="📋 Your Orders",
            description=sep() + "\n" + "\n".join(lines) + "\n" + sep(),
            color=ORANGE
        )
        embed.set_footer(text="PandaStore • Showing last 10 orders")
        await interaction.followup.send(embed=embed, ephemeral=True)


async def setup(bot):
    await bot.add_cog(Orders(bot))
