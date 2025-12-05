import os
import asyncio
from dotenv import load_dotenv
import discord
from discord.ext import commands, tasks
import a2s
import socket
import pytz 
from config import FRIEND_STEAM_IDS, FRIEND_NAMES, UPDATE_INTERVAL_SECONDS

load_dotenv()

DISCORD_BOT_TOKEN = os.getenv('DISCORD_BOT_TOKEN')
CHANNEL_ID = int(os.getenv('CHANNEL_ID'))
CS2_SERVER_ADDRESS = os.getenv('CS2_SERVER_ADDRESS')

if not all([DISCORD_BOT_TOKEN, CHANNEL_ID, CS2_SERVER_ADDRESS]):
    exit(1)

server_address = (CS2_SERVER_ADDRESS.split(':')[0], int(CS2_SERVER_ADDRESS.split(':')[1]))
status_message_id = None
msk_tz = pytz.timezone('Europe/Moscow')

class CS2Bot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(command_prefix='!', intents=intents)

    async def on_ready(self):
        print(f'{self.user} успешно подключен к Discord!')
        
        test_channel = self.get_channel(CHANNEL_ID)
        if test_channel:
             await test_channel.send("✅ Тест канала пройден! Бот может писать.")
        else:
             print(f"КРИТИЧЕСКАЯ ОШИБКА: Канал с ID {CHANNEL_ID} не найден. Проверьте ID!")

        self.update_status.start()

    @commands.command()
    async def ping(self, ctx):
        await ctx.send('Я жив и могу писать в этот канал!')
        print('УСПЕХ: Команда !ping была выполнена.')

    async def get_server_data(self):
        # Используем только базовые функции
        info = a2s.info(server_address, timeout=5.0)
        players = a2s.players(server_address, timeout=5.0)
        
        players.sort(key=lambda p: getattr(p, 'score', 0), reverse=True)
        return info, players

    @tasks.loop(seconds=UPDATE_INTERVAL_SECONDS)
    async def update_status(self):
        global status_message_id
        
        channel = self.get_channel(CHANNEL_ID)
        if not channel:
            self.update_status.stop()
            return
        
        now_msk = discord.utils.utcnow().astimezone(msk_tz)

        try:
            info, player_list = await self.get_server_data()
            
            total_players = len(player_list)
            max_players = info.max_players
            
            # --- ФИЛЬТРАЦИЯ ПО ИМЕНАМ (Единственный рабочий метод в вашем окружении) ---
            friend_players = [
                p for p in player_list 
                if (p.name in FRIEND_NAMES) and p.name
            ]
            
            friend_count = len(friend_players)
            players_field = ''

            if friend_count == 0:
                players_field = 'кентов нема'
            else:
                for p in friend_players:
                    players_field += f'⭐ **{p.name}**\n'

            status_color = discord.Color.green() if friend_count > 0 else (discord.Color.orange() if total_players > 0 else discord.Color.dark_grey())

            embed = discord.Embed(
                color=status_color,
                title=f'📡 Статус CS2 Сервера: {info.server_name}',
                description=players_field[:4096]
            )
            embed.add_field(name='🌐 IP:Порт (Для подключения)', value=f'steam://connect/{CS2_SERVER_ADDRESS}', inline=True)
            embed.add_field(name='👥 Игроков', value=f'Всего: {total_players}/{max_players} (Друзей: {friend_count})', inline=True)
            embed.add_field(name='🗺️ Карта', value=info.map_name, inline=True)
            embed.set_footer(text=f'Последнее обновление: {discord.utils.format_dt(now_msk, "T")} (МСК)')
            embed.timestamp = now_msk

            if status_message_id:
                message = await channel.fetch_message(status_message_id)
                await message.edit(embed=embed)
            else:
                new_message = await channel.send(embed=embed)
                status_message_id = new_message.id

        except (socket.timeout, ConnectionRefusedError, OSError): 
            error_embed = discord.Embed(
                color=discord.Color.red(),
                title='❌ Ошибка подключения к серверу CS2',
                description=f'Не удалось получить данные с сервера `{CS2_SERVER_ADDRESS}`. \nВозможные причины: сервер выключен, не отвечает на запросы (Query Port), или неверно указан IP/порт.',
            )
            error_embed.set_footer(text=f'Последняя попытка: {discord.utils.format_dt(now_msk, "T")} (МСК)')
            error_embed.timestamp = now_msk

            if status_message_id:
                message = await channel.fetch_message(status_message_id)
                await message.edit(embed=error_embed)
            else:
                new_message = await channel.send(embed=error_embed)
                status_message_id = new_message.id
        except Exception as e:
            print(f"КРИТИЧЕСКАЯ НЕОБРАБОТАННАЯ ОШИБКА: {e}")


bot = CS2Bot()
bot.run(DISCORD_BOT_TOKEN)