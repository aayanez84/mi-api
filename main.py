from fastapi import FastAPI, HTTPException
from database import SessionLocal, Tarea

app = FastAPI()

@app.post("/tareas")
def crear_tarea(titulo: str):
    db = SessionLocal()
    try:
        tarea = Tarea(titulo=titulo)
        db.add(tarea)
        db.commit()
        db.refresh(tarea)
        return tarea
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()

@app.get("/tareas")
def listar_tareas():
    db = SessionLocal()
    try:
        return db.query(Tarea).all()
    finally:
        db.close()

@app.put("/tareas/{id}")
def completar_tarea(id: int):
    db = SessionLocal()
    try:
        tarea = db.query(Tarea).filter(Tarea.id == id).first()
        if not tarea:
            raise HTTPException(status_code=404, detail="Tarea no encontrada")
        tarea.completada = 1
        db.commit()
        return {"mensaje": "Tarea completada"}
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()

@app.delete("/tareas/{id}")
def eliminar_tarea(id: int):
    db = SessionLocal()
    try:
        tarea = db.query(Tarea).filter(Tarea.id == id).first()
        if not tarea:
            raise HTTPException(status_code=404, detail="Tarea no encontrada")
        db.delete(tarea)
        db.commit()
        return {"mensaje": "Tarea eliminada"}
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()