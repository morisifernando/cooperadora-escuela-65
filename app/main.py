from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Depends, Form, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import init_db, get_db, engine
from app.models import Socio, Caja, Movimiento, TipoMovimiento, Mensaje, EventoCalendario
from app.auth import (
    get_password_hash,
    authenticate_user,
    create_access_token,
    get_current_user,
    get_current_admin,
    generate_simple_password,
)
from datetime import timedelta
from zoneinfo import ZoneInfo

TZ_AR = ZoneInfo("America/Argentina/Buenos_Aires")

BASE_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Al iniciar: crear tablas y usuario admin por defecto si no existe
    init_db()
    db = next(get_db())
    try:
        admin = db.query(Socio).filter(Socio.username == "admin").first()
        if not admin:
            admin = Socio(
                username="admin",
                password_hash=get_password_hash("admin123"),
                cargo="Administradora",
                nombre="Administradora",
                apellido="Cooperadora",
                dni="00000000",
                domicilio="Escuela Secundaria 65",
                celular="",
                es_admin=True,
            )
            db.add(admin)
            # Caja principal por defecto
            caja = Caja(nombre="Caja Principal", descripcion="Caja general de la cooperadora", saldo_inicial=0.0)
            db.add(caja)
            db.commit()
            print("✅ Usuario admin creado (usuario: admin / clave: admin123)")
            print("✅ Caja Principal creada")
    finally:
        db.close()
    yield


app = FastAPI(
    title="Cooperadora Escuela Secundaria 65",
    description="Sistema de cuentas y gestión de la cooperadora",
    version="0.1.0",
    lifespan=lifespan,
)

# Archivos estáticos y templates
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")


# ---------- RUTAS PÚBLICAS ----------

@app.get("/", response_class=HTMLResponse)
async def root(request: Request):
    return RedirectResponse(url="/login", status_code=302)


@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request, "error": None})


@app.post("/login")
async def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    user = authenticate_user(db, username, password)
    if not user:
        return templates.TemplateResponse(
            "login.html",
            {"request": request, "error": "Usuario o clave incorrectos"},
            status_code=400,
        )
    token = create_access_token(data={"sub": user.username})
    response = RedirectResponse(url="/dashboard", status_code=303)
    response.set_cookie(
        key="access_token",
        value=f"Bearer {token}",
        httponly=True,
        max_age=60 * 60 * 12,
        samesite="lax",
    )
    return response


@app.get("/logout")
async def logout():
    response = RedirectResponse(url="/login", status_code=303)
    response.delete_cookie("access_token")
    return response


# ---------- DASHBOARD (primera pantalla: saldos) ----------

@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(
    request: Request,
    current_user: Socio = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cajas = db.query(Caja).filter(Caja.activa == True).all()
    
    # Totales generales
    total_debe = 0.0
    total_haber = 0.0
    for caja in cajas:
        for m in caja.movimientos:
            total_debe += m.debe
            total_haber += m.haber

    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "user": current_user,
            "cajas": cajas,
            "total_debe": round(total_debe, 2),
            "total_haber": round(total_haber, 2),
            "saldo_total": round(total_debe - total_haber, 2),
        },
    )


# ---------- SOCIOS (solo admin) ----------

@app.get("/socios", response_class=HTMLResponse)
async def listar_socios(
    request: Request,
    current_user: Socio = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    socios = db.query(Socio).order_by(Socio.apellido, Socio.nombre).all()
    return templates.TemplateResponse(
        "socios.html",
        {"request": request, "user": current_user, "socios": socios},
    )


@app.get("/socios/nuevo", response_class=HTMLResponse)
async def nuevo_socio_form(
    request: Request,
    current_user: Socio = Depends(get_current_admin),
):
    return templates.TemplateResponse(
        "socio_form.html",
        {"request": request, "user": current_user, "socio": None, "clave_generada": None},
    )


@app.post("/socios/nuevo")
async def crear_socio(
    request: Request,
    cargo: str = Form(""),
    nombre: str = Form(...),
    apellido: str = Form(...),
    dni: str = Form(...),
    domicilio: str = Form(""),
    celular: str = Form(""),
    current_user: Socio = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    # Generar username a partir del DNI o apellido
    username = f"socio_{dni}"
    if db.query(Socio).filter(Socio.username == username).first():
        username = f"{apellido.lower()}_{dni[-4:]}"

    clave = generate_simple_password(8)
    socio = Socio(
        username=username,
        password_hash=get_password_hash(clave),
        cargo=cargo,
        nombre=nombre,
        apellido=apellido,
        dni=dni,
        domicilio=domicilio,
        celular=celular,
        es_admin=False,
    )
    db.add(socio)
    db.commit()
    db.refresh(socio)

    return templates.TemplateResponse(
        "socio_form.html",
        {
            "request": request,
            "user": current_user,
            "socio": socio,
            "clave_generada": clave,  # Mostrar la clave UNA sola vez para que la admin se la pase
            "exito": True,
        },
    )


# ---------- MOVIMIENTOS (ingresos / egresos) ----------

@app.get("/movimientos", response_class=HTMLResponse)
async def listar_movimientos(
    request: Request,
    current_user: Socio = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    movimientos = (
        db.query(Movimiento)
        .order_by(Movimiento.fecha.desc())
        .limit(100)
        .all()
    )
    cajas = db.query(Caja).filter(Caja.activa == True).all()
    return templates.TemplateResponse(
        "movimientos.html",
        {
            "request": request,
            "user": current_user,
            "movimientos": movimientos,
            "cajas": cajas,
        },
    )


@app.post("/movimientos/nuevo")
async def crear_movimiento(
    request: Request,
    caja_id: int = Form(...),
    tipo: str = Form(...),
    monto: float = Form(...),
    concepto: str = Form(...),
    observaciones: str = Form(""),
    current_user: Socio = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tipo_enum = TipoMovimiento.INGRESO if tipo == "ingreso" else TipoMovimiento.EGRESO
    debe = monto if tipo_enum == TipoMovimiento.INGRESO else 0.0
    haber = monto if tipo_enum == TipoMovimiento.EGRESO else 0.0

    mov = Movimiento(
        caja_id=caja_id,
        usuario_id=current_user.id,
        tipo=tipo_enum,
        monto=monto,
        concepto=concepto,
        observaciones=observaciones,
        debe=debe,
        haber=haber,
    )
    db.add(mov)
    db.commit()
    return RedirectResponse(url="/movimientos", status_code=303)


# ---------- CHAT / MENSAJES ----------

@app.get("/chat", response_class=HTMLResponse)
async def chat(
    request: Request,
    current_user: Socio = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Mensajes dirigidos al usuario o generales + los que él envió
    mensajes = (
        db.query(Mensaje)
        .filter(
            (Mensaje.destinatario_id == current_user.id)
            | (Mensaje.destinatario_id == None)
            | (Mensaje.remitente_id == current_user.id)
        )
        .order_by(Mensaje.created_at.desc())
        .limit(50)
        .all()
    )
    socios = db.query(Socio).filter(Socio.activo == True, Socio.id != current_user.id).all()
    return templates.TemplateResponse(
        "chat.html",
        {
            "request": request,
            "user": current_user,
            "mensajes": mensajes,
            "socios": socios,
        },
    )


@app.post("/chat/enviar")
async def enviar_mensaje(
    request: Request,
    contenido: str = Form(...),
    asunto: str = Form(""),
    destinatario_id: int | None = Form(None),
    requiere_respuesta: bool = Form(False),
    current_user: Socio = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Solo admin puede enviar a todos o requerir respuesta
    if not current_user.es_admin and (destinatario_id is None or requiere_respuesta):
        destinatario_id = None  # socios solo pueden escribir a admin? Por ahora permitimos

    msg = Mensaje(
        remitente_id=current_user.id,
        destinatario_id=destinatario_id if destinatario_id else None,
        asunto=asunto or "Sin asunto",
        contenido=contenido,
        requiere_respuesta=requiere_respuesta if current_user.es_admin else False,
    )
    db.add(msg)
    db.commit()
    return RedirectResponse(url="/chat", status_code=303)


# ---------- CALENDARIO ----------

@app.get("/calendario", response_class=HTMLResponse)
async def calendario(
    request: Request,
    current_user: Socio = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    eventos = db.query(EventoCalendario).order_by(EventoCalendario.fecha_inicio).all()
    return templates.TemplateResponse(
        "calendario.html",
        {"request": request, "user": current_user, "eventos": eventos},
    )


@app.post("/calendario/nuevo")
async def crear_evento(
    request: Request,
    titulo: str = Form(...),
    descripcion: str = Form(""),
    fecha_inicio: str = Form(...),
    current_user: Socio = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    from datetime import datetime
    try:
        fi = datetime.fromisoformat(fecha_inicio).replace(tzinfo=TZ_AR)
    except ValueError:
        fi = datetime.now(TZ_AR)

    evento = EventoCalendario(
        titulo=titulo,
        descripcion=descripcion,
        fecha_inicio=fi,
        creado_por_id=current_user.id,
    )
    db.add(evento)
    db.commit()
    return RedirectResponse(url="/calendario", status_code=303)


# Para correr: uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
