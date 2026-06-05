from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
import psycopg2
from dotenv import load_dotenv
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

app = FastAPI()
templates = Jinja2Templates(directory="templates")

def get_db():
    return psycopg2.connect(
        host=os.getenv("DB_HOST"),
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        port=os.getenv("DB_PORT")
    )

@app.get("/panel", response_class=HTMLResponse)
def dashboard(request: Request):
    db = get_db()
    cur = db.cursor()

    cur.execute("SELECT COUNT(*) FROM pedidos WHERE DATE(fecha) = CURRENT_DATE")
    total_pedidos = cur.fetchone()[0]

    cur.execute("SELECT COALESCE(SUM(precio), 0) FROM pedidos WHERE DATE(fecha) = CURRENT_DATE")
    total_ventas = round(cur.fetchone()[0], 2)

    cur.execute("SELECT COUNT(*) FROM pedidos WHERE estado = 'pendiente'")
    pendientes = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM menu WHERE disponible = TRUE")
    total_platos = cur.fetchone()[0]

    cur.execute("""
        SELECT id, username, plato, precio, estado, 
        TO_CHAR(fecha, 'HH24:MI') as fecha
        FROM pedidos ORDER BY fecha DESC LIMIT 20
    """)
    rows = cur.fetchall()
    pedidos = [
        {"id": r[0], "username": r[1], "plato": r[2],
         "precio": r[3], "estado": r[4], "fecha": r[5]}
        for r in rows
    ]
    cur.close()
    db.close()

    return templates.TemplateResponse(
    request=request,
    name="dashboard.html",
    context={
        "total_pedidos": total_pedidos,
        "total_ventas": total_ventas,
        "pendientes": pendientes,
        "total_platos": total_platos,
        "pedidos": pedidos
        }
    )

@app.get("/panel/completar/{id}")
def completar_pedido(id: int):
    db = get_db()
    cur = db.cursor()
    cur.execute("UPDATE pedidos SET estado = 'completado' WHERE id = %s", (id,))
    db.commit()
    cur.close()
    db.close()
    return RedirectResponse("/panel", status_code=302)

@app.get("/panel/menu", response_class=HTMLResponse)
def ver_menu(request: Request):
    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT id, nombre, precio, disponible FROM menu ORDER BY id")
    rows = cur.fetchall()
    menu = [{"id": r[0], "nombre": r[1], "precio": r[2], "disponible": r[3]} for r in rows]
    cur.close()
    db.close()
    
    return templates.TemplateResponse(
    request=request,
    name="menu.html",
    context={"menu": menu}
)

@app.post("/panel/menu/agregar")
def agregar_plato(nombre: str = Form(...), precio: float = Form(...)):
    db = get_db()
    cur = db.cursor()
    cur.execute("INSERT INTO menu (nombre, precio) VALUES (%s, %s)", (nombre, precio))
    db.commit()
    cur.close()
    db.close()
    return RedirectResponse("/panel/menu", status_code=302)

@app.get("/panel/menu/quitar/{id}")
def quitar_plato(id: int):
    db = get_db()
    cur = db.cursor()
    cur.execute("UPDATE menu SET disponible = FALSE WHERE id = %s", (id,))
    db.commit()
    cur.close()
    db.close()
    return RedirectResponse("/panel/menu", status_code=302)

@app.get("/panel/menu/activar/{id}")
def activar_plato(id: int):
    db = get_db()
    cur = db.cursor()
    cur.execute("UPDATE menu SET disponible = TRUE WHERE id = %s", (id,))
    db.commit()
    cur.close()
    db.close()
    return RedirectResponse("/panel/menu", status_code=302)