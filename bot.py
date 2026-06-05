from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from dotenv import load_dotenv
import psycopg2
import os
import asyncio

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

TOKEN = os.getenv("TELEGRAM_TOKEN")

def get_db():
    return psycopg2.connect(
        host=os.getenv("DB_HOST"),
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        port=os.getenv("DB_PORT")
    )

def get_menu():
    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT nombre, precio FROM menu WHERE disponible = TRUE")
    items = cur.fetchall()
    cur.close()
    db.close()
    return {nombre: precio for nombre, precio in items}

def get_negocio():
    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT nombre, descripcion, owner_telegram_id FROM negocio LIMIT 1")
    row = cur.fetchone()
    cur.close()
    db.close()
    return row

pedidos = {}

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    negocio = get_negocio()
    nombre = negocio[0] if negocio else "Nuestro Negocio"
    descripcion = negocio[1] if negocio else ""
    teclado = [["📋 Ver Menú", "🛒 Mi Pedido"], ["✅ Confirmar Pedido", "❌ Cancelar"]]
    markup = ReplyKeyboardMarkup(teclado, resize_keyboard=True)
    await update.message.reply_text(
        f"👋 ¡Bienvenido a *{nombre}*!\n_{descripcion}_\n\n¿Qué deseas hacer?",
        reply_markup=markup,
        parse_mode="Markdown"
    )

async def manejar_mensaje(update: Update, context: ContextTypes.DEFAULT_TYPE):
    texto = update.message.text
    user_id = update.message.from_user.id
    username = update.message.from_user.username or "sin_usuario"
    MENU = get_menu()

    if texto == "📋 Ver Menú":
        menu_texto = "🍽️ *Nuestro Menú:*\n\n"
        for plato, precio in MENU.items():
            menu_texto += f"{plato} — ${precio:.2f}\n"
        menu_texto += "\n_Escribe el nombre del plato para agregarlo_"
        await update.message.reply_text(menu_texto, parse_mode="Markdown")

    elif texto == "🛒 Mi Pedido":
        if user_id not in pedidos or not pedidos[user_id]:
            await update.message.reply_text("Tu pedido está vacío.")
        else:
            resumen = "🛒 *Tu pedido:*\n\n"
            total = 0
            for plato, precio in pedidos[user_id]:
                resumen += f"• {plato} — ${precio:.2f}\n"
                total += precio
            resumen += f"\n*Total: ${total:.2f}*"
            await update.message.reply_text(resumen, parse_mode="Markdown")

    elif texto == "✅ Confirmar Pedido":
        if user_id not in pedidos or not pedidos[user_id]:
            await update.message.reply_text("No tienes nada en tu pedido.")
        else:
            total = 0
            db = get_db()
            cur = db.cursor()
            for plato, precio in pedidos[user_id]:
                cur.execute(
                    "INSERT INTO pedidos (user_id, username, plato, precio) VALUES (%s, %s, %s, %s)",
                    (user_id, username, plato, precio)
                )
                total += precio
            db.commit()
            cur.close()
            db.close()

            # Notificar al dueño
            negocio = get_negocio()
            owner_id = negocio[2] if negocio else None
            if owner_id:
                resumen_dueno = f"🔔 *Nuevo pedido de @{username}*\n\n"
                for plato, precio in pedidos[user_id]:
                    resumen_dueno += f"• {plato} — ${precio:.2f}\n"
                resumen_dueno += f"\n*Total: ${total:.2f}*"
                await context.bot.send_message(
                    chat_id=owner_id,
                    text=resumen_dueno,
                    parse_mode="Markdown"
                )

            pedidos[user_id] = []
            await update.message.reply_text(
                f"✅ ¡Pedido confirmado! Total: ${total:.2f}\n"
                "En breve nos comunicamos contigo. ¡Gracias!"
            )

    elif texto == "❌ Cancelar":
        pedidos[user_id] = []
        await update.message.reply_text("Pedido cancelado. ¿En qué más te puedo ayudar?")

    else:
        encontrado = False
        for plato, precio in MENU.items():
            if texto.lower() in plato.lower():
                if user_id not in pedidos:
                    pedidos[user_id] = []
                pedidos[user_id].append((plato, precio))
                await update.message.reply_text(f"✅ {plato} agregado a tu pedido.")
                encontrado = True
                break
        if not encontrado:
            await update.message.reply_text("No entendí. Usa el menú de opciones.")

async def ver_pedidos(update: Update, context: ContextTypes.DEFAULT_TYPE):
    negocio = get_negocio()
    owner_id = negocio[2] if negocio else None
    if update.message.from_user.id != owner_id:
        await update.message.reply_text("⛔ No tienes permiso para ver esto.")
        return
    try:
        db = get_db()
        cur = db.cursor()
        cur.execute("""
            SELECT username, plato, precio, estado, fecha 
            FROM pedidos ORDER BY fecha DESC LIMIT 20
        """)
        rows = cur.fetchall()
        cur.close()
        db.close()
        if not rows:
            await update.message.reply_text("No hay pedidos aún.")
            return
        texto = "📋 *Últimos pedidos:*\n\n"
        for username, plato, precio, estado, fecha in rows:
            texto += f"👤 @{username}\n"
            texto += f"🍽️ {plato} — ${precio:.2f}\n"
            texto += f"📌 {estado} | {fecha.strftime('%d/%m %H:%M')}\n\n"
        await update.message.reply_text(texto, parse_mode="Markdown")
    except Exception as e:
        await update.message.reply_text(f"Error: {e}")

async def agregar_plato(update: Update, context: ContextTypes.DEFAULT_TYPE):
    negocio = get_negocio()
    owner_id = negocio[2] if negocio else None
    if update.message.from_user.id != owner_id:
        await update.message.reply_text("⛔ No tienes permiso.")
        return
    try:
        args = context.args
        if len(args) < 2:
            await update.message.reply_text("Uso: /agregar <precio> <nombre del plato>\nEjemplo: /agregar 9.50 🍣 Sushi")
            return
        precio = float(args[0])
        nombre = " ".join(args[1:])
        db = get_db()
        cur = db.cursor()
        cur.execute("INSERT INTO menu (nombre, precio) VALUES (%s, %s)", (nombre, precio))
        db.commit()
        cur.close()
        db.close()
        await update.message.reply_text(f"✅ *{nombre}* agregado al menú por ${precio:.2f}", parse_mode="Markdown")
    except Exception as e:
        await update.message.reply_text(f"Error: {e}")

async def quitar_plato(update: Update, context: ContextTypes.DEFAULT_TYPE):
    negocio = get_negocio()
    owner_id = negocio[2] if negocio else None
    if update.message.from_user.id != owner_id:
        await update.message.reply_text("⛔ No tienes permiso.")
        return
    try:
        nombre = " ".join(context.args)
        db = get_db()
        cur = db.cursor()
        cur.execute("UPDATE menu SET disponible = FALSE WHERE nombre ILIKE %s", (f"%{nombre}%",))
        db.commit()
        cur.close()
        db.close()
        await update.message.reply_text(f"✅ Plato quitado del menú.")
    except Exception as e:
        await update.message.reply_text(f"Error: {e}")

async def post_init(application):
    from telegram import BotCommand, BotCommandScopeChat
    from telegram.ext import Application

    negocio = get_negocio()
    owner_id = negocio[2] if negocio else None

    # Comandos para clientes (todos)
    comandos_cliente = [
        BotCommand("start", "🏠 Inicio"),
    ]

    # Comandos para el dueño
    comandos_dueno = [
        BotCommand("start", "🏠 Inicio"),
        BotCommand("pedidos", "📋 Ver últimos pedidos"),
        BotCommand("agregar", "➕ Agregar plato al menú"),
        BotCommand("quitar", "❌ Quitar plato del menú"),
    ]

    # Comandos globales para clientes
    await application.bot.set_my_commands(comandos_cliente)

    # Comandos especiales solo para el dueño
    if owner_id:
        await application.bot.set_my_commands(
            comandos_dueno,
            scope=BotCommandScopeChat(chat_id=owner_id)
        )

def main():
    try:
        db = get_db()
        db.close()
        print("✅ Conexión a PostgreSQL exitosa")
    except Exception as e:
        print(f"❌ Error de conexión: {e}")

    app = Application.builder().token(TOKEN).post_init(post_init).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("pedidos", ver_pedidos))
    app.add_handler(CommandHandler("agregar", agregar_plato))
    app.add_handler(CommandHandler("quitar", quitar_plato))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, manejar_mensaje))
    print("🤖 Bot corriendo...")
    app.run_polling()

if __name__ == "__main__":
    main()