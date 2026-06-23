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


def gen_code(prefix="TKT"):
    return prefix + "-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=6))


def sep():
    return "─" * 30


class TicketOpenView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="🎫 Open Ticket", style=discord.ButtonStyle.primary, custom_id="ticket_open_btn")
    async def open_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = TicketModal()
        await interaction.response.send_modal(modal)


class TicketModal(discord.ui.Modal, title="Open a Support Ticket"):
    subject = discord.ui.TextInput(label="Subject", placeholder="Brief description of your issue", max_length=100)
    details = discord.ui.TextInput(
        label="Details",
        placeholder="Describe your issue in detail...",
        style=discord.TextStyle.paragraph,
        max_length=500
    )
    order_code = discord.ui.TextInput(
        label="Order Code (optional)",
        placeholder="ORD-XXXXXXXX",
        required=False,
        max_length=20
    )

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        guild = interaction.guild
        discord_id = str(interaction.user.id)

        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT tickets_category_id, support_role_id, log_channel_id FROM guild_config WHERE guild_id=?", (str(guild.id),)) as cur:
                cfg = await cur.fetchone()

            async with db.execute("SELECT COUNT(*) FROM tickets WHERE discord_id=? AND status='open'", (discord_id,)) as cur:
                open_count = (await cur.fetchone())[0]

        if open_count >= 3:
            await interaction.followup.send("❌ You already have 3 open tickets. Please close existing ones first.", ephemeral=True)
            return

        ticket_code = gen_code()
        category = None
        if cfg and cfg[0]:
            category = guild.get_channel(int(cfg[0]))

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(read_messages=False),
            interaction.user: discord.PermissionOverwrite(read_messages=True, send_messages=True),
        }
        if cfg and cfg[1]:
            support_role = guild.get_role(int(cfg[1]))
            if support_role:
                overwrites[support_role] = discord.PermissionOverwrite(read_messages=True, send_messages=True)

        ch = await guild.create_text_channel(
            f"ticket-{ticket_code.lower()}",
            category=category,
            overwrites=overwrites,
            topic=f"Ticket {ticket_code} | {interaction.user} | {self.subject.value}"
        )

        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO tickets (ticket_code, discord_id, channel_id, subject, status) VALUES (?,?,?,?,'open')",
                (ticket_code, discord_id, str(ch.id), self.subject.value)
            )
            await db.commit()

        embed = discord.Embed(
            title=f"🎫 Ticket {ticket_code}",
            description=f"» **Subject:** {self.subject.value}\n{sep()}\n{self.details.value}\n{sep()}",
            color=PURPLE,
            timestamp=datetime.utcnow()
        )
        embed.add_field(name="User", value=interaction.user.mention, inline=True)
        embed.add_field(name="Order Ref", value=self.order_code.value or "N/A", inline=True)
        embed.set_footer(text="PandaStore Support • ARC Raiders")

        close_view = TicketControlView()
        await ch.send(
            content=f"{interaction.user.mention} — Support will assist you shortly.",
            embed=embed,
            view=close_view
        )
        await interaction.followup.send(f"✅ Ticket created: {ch.mention}", ephemeral=True)

        if cfg and cfg[2]:
            log_ch = guild.get_channel(int(cfg[2]))
            if log_ch:
                log_embed = discord.Embed(
                    title="📋 Ticket Opened",
                    description=f"» Code: `{ticket_code}`\n» User: {interaction.user.mention}\n» Subject: {self.subject.value}\n{sep()}",
                    color=PURPLE,
                    timestamp=datetime.utcnow()
                )
                await log_ch.send(embed=log_embed)


class TicketControlView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="🔒 Close Ticket", style=discord.ButtonStyle.danger, custom_id="ticket_close_btn")
    async def close_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        channel = interaction.channel

        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT * FROM tickets WHERE channel_id=? AND status='open'", (str(channel.id),)) as cur:
                ticket = await cur.fetchone()
            if not ticket:
                await interaction.followup.send("❌ No open ticket found for this channel.", ephemeral=True)
                return
            await db.execute(
                "UPDATE tickets SET status='closed', closed_at=CURRENT_TIMESTAMP WHERE channel_id=?",
                (str(channel.id),)
            )
            await db.commit()

        embed = discord.Embed(
            title="🔒 Ticket Closed",
            description=f"» Ticket **{ticket[1]}** has been closed.\n» Channel will be deleted in 10 seconds.",
            color=RED
        )
        await channel.send(embed=embed)
        await discord.utils.sleep_until(discord.utils.utcnow().replace(second=discord.utils.utcnow().second + 10))
        await channel.delete(reason=f"Ticket {ticket[1]} closed")


class Tickets(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        bot.add_view(TicketOpenView())
        bot.add_view(TicketControlView())

    ticket_group = app_commands.Group(name="ticket", description="Ticket system commands")

    @ticket_group.command(name="panel", description="[Admin] Send the ticket open panel")
    async def ticket_panel(self, interaction: discord.Interaction):
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Admins only.", ephemeral=True)
            return
        embed = discord.Embed(
            title="🎫 PandaStore Support",
            description=f"Need help with an order or have a question?\n{sep()}\nClick the button below to open a support ticket.\nOur team will assist you as soon as possible.\n{sep()}",
            color=PURPLE
        )
        embed.set_footer(text="PandaStore • ARC Raiders Marketplace")
        await interaction.channel.send(embed=embed, view=TicketOpenView())
        await interaction.response.send_message("✅ Panel sent.", ephemeral=True)

    @ticket_group.command(name="list", description="[Admin] List open tickets")
    async def ticket_list(self, interaction: discord.Interaction):
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Admins only.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT ticket_code, discord_id, subject, created_at FROM tickets WHERE status='open' ORDER BY created_at DESC LIMIT 20") as cur:
                tickets = await cur.fetchall()

        if not tickets:
            await interaction.followup.send("📭 No open tickets.", ephemeral=True)
            return

        lines = [f"» `{t[0]}` — <@{t[1]}> — {t[2][:40]}" for t in tickets]
        embed = discord.Embed(
            title="🎫 Open Tickets",
            description=sep() + "\n" + "\n".join(lines) + "\n" + sep(),
            color=PURPLE
        )
        await interaction.followup.send(embed=embed, ephemeral=True)

    @ticket_group.command(name="close", description="Close this ticket channel")
    async def ticket_close(self, interaction: discord.Interaction):
        await interaction.response.defer()
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT * FROM tickets WHERE channel_id=? AND status='open'", (str(interaction.channel_id),)) as cur:
                ticket = await cur.fetchone()
            if not ticket:
                await interaction.followup.send("❌ No open ticket in this channel.", ephemeral=True)
                return
            if str(interaction.user.id) != ticket[2] and not interaction.user.guild_permissions.administrator:
                await interaction.followup.send("❌ You cannot close this ticket.", ephemeral=True)
                return
            await db.execute("UPDATE tickets SET status='closed', closed_at=CURRENT_TIMESTAMP WHERE channel_id=?", (str(interaction.channel_id),))
            await db.commit()

        embed = discord.Embed(title="🔒 Ticket Closed", description=f"Closed by {interaction.user.mention}. Deleting in 10s.", color=RED)
        await interaction.followup.send(embed=embed)
        import asyncio
        await asyncio.sleep(10)
        await interaction.channel.delete()


async def setup(bot):
    await bot.add_cog(Tickets(bot))
