import os
import uuid
import subprocess
import time
import math
from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.errors import MessageNotModified, FloodWait

# IMPORTANT: Insert your credentials here
API_ID = "17875613"  # Replace with your API ID (must be an integer)
API_HASH = "6798f54a7f74e94f2ef0923fba8a8377"  # Replace with your API HASH
BOT_TOKEN = "7780022269:AAE6xCO3B7_Y6VfbW60zzyr6YzZuP33wz0U"  # Replace with your Bot Token

# Initialize the Pyrogram Client (MTProto)
app = Client("media_combiner", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN)

user_files = {}
os.makedirs("downloads", exist_ok=True)

def format_bytes(size):
    """Converts bytes to a human-readable format (MB, GB)."""
    power = 2**20
    n = 0
    power_labels = {0: '', 1: 'KB', 2: 'MB', 3: 'GB', 4: 'TB'}
    while size > power:
        size /= power
        n += 1
    return f"{size:.2f} {power_labels[n+2]}"

async def progress_bar(current, total, message, start_time, action_text, state):
    """
    Calculates speed, ETA, and updates the Telegram message.
    'state' is a dictionary used to track the last update time.
    """
    now = time.time()
    diff = now - start_time

    # Only update the message every 3 seconds OR if the download/upload is 100% complete
    if now - state['last_updated'] >= 3 or current == total:
        state['last_updated'] = now

        percentage = current * 100 / total
        speed = current / diff if diff > 0 else 0
        eta_seconds = (total - current) / speed if speed > 0 else 0

        # Build the visual bar (10 blocks)
        completed_blocks = math.floor(percentage / 10)
        remaining_blocks = 10 - completed_blocks
        bar = f"[{'█' * completed_blocks}{'░' * remaining_blocks}]"

        text = (
            f"**{action_text}**\n\n"
            f"{bar} {percentage:.2f}%\n"
            f"📦 **Size:** {format_bytes(current)} / {format_bytes(total)}\n"
            f"🚀 **Speed:** {format_bytes(speed)}/s\n"
            f"⏳ **ETA:** {time.strftime('%H:%M:%S', time.gmtime(eta_seconds))}"
        )

        try:
            await message.edit_text(text)
        except MessageNotModified:
            pass
        except FloodWait as e:
            # If we hit Telegram's rate limit, sleep it off
            time.sleep(e.value)
        except Exception as e:
            pass

@app.on_message(filters.command("start"))
async def start_command(client, message):
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("ℹ️ About", callback_data="about"),
         InlineKeyboardButton("❓ Help", callback_data="help")]
    ])
    await message.reply_text(
        "👋 Welcome to the Advanced Media Combiner!\n\n"
        "Send your video or audio files one by one, then click 'Combine'.",
        reply_markup=keyboard
    )

@app.on_message(filters.command("help"))
async def help_command(client, message):
    await message.reply_text("1. Send files one by one.\n2. Wait for confirmation.\n3. Click Combine.")

@app.on_message(filters.media & ~filters.photo)
async def handle_media(client, message):
    user_id = message.from_user.id
    if user_id not in user_files:
        user_files[user_id] = []

    status_msg = await message.reply_text("📥 Initializing download...")
    
    start_time = time.time()
    state = {'last_updated': 0}
    
    # Download file with progress bar
    file_path = await message.download(
        file_name=f"downloads/{uuid.uuid4().hex}_",
        progress=progress_bar,
        progress_args=(status_msg, start_time, "📥 Downloading File...", state)
    )
    
    if not file_path:
        await status_msg.edit_text("❌ Failed to download file.")
        return

    user_files[user_id].append(file_path)
    
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Combine Files", callback_data="combine"),
         InlineKeyboardButton("🗑 Clear List", callback_data="clear")]
    ])
    
    await status_msg.edit_text(
        f"✅ Successfully downloaded!\n\n"
        f"You have **{len(user_files[user_id])}** files queued.\n"
        "Send more, or choose an action below:",
        reply_markup=keyboard
    )

@app.on_callback_query()
async def callback_handler(client, query):
    user_id = query.from_user.id
    data = query.data

    if data == "about":
        await query.message.edit_text("Advanced MTProto Media Combiner Bot.")
    
    elif data == "clear":
        for f in user_files.get(user_id, []):
            if os.path.exists(f): os.remove(f)
        user_files[user_id] = []
        await query.message.edit_text("🗑 Your file list has been cleared.")
    
    elif data == "combine":
        files = user_files.get(user_id, [])
        if len(files) < 2:
            await query.answer("⚠️ You need at least 2 files to combine!", show_alert=True)
            return

        status_msg = await query.message.edit_text("⏳ Combining files... This will take a moment.")
        
        concat_file = f"downloads/{uuid.uuid4().hex}_list.txt"
        output_file = f"downloads/{uuid.uuid4().hex}_output.mp4"

        try:
            with open(concat_file, 'w') as f:
                for file in files:
                    f.write(f"file '{os.path.abspath(file)}'\n")

            command = [
                "ffmpeg", "-y", "-f", "concat", "-safe", "0", 
                "-i", concat_file, "-c", "copy", output_file
            ]
            
            subprocess.run(command, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

            await status_msg.edit_text("📤 Preparing to upload combined file...")
            
            start_time = time.time()
            state = {'last_updated': 0}
            
            # Upload file with progress bar
            await client.send_document(
                chat_id=user_id,
                document=output_file,
                caption="🎉 Here is your combined media!",
                progress=progress_bar,
                progress_args=(status_msg, start_time, "📤 Uploading Combined File...", state)
            )
            await status_msg.delete()
            
        except subprocess.CalledProcessError:
            await status_msg.edit_text("❌ FFmpeg Error: To use fast processing, files must be of the exact same resolution and format.")
        except Exception as e:
            await status_msg.edit_text(f"❌ An error occurred: {str(e)}")
        finally:
            for f in files:
                if os.path.exists(f): os.remove(f)
            if os.path.exists(concat_file): os.remove(concat_file)
            if os.path.exists(output_file): os.remove(output_file)
            user_files[user_id] = []

if __name__ == "__main__":
    print("botstarted")
    app.run()
