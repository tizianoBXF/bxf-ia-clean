import os
import discord
from discord.ext import commands

from valores_sync import get_item_value, set_item_value, load_valores, VALORES_FUENTE
from wiki_bf import fetch_how_to_get, normalize_item_name

TOKEN = (os.getenv("DISCORD_TOKEN") or "").strip()
if not TOKEN:
    raise RuntimeError("Falta la variable de entorno DISCORD_TOKEN en Railway.")

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)


@bot.event
async def on_ready():
    data = load_valores()
    total_items = len(data.get("items", {}))
    print(f"Conectado como {bot.user} (ID: {bot.user.id}) | Items cargados: {total_items}")


@bot.command(name="valor")
async def cmd_valor(ctx: commands.Context, *, item: str = ""):
    if not item.strip():
        await ctx.send(f"Uso: `!valor <item>` (fuente: {VALORES_FUENTE}).")
        return

    normalized = normalize_item_name(item)
    record = get_item_value(normalized)

    if not record:
        await ctx.send(
            f"Sin datos verificados para **{normalized}** en `{VALORES_FUENTE}` "
            f"(no invento valores). Usá `!setvalor {normalized} <valor>` para cargarlo."
        )
        return

    fuente = record.get("fuente", VALORES_FUENTE)
    await ctx.send(
        f"**{record['item'].upper()}**\n"
        f"• Valor: {record['valor']}\n"
        f"• Demanda: {record['demanda']}\n"
        f"• Fuente: {fuente}"
    )


@bot.command(name="setvalor")
@commands.has_permissions(manage_guild=True)
async def cmd_setvalor(ctx: commands.Context, item: str, *, valor: str):
    normalized = normalize_item_name(item)
    entry = set_item_value(normalized, valor)
    await ctx.send(
        f"Guardado de forma atómica: **{normalized}** -> `{entry['valor']}` ({entry['fuente']})."
    )


@cmd_setvalor.error
async def cmd_setvalor_error(ctx: commands.Context, error: commands.CommandError):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("Necesitás permiso de **Administrar servidor** para usar `!setvalor`.")


@bot.command(name="wiki", aliases=["como"])
async def cmd_wiki(ctx: commands.Context, *, item: str = ""):
    if not item.strip():
        await ctx.send("Uso: `!wiki <item>` o `!como <item>` (obtención: espadas, títulos, bosses).")
        return

    normalized = normalize_item_name(item)
    info = await fetch_how_to_get(normalized)
    if not info:
        await ctx.send(f"No pude obtener datos de obtención en la Wiki para **{normalized}**.")
        return

    await ctx.send(
        f"**{info['title']}** (`{normalized}`) — Obtención / Wiki\n"
        f"{info['summary']}\n"
        f"<{info['url']}>"
    )


bot.run(TOKEN)
import os
import json
from collections import defaultdict, deque
import discord
from discord.ext import commands
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

if not DISCORD_TOKEN:
    raise RuntimeError("Falta la variable de entorno DISCORD_TOKEN")

groq_client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None

# Memoria aislada por usuario: guarda hasta los últimos 4 mensajes (2 preguntas + 2 respuestas)
# Nunca mezcla conversaciones entre distintos user.id
user_memory = defaultdict(lambda: deque(maxlen=4))

SYSTEM_PROMPT = (
    "Sos BXF IA, el asistente oficial del servidor de Discord Bloxyno Fruits (BXF). "
    "Respondés siempre en español, de forma clara, concisa y ambientada en Blox Fruits "
    "(frutas, trades, espadas, builds, PvP, raids, sea events, etc.). "
    "Usá emojis de forma natural y divertida (🏴‍☠️, 🍎, ⚔️, 🔥, 💎, 🐉), sin exagerar. "
    "Si te preguntan por valores de trades, priorizá los datos reales de valores.json que te paso como contexto "
    "y aclarale al usuario que la referencia es bloxfruitsvalues.com. "
    "Si no tenés un dato exacto, decilo con honestidad en vez de inventar números."
)

def obtener_contexto_valores(texto: str, max_items: int = 8) -> str:
    """Lee valores.json y extrae solo las frutas/items mencionados para no llenar el prompt."""
    try:
        with open("valores.json", "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return ""

    texto_lower = texto.lower()
    encontrados = []
    for k, v in data.items():
        if k.lower() in texto_lower:
            encontrados.append(f"- {k}: {v}")
        if len(encontrados) >= max_items:
            break

    if not encontrados:
        return ""
    return "Datos actuales de valores.json (fuente: bloxfruitsvalues.com):\n" + "\n".join(encontrados)

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

@bot.event
async def on_ready():
    print(f"Conectado como {bot.user} | Groq activo: {bool(groq_client)}")

@bot.event
async def on_message(message: discord.Message):
    # Ignorar mensajes del propio bot o de otros bots
    if message.author.bot:
        return

    # 1) Primero procesar comandos con prefijo (!) sin tocar la IA
    if message.content.startswith("!"):
        await bot.process_commands(message)
        return

    # 2) Responder con IA si mencionan al bot o si le hablan en DM
    # (Si querés que responda a TODO en un canal específico, cambiá esta condición)
    es_mencion = bot.user in message.mentions
    es_dm = isinstance(message.channel, discord.DMChannel)

    if not (es_mencion or es_dm):
        return

    if not groq_client:
        await message.reply("⚠️ La IA no está configurada todavía (falta `GROQ_API_KEY`). Usá `!valor` o `!wiki` mientras tanto.")
        return

    pregunta = message.content.replace(f"<@{bot.user.id}>", "").replace(f"<@!{bot.user.id}>", "").strip()
    if not pregunta:
        await message.reply("¡Qué onda, pirata! 🏴‍☠️ Mencioname con tu pregunta sobre Blox Fruits, trades o valores 🍎⚔️")
        return

    user_id = message.author.id
    contexto_valores = obtener_contexto_valores(pregunta)

    mensajes = [{"role": "system", "content": SYSTEM_PROMPT}]
    if contexto_valores:
        mensajes.append({"role": "system", "content": contexto_valores})

    # Agregar únicamente la memoria de ESTE usuario
    mensajes.extend(list(user_memory[user_id]))
    mensajes.append({"role": "user", "content": pregunta})

    async with message.channel.typing():
        try:
            resp = groq_client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=mensajes,
                temperature=0.7,
                max_tokens=350,
            )
            respuesta = resp.choices[0].message.content.strip()

            # Guardar en la memoria aislada del usuario (pregunta + respuesta)
            user_memory[user_id].append({"role": "user", "content": pregunta})
            user_memory[user_id].append({"role": "assistant", "content": respuesta})

            await message.reply(respuesta)
        except Exception as e:
            print(f"Error Groq: {e}")
            await message.reply("⚠️ Se cruzó un Sea Beast y no pude responder ahora 🌊 Probá de nuevo o usá `!valor` / `!wiki`.")
