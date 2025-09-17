import discord
from discord.ext import commands
from dotenv import load_dotenv
import os
import asyncio
import logging
import json
import sys

# Fix for Python 3.11+ event loop issue on Windows
if sys.platform.startswith('win'):
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler('bot.log'), logging.StreamHandler()]
)

load_dotenv()
# Load tokens from env vars
TOKENS = []
for i in range(1, 10):
    token = os.getenv(f'DISCORD_TOKEN{i}' if i > 1 else 'DISCORD_TOKEN')
    if token:
        TOKENS.append(token)
if not TOKENS:
    raise EnvironmentError("No DISCORD_TOKEN variables found in .env")

# Config
AUTHORIZED_USER_ID = 1000674711908401213  # Only this user can use commands
MESSAGE_LIMIT_PER_TOKEN = 500
SENT_IDS_FILE = "sent_ids.json"

intents = discord.Intents.default()
intents.members = True
intents.message_content = True

bot = commands.Bot(command_prefix='/', intents=intents)
bot.remove_command('help')  # custom help command

# Globals to track progress
sent_ids = set()
messages_sent_this_token = 0
current_token_index = 0

def save_sent_ids():
    with open(SENT_IDS_FILE, "w") as f:
        json.dump(list(sent_ids), f)

def load_sent_ids():
    global sent_ids
    if os.path.exists(SENT_IDS_FILE):
        with open(SENT_IDS_FILE, "r") as f:
            sent_ids = set(json.load(f))

def can_use_command(ctx):
    return ctx.author.id == AUTHORIZED_USER_ID

@bot.event
async def on_ready():
    logging.info(f"Bot logged in as {bot.user}")
    activity = discord.Streaming(name="https://www.twitch.tv/yoboychin0", url="https://www.twitch.tv/yoboychin0")
    await bot.change_presence(activity=activity)

@bot.command(name="ping")
async def ping(ctx):
    if not can_use_command(ctx):
        await ctx.send("You don't have permission to use this command.")
        return
    await ctx.send("Bot is online and responding.")

@bot.command(name="testdm")
async def testdm(ctx):
    if not can_use_command(ctx):
        await ctx.send("You don't have permission to use this command.")
        return
    try:
        if ctx.author.dm_channel is None:
            await ctx.author.create_dm()
        await ctx.author.dm_channel.send(f"{ctx.author.mention} This is a test DM from the bot.")
        await ctx.send("Test DM sent!")
    except Exception as e:
        logging.error(f"Failed to send test DM: {e}")
        await ctx.send("Failed to send test DM.")

@bot.command(name="massdm")
async def massdm(ctx, *, message: str):
    global messages_sent_this_token, current_token_index

    if not can_use_command(ctx):
        await ctx.send("You don't have permission to use this command.")
        return

    members = [m for m in ctx.guild.members if not m.bot and m.id not in sent_ids]
    total_to_message = len(members)

    if total_to_message == 0:
        await ctx.send("No new members to message.")
        return

    await ctx.send(f"Starting mass DM to {total_to_message} members. Using token #{current_token_index + 1}")

    for member in members:
        if messages_sent_this_token >= MESSAGE_LIMIT_PER_TOKEN:
            await ctx.send(f"Reached {MESSAGE_LIMIT_PER_TOKEN} messages for current token #{current_token_index + 1}. Please restart bot with next token to continue.")
            break

        try:
            if member.dm_channel is None:
                await member.create_dm()

            dm_content = f"{member.mention} {message}"
            await member.dm_channel.send(dm_content)

            sent_ids.add(member.id)
            messages_sent_this_token += 1
            logging.info(f"Sent DM to {member} ({messages_sent_this_token}/{MESSAGE_LIMIT_PER_TOKEN})")

            # Progress update every 100 messages or when finished
            if messages_sent_this_token % 100 == 0 or messages_sent_this_token == total_to_message:
                remaining = total_to_message - messages_sent_this_token
                if remaining < 0:
                    remaining = 0
                await ctx.send(f"Progress: Sent {messages_sent_this_token} messages. {remaining} to go.")

            save_sent_ids()
            # No cooldown at all (instant send)

        except Exception as e:
            logging.warning(f"Failed to send DM to {member}: {e}")

    if messages_sent_this_token < MESSAGE_LIMIT_PER_TOKEN:
        await ctx.send(f"Mass DM complete. Sent {messages_sent_this_token} messages this session.")

@bot.command(name="blood")  # help command renamed to "blood"
async def blood(ctx):
    if not can_use_command(ctx):
        await ctx.send("You don't have permission to use this command.")
        return
    embed = discord.Embed(title="Blood - Available Commands", color=discord.Color.red())
    embed.add_field(name="/ping", value="Check if bot is online.", inline=False)
    embed.add_field(name="/testdm", value="Send yourself a test DM.", inline=False)
    embed.add_field(name="/massdm <message>", value="Mass DM all members with the given message. Admin only.", inline=False)
    embed.add_field(name="/status", value="Show server info and member count.", inline=False)
    embed.add_field(name="/blood", value="Show this help message.", inline=False)
    await ctx.send(embed=embed)

@bot.command(name="blood2")  # status command renamed
async def blood2(ctx):
    if not can_use_command(ctx):
        await ctx.send("You don't have permission to use this command.")
        return
    guild = ctx.guild
    embed = discord.Embed(title=f"Server Info - {guild.name}", color=discord.Color.red())
    embed.add_field(name="Server Name", value=guild.name, inline=False)
    embed.add_field(name="Server ID", value=guild.id, inline=False)
    embed.add_field(name="Member Count", value=guild.member_count, inline=False)
    embed.add_field(name="Bot User", value=str(bot.user), inline=False)
    await ctx.send(embed=embed)

# Load sent_ids on startup
load_sent_ids()

# Run bot with first token
try:
    bot.run(TOKENS[0])
except Exception as e:
    logging.error(f"Bot failed to start: {e}")
