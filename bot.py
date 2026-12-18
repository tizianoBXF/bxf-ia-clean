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
