import discord
from discord.ext import commands
from discord.ui import View, Button, Select, Modal, TextInput
import asyncio
import time
import os
from dotenv import load_dotenv

# --- GATEWAY TO SECURE DATA ---
load_dotenv()
TOKEN = os.getenv('TOKEN') 

# --- CONFIGURATION ---
CATEGORY_ID = 1480841854152081581        
PANEL_CHANNEL_ID = 1478033560601366530   
STAFF_ROLE_ID = 1472638615787143220
MM_ROLE_ID = 1480872621896761505
MY_USER_ID = 1398786046040473784         

USER_COOLDOWNS = {}
CHANNELS_REDIRECTION = {
    "Murder Mystery 2": 1477038631062343916,
    "Da Hood": 1478349195604787210,
    "Adopt Me": 1477038505325498580
}

# --- 1. PRIVATE CHAT SYSTEM ---

class ControlView(View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Close Discussion", style=discord.ButtonStyle.danger, emoji="🔒", custom_id="close_chat")
    async def close_callback(self, interaction: discord.Interaction, button: Button):
        await interaction.response.send_message("🚨 **Closing...** Channel deleted in 5s.")
        await asyncio.sleep(5)
        await interaction.channel.delete()

    @discord.ui.button(label="Call Middleman", style=discord.ButtonStyle.secondary, emoji="🛡️", custom_id="call_mm_trade")
    async def mm_callback(self, interaction: discord.Interaction, button: Button):
        role = interaction.guild.get_role(MM_ROLE_ID)
        mention = role.mention if role else "@Middleman"
        await interaction.response.send_message(f"📢 {mention}, a middleman is needed here!")

class MessageSellerView(View):
    def __init__(self, seller_id):
        super().__init__(timeout=None)
        self.seller_id = seller_id

    @discord.ui.button(label="Message Seller", style=discord.ButtonStyle.primary, emoji="📩")
    async def contact_btn(self, interaction: discord.Interaction, button: Button):
        await interaction.response.defer(ephemeral=True)
        
        guild = interaction.guild
        category = guild.get_channel(CATEGORY_ID)
        seller = guild.get_member(self.seller_id)
        
        if not category:
            return await interaction.followup.send("❌ Error: Category not found.", ephemeral=True)

        # ACCESS FOR: Buyer, Bot, Staff, and MM
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(read_messages=False),
            interaction.user: discord.PermissionOverwrite(read_messages=True, send_messages=True, attach_files=True),
            guild.me: discord.PermissionOverwrite(read_messages=True, send_messages=True, manage_channels=True)
        }

        # Add Seller access
        if seller:
            overwrites[seller] = discord.PermissionOverwrite(read_messages=True, send_messages=True, attach_files=True)
        
        # ADD MM ROLE & STAFF ROLE TO PERMISSIONS
        for r_id in [STAFF_ROLE_ID, MM_ROLE_ID]:
            role = guild.get_role(r_id)
            if role: 
                overwrites[role] = discord.PermissionOverwrite(read_messages=True, send_messages=True, attach_files=True)

        channel = await guild.create_text_channel(
            name=f"chat-{interaction.user.name}",
            category=category,
            overwrites=overwrites
        )

        embed = discord.Embed(
            title="💬 Trade Discussion",
            description=f"Buyer: {interaction.user.mention}\nSeller: <@{self.seller_id}>\n\n**MM & Staff have access to this chat.**",
            color=discord.Color.blue()
        )
        msg = await channel.send(content=f"{interaction.user.mention} <@{self.seller_id}>", embed=embed, view=ControlView())
        await msg.pin()
        await interaction.followup.send(f"✅ Chat created: {channel.mention}", ephemeral=True)

# --- 2. TRADING OFFER SYSTEM ---

class OfferModal(Modal):
    def __init__(self, game_choice):
        super().__init__(title=f"New Offer - {game_choice}")
        self.game = game_choice
        self.offer_title = TextInput(label="Title", placeholder="Ex: Trading .. for ..", min_length=5)
        self.offer_desc = TextInput(label="Description", style=discord.TextStyle.paragraph, min_length=10)
        self.add_item(self.offer_title)
        self.add_item(self.offer_desc)

    async def on_submit(self, interaction: discord.Interaction):
        user_id = interaction.user.id
        current_time = time.time()
        if user_id in USER_COOLDOWNS:
            remaining = USER_COOLDOWNS[user_id] + 45 - current_time
            if remaining > 0:
                return await interaction.response.send_message(f"⏳ Wait {int(remaining)}s.", ephemeral=True)
        
        USER_COOLDOWNS[user_id] = current_time
        await interaction.response.send_message("📸 Upload your image now (60s):", ephemeral=True)

        def check(m):
            return m.author == interaction.user and m.attachments
        
        try:
            msg = await bot.wait_for('message', check=check, timeout=60.0)
            
            # FIX: Uploading file directly to bot message
            attachment = msg.attachments[0]
            image_file = await attachment.to_file(filename="offer_image.png")
            
            embed = discord.Embed(title=f"🛒 OFFER: {self.offer_title.value}", color=discord.Color.from_str("#F14769"))
            embed.add_field(name="Game", value=f"`{self.game}`", inline=True)
            embed.add_field(name="👤 Seller", value=interaction.user.mention, inline=True)
            embed.add_field(name="📝 Description", value=self.offer_desc.value, inline=False)
            embed.set_image(url="attachment://offer_image.png")
            embed.set_footer(text="KyotoBOT • Trade Safely")

            target_channel = bot.get_channel(CHANNELS_REDIRECTION.get(self.game))
            if target_channel:
                await target_channel.send(file=image_file, embed=embed, view=MessageSellerView(interaction.user.id))
                await interaction.followup.send(f"✅ Posted!", ephemeral=True)
                await asyncio.sleep(1)
                await msg.delete()
        except asyncio.TimeoutError:
            await interaction.followup.send("Timeout.", ephemeral=True)

class OfferView(View):
    def __init__(self):
        super().__init__(timeout=None)
        self.selected_game = None

    @discord.ui.select(
        placeholder="Choose a game..",
        options=[
            discord.SelectOption(label="MM2", value="Murder Mystery 2", emoji="🔫"),
            discord.SelectOption(label="Da Hood", value="Da Hood", emoji="🌆"),
            discord.SelectOption(label="Adopt Me", value="Adopt Me", emoji="🐶"),
        ]
    )
    async def select_callback(self, interaction: discord.Interaction, select: discord.ui.Select):
        self.selected_game = select.values[0]
        await interaction.response.send_message(f"✅ Selected: **{self.selected_game}**", ephemeral=True)

    @discord.ui.button(label="Create Offer", style=discord.ButtonStyle.success, emoji="📝")
    async def button_callback(self, interaction: discord.Interaction, button: Button):
        if not self.selected_game:
            return await interaction.response.send_message("Choose a game!", ephemeral=True)
        await interaction.response.send_modal(OfferModal(self.selected_game))

# --- BOT SETUP ---
intents = discord.Intents.default()
intents.message_content = True
intents.members = True
bot = commands.Bot(command_prefix="!", intents=intents)

@bot.event
async def on_ready():
    print(f"Bot secure & online: {bot.user}")
    channel = bot.get_channel(PANEL_CHANNEL_ID)
    if channel:
        await channel.purge(limit=5)
        view = OfferView()
        await channel.send(embed=discord.Embed(title="🛒 SEND A TRADING OFFER", color=discord.Color.red()), view=view)

bot.run(TOKEN)