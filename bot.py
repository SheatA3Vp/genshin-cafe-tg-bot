from __future__ import annotations

import logging
from typing import Iterable

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from config import load_settings
from monitor import GenshinCafeMonitor, Slot, calculate_new_slots
from state import BotState, StateStore

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


def format_slots_message(slots: Iterable[Slot], booking_url: str) -> str:
    sorted_slots = sorted(slots)
    lines = ["Появились свободные слоты в Genshin Cafe!", ""]

    for slot in sorted_slots:
        lines.append(f"Дата: {slot.date}")
        lines.append(f"Время: {slot.time}")
        lines.append("")

    lines.extend(["Забронировать:", booking_url])
    return "\n".join(lines)


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_user or not update.effective_chat:
        return

    state: BotState = context.application.bot_data["state"]
    store: StateStore = context.application.bot_data["store"]

    user_id = update.effective_user.id
    newly_added = user_id not in state.subscribers
    state.subscribers.add(user_id)
    store.save(state)

    text = (
        "Мониторинг уже включён. Я сообщу, когда появятся новые свободные слоты."
        if not newly_added
        else "Мониторинг включён. Я сообщу, когда появятся новые свободные слоты."
    )
    await update.effective_chat.send_message(text)


async def monitor_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    state: BotState = context.application.bot_data["state"]
    store: StateStore = context.application.bot_data["store"]
    monitor: GenshinCafeMonitor = context.application.bot_data["monitor"]
    booking_url: str = context.application.bot_data["booking_url"]

    current_slots = await monitor.get_available_slots()
    if current_slots is None:
        return

    new_slots = calculate_new_slots(state.previous_slots, current_slots)

    if new_slots and state.subscribers:
        message = format_slots_message(new_slots, booking_url)
        for user_id in list(state.subscribers):
            try:
                await context.bot.send_message(chat_id=user_id, text=message)
            except Exception as error:
                logger.warning("Could not notify user %s: %s", user_id, error)

    state.previous_slots = {slot.key for slot in current_slots}
    store.save(state)


async def post_init(application: Application) -> None:
    check_interval: int = application.bot_data["check_interval"]
    application.job_queue.run_repeating(monitor_job, interval=check_interval, first=1)


def main() -> None:
    settings = load_settings()
    store = StateStore(settings.state_file)
    state = store.load()

    monitor = GenshinCafeMonitor(settings.booking_url, settings.request_timeout)

    application = Application.builder().token(settings.bot_token).post_init(post_init).build()
    application.bot_data.update(
        {
            "store": store,
            "state": state,
            "monitor": monitor,
            "booking_url": settings.booking_url,
            "check_interval": settings.check_interval,
        }
    )

    application.add_handler(CommandHandler("start", start_command))

    logger.info("Starting bot with check interval %s sec", settings.check_interval)
    application.run_polling(close_loop=False)


if __name__ == "__main__":
    main()
