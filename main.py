#!/usr/bin/env python3
"""
Главный файл для запуска всех компонентов игры:
- Flask сервер
- Pygame клиент
- Telegram бот
"""

import threading
import logging
import sys
import argparse
import time
import os
import asyncio

from dotenv import load_dotenv

load_dotenv()

from flask_server.server import run_server
from game_client.client import run_game_client

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)


def run_flask_thread():
    """Запуск Flask сервера в отдельном потоке"""
    logging.info("Starting Flask server...")
    run_server()


def run_bot_in_thread():
    """Запуск Telegram бота в отдельном потоке с собственным event loop"""
    logging.info("Starting Telegram bot...")

    # Создаем новый event loop для этого потока
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    try:
        # Импортируем здесь чтобы избежать циклических импортов
        from telegram_bot.bot import bot

        # Запускаем бота асинхронно
        loop.run_until_complete(bot.run())
    except Exception as e:
        logging.error(f"Error in bot thread: {e}")
    finally:
        loop.close()


def main():
    parser = argparse.ArgumentParser(description='Tic-Tac-Toe Game Launcher')
    parser.add_argument('--mode', choices=['server', 'client', 'bot', 'all'],
                        default='all', help='Режим запуска')
    parser.add_argument('--user-id', type=str, help='ID пользователя для клиента')

    args = parser.parse_args()

    if args.mode == 'server':
        # Только сервер
        run_server()

    elif args.mode == 'client':
        # Только клиент
        if not args.user_id:
            print("Для запуска клиента укажите --user-id")
            sys.exit(1)
        run_game_client(args.user_id)

    elif args.mode == 'bot':
        # Только бот - запускаем с event loop в главном потоке
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            from telegram_bot.bot import bot
            loop.run_until_complete(bot.run())
        except KeyboardInterrupt:
            pass
        finally:
            loop.close()

    else:  # 'all' - запускаем всё
        # Запускаем сервер в отдельном потоке
        server_thread = threading.Thread(target=run_flask_thread, daemon=True)
        server_thread.start()

        # Даем серверу время запуститься
        time.sleep(2)

        # Запускаем бота в отдельном потоке с правильным event loop
        bot_thread = threading.Thread(target=run_bot_in_thread, daemon=True)
        bot_thread.start()

        # Запускаем клиент в главном потоке
        if args.user_id:
            run_game_client(args.user_id)
        else:
            print("Клиент не запущен. Укажите --user-id для запуска клиента")
            # Держим главный поток живым
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                print("\nShutting down...")


if __name__ == "__main__":
    main()