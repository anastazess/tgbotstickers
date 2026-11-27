# Telegram mosaic emoji bot

The bot accepts an image, splits it into a row-major grid of tiles, and creates a
Telegram `custom_emoji` sticker set for the sender.

## Run

1. Create a bot with [@BotFather](https://t.me/BotFather) and set its username.
2. Install Python 3.10 or newer.
3. Install dependencies:

   ```powershell
   py -3.10 -m pip install -r requirements.txt
   ```

4. Copy `.env.example` to `.env` and put the BotFather token in `TELEGRAM_BOT_TOKEN`.
   Keep `.env` private; it is excluded from Git.
5. Start the bot:

   ```powershell
   py -3.10 bot.py
   ```

For hosting, either upload `.env` securely alongside `bot.py` or set
`TELEGRAM_BOT_TOKEN` in the hosting provider's environment-variable settings.
The environment setting takes precedence over `.env`.

Send `/start`, then send a photo or an image file. The default grid is 3×3.
Change it with `/grid 4x4`; accepted dimensions are 1×1 through 10×10, with
no more than 50 tiles in a set (Telegram's creation limit).
Each generated tile is a static custom emoji. Telegram may require the account
creating the set to have the appropriate rights or a Premium subscription.
