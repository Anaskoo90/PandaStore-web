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


class Inventory(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    item_group = app_commands.Group(name="item", description="Item and inventory management")

    @item_group.command(name="add", description="[Admin] Add a new item to the shop")
    @app_commands.describe(name="Item name", price="Item price", stock="Initial stock", category="Category", description="Item description", image_url="Item image URL")
    @is_admin()
    async def item_add(self, interaction: discord.Interaction, name: str, price: float, stock: int = 0,
                       category: str = "General", description: str = "", image_url: str = ""):
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            cursor = await db.execute(
                "INSERT INTO items (name, description, price, stock, category, image_url) VALUES (?,?,?,?,?,?)",
                (name, description, price, stock, category, image_url)
            )
            await db.commit()
            item_id = cursor.lastrowid

        embed = discord.Embed(
            title="✅ Item Added",
            description=f"» **{name}** added to shop\n» ID: `{item_id}`\n{sep()}",
            color=GREEN
        )
        embed.add_field(name="Price", value=f"${price:.2f}", inline=True)
        embed.add_field(name="Stock", value=str(stock), inline=True)
        embed.add_field(name="Category", value=category, inline=True)
        if image_url:
            embed.set_thumbnail(url=image_url)
        await interaction.followup.send(embed=embed, ephemeral=True)

    @item_group.command(name="edit", description="[Admin] Edit an existing item")
    @app_commands.describe(item_id="Item ID", name="New name", price="New price", stock="New stock", is_active="Active status (1=active, 0=inactive)")
    @is_admin()
    async def item_edit(self, interaction: discord.Interaction, item_id: int, name: str = None,
                        price: float = None, stock: int = None, is_active: int = None):
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT * FROM items WHERE id=?", (item_id,)) as cur:
                item = await cur.fetchone()
            if not item:
                await interaction.followup.send("❌ Item not found.", ephemeral=True)
                return

            new_name = name or item[1]
            new_price = price if price is not None else item[4]
            new_stock = stock if stock is not None else item[3]
            new_active = is_active if is_active is not None else item[7]

            await db.execute(
                "UPDATE items SET name=?, price=?, stock=?, is_active=? WHERE id=?",
                (new_name, new_price, new_stock, new_active, item_id)
            )
            await db.commit()

        embed = discord.Embed(
            title="✅ Item Updated",
            description=f"» Item ID `{item_id}` updated.\n{sep()}",
            color=ORANGE
        )
        await interaction.followup.send(embed=embed, ephemeral=True)

    @item_group.command(name="delete", description="[Admin] Delete an item from the shop")
    @app_commands.describe(item_id="Item ID to delete")
    @is_admin()
    async def item_delete(self, interaction: discord.Interaction, item_id: int):
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT name FROM items WHERE id=?", (item_id,)) as cur:
                item = await cur.fetchone()
            if not item:
                await interaction.followup.send("❌ Item not found.", ephemeral=True)
                return
            await db.execute("UPDATE items SET is_active=0 WHERE id=?", (item_id,))
            await db.commit()

        embed = discord.Embed(
            title="🗑️ Item Deactivated",
            description=f"» **{item[0]}** has been deactivated.\n{sep()}",
            color=RED
        )
        await interaction.followup.send(embed=embed, ephemeral=True)

    @item_group.command(name="list", description="List all available shop items")
    async def item_list(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT id, name, price, stock, category FROM items WHERE is_active=1 ORDER BY category, name") as cur:
                items = await cur.fetchall()

        if not items:
            await interaction.followup.send("📭 No items available.", ephemeral=True)
            return

        by_cat = {}
        for item in items:
            by_cat.setdefault(item[4], []).append(item)

        embed = discord.Embed(title="🛒 PandaStore Shop", description=sep(), color=ORANGE)
        for cat, cat_items in by_cat.items():
            lines = [f"» `#{i[0]}` **{i[1]}** — ${i[2]:.2f} — Stock: {i[3]}" for i in cat_items]
            embed.add_field(name=f"📦 {cat}", value="\n".join(lines), inline=False)
        embed.set_footer(text="Use /order buy <item_id> to purchase • PandaStore")
        await interaction.followup.send(embed=embed, ephemeral=True)

    @item_group.command(name="restock", description="[Admin] Add stock to an item")
    @app_commands.describe(item_id="Item ID", amount="Amount to add")
    @is_admin()
    async def item_restock(self, interaction: discord.Interaction, item_id: int, amount: int):
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT name, stock FROM items WHERE id=?", (item_id,)) as cur:
                item = await cur.fetchone()
            if not item:
                await interaction.followup.send("❌ Item not found.", ephemeral=True)
                return
            await db.execute("UPDATE items SET stock=stock+? WHERE id=?", (amount, item_id))
            await db.commit()

        embed = discord.Embed(
            title="📦 Stock Updated",
            description=f"» **{item[0]}** restocked by **{amount}**\n» New stock: **{item[1] + amount}**\n{sep()}",
            color=GREEN
        )
        await interaction.followup.send(embed=embed, ephemeral=True)

    @item_group.command(name="info", description="Get detailed info about a shop item")
    @app_commands.describe(item_id="Item ID")
    async def item_info(self, interaction: discord.Interaction, item_id: int):
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT * FROM items WHERE id=? AND is_active=1", (item_id,)) as cur:
                item = await cur.fetchone()

        if not item:
            await interaction.followup.send("❌ Item not found.", ephemeral=True)
            return

        embed = discord.Embed(
            title=f"🔫 {item[1]}",
            description=f"{item[2]}\n{sep()}",
            color=ORANGE
        )
        embed.add_field(name="Price", value=f"${item[4]:.2f}", inline=True)
        embed.add_field(name="Stock", value=str(item[3]), inline=True)
        embed.add_field(name="Category", value=item[5], inline=True)
        if item[6]:
            embed.set_image(url=item[6])
        embed.set_footer(text=f"Item ID: {item[0]} • PandaStore")
        await interaction.followup.send(embed=embed, ephemeral=True)


async def setup(bot):
    await bot.add_cog(Inventory(bot))
