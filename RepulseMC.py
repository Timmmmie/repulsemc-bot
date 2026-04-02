import discord
from discord.ext import commands
from datetime import datetime
import io, re

# =========================
# CONFIG
# =========================

TOKEN = "MTQ4NzQ1MTE4ODg3MzEzODM3OQ.GCDzqZ.X5RiGC7tUsHY4uBCFdcRwDk7geZ6LRToRFJPWc"

TICKET_CATEGORY_NAME = "Tickets"
TRANSCRIPT_CHANNEL_ID = 1487453257856057514
BANNER_FILE = "RepulseMCBanner.png"

STAFF_ROLES = [
    1487452211091869747
]

# Ticket categories and roles to ping
TICKET_ROLE_PINGS = {
    "General-Support": [1487452211091869747],
    "Report-Player": [1487452211091869747],
    "Report-Staff": [1476183204791586888, 1476183144074838107],
    "Billing-Support": [1487452211091869747],
    "Bug-Report": [1476183204791586888, 1476183144074838107],
}

# Custom modal fields per ticket type (multiple fields)
TICKET_MODAL_FIELDS = {
    "General-Support": [
        {"label": "Minecraft Username", "placeholder": "What is your Minecraft username?", "style": discord.TextStyle.short, "required": True},
        {"label": "Issue", "placeholder": " what issue are you dealing with", "style": discord.TextStyle.long, "required": True}
    ],
    "Report-Player": [
        {"label": "Personal ign", "placeholder": "What is your minecraft ign?", "style": discord.TextStyle.short, "required": True},
        {"label": "Player ign", "placeholder": "What is the ign of the person you are reporting?", "style": discord.TextStyle.short, "required": True},
        {"label": "Reason for Report", "placeholder": "Explain why you are reporting this player", "style": discord.TextStyle.long, "required": True},
        {"label": "Evidence (required)", "placeholder": "Provide any evidence you have (links, screenshots, etc.)", "style": discord.TextStyle.long, "required": True}
    ],
    "Report-Staff": [
        {"label": "Staff Member", "placeholder": "Enter the name of the staff member involved", "style": discord.TextStyle.short, "required": True},
        {"label": "Reason for Report", "placeholder": "Explain your concern", "style": discord.TextStyle.long, "required": True}
    ],
    "Billing-Support": [
        {"label": "What is your Minecraft username?", "placeholder": "Enter your Minecraft username...", "style": discord.TextStyle.short, "required": True},
        {"label": "What is the Tebex Purchase ID?", "placeholder": "Example: tebex-1371571590571501571", "style": discord.TextStyle.short, "required": True},
        {"label": "Billing Issue", "placeholder": "Explain your billing problem.", "style": discord.TextStyle.long, "required": True}
    ],
    "Bug-Report": [
        {"label": "Player ign", "placeholder": "What is your minecraft ign?", "style": discord.TextStyle.short, "required": True},
        {"label": "Bug Description", "placeholder": "Describe the bug you found", "style": discord.TextStyle.long, "required": True},
        {"label": "visual proof (required)", "placeholder": "Provide any visual proof", "style": discord.TextStyle.long, "required": True}
    ]
}

intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents)

OPEN_TICKETS = {}
CLAIMED_TICKETS = {}

# =========================
# HELPERS
# =========================

def is_staff(member):
    return any(r.id in STAFF_ROLES for r in member.roles)

def sanitize(name):
    return re.sub(r'[\\/*?:"<>|]', "_", name)

async def html_transcript(channel):
    rows = []
    async for msg in channel.history(oldest_first=True):
        content = msg.content or ""
        for a in msg.attachments:
            content += f"<br><a href='{a.url}'>Attachment</a>"
        rows.append(
            f"<p><b>{msg.author}</b> [{msg.created_at.strftime('%Y-%m-%d %H:%M')}]:<br>{content}</p>"
        )

    return f"""
    <html>
    <body style="background:#0b1c2d;color:white;font-family:Arial">
    <h2>RepulseMC Ticket Transcript</h2>
    {''.join(rows)}
    </body>
    </html>
    """

# =========================
# CLOSE MODAL
# =========================

class CloseModal(discord.ui.Modal, title="Close Ticket"):
    reason = discord.ui.TextInput(
        label="Reason for closing",
        style=discord.TextStyle.long,
        required=True
    )

    async def on_submit(self, interaction):
        await interaction.response.defer(ephemeral=True)

        html = await html_transcript(interaction.channel)
        file = discord.File(
            io.BytesIO(html.encode()),
            filename=f"{sanitize(interaction.channel.name)}.html"
        )

        log = interaction.guild.get_channel(TRANSCRIPT_CHANNEL_ID)
        embed = discord.Embed(
            title="🔒 Ticket Closed",
            color=0x00bfff,
            timestamp=datetime.utcnow()
        )
        embed.add_field(name="Closed by", value=interaction.user.mention)
        embed.add_field(name="Reason", value=self.reason.value)

        await log.send(embed=embed, file=file)

        OPEN_TICKETS.pop(str(interaction.channel.topic), None)
        await interaction.channel.delete()

# =========================
# TICKET CONTROLS
# =========================

class TicketControls(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Claim Ticket", emoji="👮", style=discord.ButtonStyle.primary)
    async def claim(self, interaction, _):
        await interaction.response.defer(ephemeral=True)

        if not is_staff(interaction.user):
            return await interaction.followup.send("Staff only.")

        if interaction.channel.id in CLAIMED_TICKETS:
            return await interaction.followup.send("This ticket is already claimed.")

        CLAIMED_TICKETS[interaction.channel.id] = interaction.user.id

        for rid in STAFF_ROLES:
            role = interaction.guild.get_role(rid)
            if role:
                await interaction.channel.set_permissions(role, send_messages=False)

        await interaction.channel.set_permissions(interaction.user, send_messages=True)
        await interaction.followup.send("✅ Ticket successfully claimed.")

    @discord.ui.button(label="Close Ticket", emoji="🔒", style=discord.ButtonStyle.danger)
    async def close(self, interaction, _):
        if not is_staff(interaction.user):
            return await interaction.response.send_message("Staff only.", ephemeral=True)
        await interaction.response.send_modal(CloseModal())

# =========================
# DYNAMIC TICKET MODAL
# =========================

class TicketModal(discord.ui.Modal):
    def __init__(self, ticket_type):
        super().__init__(title=f"{ticket_type.replace('-', ' ')} Ticket")
        self.ticket_type = ticket_type
        self.fields_data = TICKET_MODAL_FIELDS[ticket_type]
        self.inputs = []

        for field in self.fields_data:
            text_input = discord.ui.TextInput(
                label=field["label"],
                placeholder=field.get("placeholder", ""),
                style=field.get("style", discord.TextStyle.long),
                required=True
            )
            self.inputs.append(text_input)
            self.add_item(text_input)

    async def on_submit(self, interaction: discord.Interaction):
        guild = interaction.guild
        category = discord.utils.get(guild.categories, name=TICKET_CATEGORY_NAME) or await guild.create_category(TICKET_CATEGORY_NAME)

        channel = await guild.create_text_channel(
            name=f"ticket-{interaction.user.name}",
            category=category,
            topic=str(interaction.user.id)
        )
        OPEN_TICKETS[str(interaction.user.id)] = channel.id

        await channel.set_permissions(guild.default_role, view_channel=False)
        await channel.set_permissions(interaction.user, view_channel=True, send_messages=True)

        for rid in STAFF_ROLES:
            role = guild.get_role(rid)
            if role:
                await channel.set_permissions(role, view_channel=True, send_messages=True)

        # Build description dynamically from all inputs
        description = f"**User:** {interaction.user.mention}\n"
        for input_field in self.inputs:
            description += f"**{input_field.label}:** {input_field.value}\n"

        embed = discord.Embed(
            title=f"💠 {self.ticket_type.replace('-', ' ')} Ticket",
            description=description,
            color=0x00bfff
        )

        await channel.send(embed=embed, view=TicketControls())

        # Hidden role pings
        roles_to_ping = TICKET_ROLE_PINGS.get(self.ticket_type, [])
        if roles_to_ping:
            hidden_pings = " ".join(f"|{guild.get_role(rid).mention}|" for rid in roles_to_ping)
            await channel.send(hidden_pings)

        await interaction.response.send_message(f"Ticket created: {channel.mention}", ephemeral=True)

# =========================
# TICKET PANEL
# =========================

class TicketSelect(discord.ui.Select):
    def __init__(self):
        super().__init__(
            placeholder="Choose a support category…",
            options=[discord.SelectOption(label=k.replace("-", " "), value=k) for k in TICKET_ROLE_PINGS]
        )

    async def callback(self, interaction):
        modal = TicketModal(self.values[0])
        await interaction.response.send_modal(modal)

class TicketPanel(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(TicketSelect())

# =========================
# PANEL COMMAND
# =========================

@bot.tree.command(name="ticketpanel")
async def ticketpanel(interaction):
    allowed_roles = [1476183076089626624, 1476183144074838107, 1476183204791586888]
    if not any(r.id in allowed_roles for r in interaction.user.roles):
        return await interaction.response.send_message("No permission.", ephemeral=True)

    embed = discord.Embed(
        title="🔷 RepulseMC NETWORK SUPPORT 🔷",
        description=(
            "Welcome to **RepulseMC Support**.\n\n"
            "🔹 One active ticket per user\n"
            "🔹 If you already opened a ticket and want the same type again, restart Discord\n"
            "🔹 Abuse of this system may lead to punishment\n\n"
            "**Select a category below to get started.**"
        ),
        color=0x00bfff
    )
    embed.set_image(url="attachment://banner.png")

    await interaction.channel.send(
        embed=embed,
        view=TicketPanel(),
        file=discord.File(BANNER_FILE)
    )

    await interaction.response.send_message("Ticket panel sent.", ephemeral=True)

# =========================
# EVENTS
# =========================

@bot.event
async def on_ready():
    await bot.tree.sync()
    print(f"Logged in as {bot.user}")

# =========================
# RUN
# =========================

bot.run(TOKEN)