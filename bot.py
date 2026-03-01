import os
import uuid
import subprocess
from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton

# IMPORTANT: Insert your credentials here
API_ID = "17875613"  # Replace with your API ID (must be an integer)
API_HASH = "6798f54a7f74e94f2ef0923fba8a8377"  # Replace with your API HASH
BOT_TOKEN = "7780022269:AAE6xCO3B7_Y6VfbW60zzyr6YzZuP33wz0U"  # Replace with your Bot Token

# Initialize the Pyrogram Client (MTProto)
app = Client("media_combiner", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN)

# Store user files temporarily in memory 
user_files = {}
os.makedirs("downloads", exist_ok=True)

@app.on_message(filters.command("start"))
async def start_command(client, message):
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("ℹ️ About", callback_data="about"),
         InlineKeyboardButton("❓ Help", callback_data="help")]
    ])
    await message.reply_text(
        "👋 Welcome to the Advanced Media Combiner!\n\n"
        "I can handle massive files (up to 2GB natively, and 4GB for Premium users). "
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

    status_msg = await message.reply_text("📥 Downloading your massive file... Please wait.")
    
    # Download file using Pyrogram's MTProto capability
    file_path = await message.download(file_name=f"downloads/{uuid.uuid4().hex}_")
    
    if not file_path:
        await status_msg.edit_text("❌ Failed to download file.")
        return

    user_files[user_id].append(file_path)
    
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Combine Files", callback_data="combine"),
         InlineKeyboardButton("🗑 Clear List", callback_data="clear")]
    ])
    
    await status_msg.edit_text(
        f"✅ Received! You have **{len(user_files[user_id])}** files queued.\n"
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

        await query.message.edit_text("⏳ Combining files... This will take a long time for GB-sized files.")
        
        concat_file = f"downloads/{uuid.uuid4().hex}_list.txt"
        output_file = f"downloads/{uuid.uuid4().hex}_output.mp4"

        try:
            with open(concat_file, 'w') as f:
                for file in files:
                    f.write(f"file '{os.path.abspath(file)}'\n")

            # Fast FFmpeg copy command
            command = [
                "ffmpeg", "-y", "-f", "concat", "-safe", "0", 
                "-i", concat_file, "-c", "copy", output_file
            ]
            
            subprocess.run(command, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

            await query.message.edit_text("📤 Processing complete! Uploading the massive file back to you...")
            
            await client.send_document(
                chat_id=user_id,
                document=output_file,
                caption="🎉 Here is your combined media!"
            )
            await query.message.delete()
            
        except subprocess.CalledProcessError:
            await query.message.edit_text("❌ FFmpeg Error: To use fast processing, files must be of the exact same resolution and format.")
        except Exception as e:
            await query.message.edit_text(f"❌ An error occurred: {str(e)}")
        finally:
            # Cleanup to save disk space
            for f in files:
                if os.path.exists(f): os.remove(f)
            if os.path.exists(concat_file): os.remove(concat_file)
            if os.path.exists(output_file): os.remove(output_file)
            user_files[user_id] = []

if __name__ == "__main__":
    app.run()
      
