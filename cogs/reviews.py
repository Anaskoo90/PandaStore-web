import discord
from discord.ext import commands
from discord import app_commands
import aiosqlite
from datetime import datetime

DB_PATH = "data/pandastore.db"
ORANGE = 0xe8620a
GOLD = 0xc9922a
GREEN = 0x2ecc71

STARS = {1: "⭐", 2: "⭐⭐", 3: "⭐⭐⭐", 4: "⭐⭐⭐⭐", 5: "⭐⭐⭐⭐⭐"}


def sep():
    return "─" * 30


class ReviewModal(discord.ui.Modal, title="Leave a Review"):
    rating = discord.ui.TextInput(label="Rating (1-5)", placeholder="Enter a number 1 to 5", max_length=1)
    comment = discord.ui.TextInput(
        label="Comment",
        placeholder="Share your experience...",
        style=discord.TextStyle.paragraph,
        max_length=500
    )

    def __init__(self, order_code):
        super().__init__()
        self.order_code = order_code

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        try:
            r = int(self.rating.value)
            if not 1 <= r <= 5:
                raise ValueError
        except ValueError:
            await interaction.followup.send("❌ Rating must be 1-5.", ephemeral=True)
            return

        discord_id = str(interaction.user.id)
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT id FROM orders WHERE order_code=? AND buyer_discord_id=? AND status='completed'",
                (self.order_code.upper(), discord_id)
            ) as cur:
                order = await cur.fetchone()
            if not order:
                await interaction.followup.send("❌ Order not found or not completed.", ephemeral=True)
                return

            async with db.execute("SELECT id FROM reviews WHERE order_id=? AND discord_id=?", (order[0], discord_id)) as cur:
                existing = await cur.fetchone()
            if existing:
                await interaction.followup.send("❌ You already reviewed this order.", ephemeral=True)
                return

            await db.execute(
                "INSERT INTO reviews (discord_id, order_id, rating, comment) VALUES (?,?,?,?)",
                (discord_id, order[0], r, self.comment.value)
            )
            await db.execute("UPDATE users SET reputation=reputation+? WHERE discord_id=?", (r, discord_id))
            await db.commit()

            async with db.execute("SELECT reviews_channel_id FROM guild_config WHERE guild_id=?", (str(interaction.guild_id),)) as cur:
                cfg = await cur.fetchone()

        embed = discord.Embed(
            title="⭐ Review Submitted",
            description=f"» Rating: **{STARS[r]}**\n» Order: `{self.order_code.upper()}`\n{sep()}\n{self.comment.value}\n{sep()}",
            color=GOLD,
            timestamp=datetime.utcnow()
        )
        embed.set_author(name=str(interaction.user), icon_url=interaction.user.display_avatar.url)
        embed.set_footer(text="PandaStore • ARC Raiders Marketplace")
        await interaction.followup.send("✅ Review submitted!", ephemeral=True)

        if cfg and cfg[0]:
            ch = interaction.guild.get_channel(int(cfg[0]))
            if ch:
                await ch.send(embed=embed)


class Reviews(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    review_group = app_commands.Group(name="review", description="Review system commands")

    @review_group.command(name="add", description="Leave a review for a completed order")
    @app_commands.describe(order_code="Your completed order code")
    async def review_add(self, interaction: discord.Interaction, order_code: str):
        modal = ReviewModal(order_code)
        await interaction.response.send_modal(modal)

    @review_group.command(name="list", description="View store reviews")
    async def review_list(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT r.discord_id, r.rating, r.comment, r.created_at FROM reviews r ORDER BY r.created_at DESC LIMIT 10"
            ) as cur:
                reviews = await cur.fetchall()

        if not reviews:
            await interaction.followup.send("📭 No reviews yet.", ephemeral=True)
            return

        lines = []
        for rv in reviews:
            lines.append(f"» {STARS[rv[1]]} — <@{rv[0]}>\n  _{rv[2][:80]}_")

        embed = discord.Embed(
            title="⭐ Store Reviews",
            description=sep() + "\n" + "\n\n".join(lines) + "\n" + sep(),
            color=GOLD
        )
        embed.set_footer(text="PandaStore • Showing last 10 reviews")
        await interaction.followup.send(embed=embed, ephemeral=True)

    @review_group.command(name="stats", description="View store review statistics")
    async def review_stats(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT COUNT(*), AVG(rating) FROM reviews") as cur:
                stats = await cur.fetchone()
            async with db.execute("SELECT rating, COUNT(*) FROM reviews GROUP BY rating ORDER BY rating DESC") as cur:
                breakdown = await cur.fetchall()

        total = stats[0] or 0
        avg = stats[1] or 0

        embed = discord.Embed(
            title="📊 Review Statistics",
            description=f"» Total Reviews: **{total}**\n» Average Rating: **{avg:.1f}/5** {STARS.get(round(avg), '')}\n{sep()}",
            color=GOLD
        )
        for row in breakdown:
            embed.add_field(name=STARS[row[0]], value=f"{row[1]} reviews", inline=True)
        embed.set_footer(text="PandaStore • ARC Raiders Marketplace")
        await interaction.followup.send(embed=embed, ephemeral=True)


async def setup(bot):
    await bot.add_cog(Reviews(bot))
