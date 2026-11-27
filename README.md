# Sistema Cooperadora - Escuela Secundaria 65

Sistema web para llevar las cuentas de la cooperadora escolar.

## Características

- **Pantalla inicial**: Saldos de cajas con Debe / Haber
- **Socios**: Alta con cargo, nombre, apellido, DNI, domicilio y celular
- **Administradora**: Genera claves automáticamente y se las entrega a los socios
- **Ingresos y Egresos**: Carga de movimientos por caja
- **Chat interno**: Avisos y tareas; los socios pueden responder
- **Calendario**: Eventos de la cooperadora
- **Timezone**: America/Argentina/Buenos_Aires

---

## Cómo correr en local

```bash
cd cooperadora_escuela_65
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Abrir: http://localhost:8000

**Usuario inicial:**
- Usuario: `admin`
- Clave: `admin123`

---

## Desplegar en Render (gratis)

### Opción recomendada: con Blueprint (PostgreSQL gratis)

1. Creá una cuenta en [https://render.com](https://render.com) (con GitHub).

2. Subí este proyecto a un repositorio de GitHub:
   ```bash
   git init
   git add .
   git commit -m "Sistema cooperadora ES 65"
   # Creá el repo en GitHub y después:
   git remote add origin https://github.com/TU_USUARIO/cooperadora-escuela-65.git
   git branch -M main
   git push -u origin main
   ```

3. En Render:
   - **New → Blueprint**
   - Conectá el repositorio de GitHub
   - Render detecta el archivo `render.yaml` y crea:
     - Un **Web Service** (gratis)
     - Una **PostgreSQL** (gratis)
   - Hacé clic en **Apply**

4. Esperá 2-5 minutos. Cuando diga **Live**, abrí la URL que te da Render  
   (ejemplo: `https://cooperadora-escuela-65.onrender.com`).

5. Ingresá con:
   - Usuario: `admin`
   - Clave: `admin123`
   - **Cambiá la clave del admin en cuanto puedas.**

### Opción manual (sin Blueprint)

1. **New → PostgreSQL** → plan Free → Create.
2. **New → Web Service**
   - Conectá el repo de GitHub
   - Runtime: Python 3
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Plan: Free
3. En **Environment** agregá:
   - `DATABASE_URL` → copiá el **Internal Database URL** de tu PostgreSQL
   - `SECRET_KEY` → generá una cadena larga (botón Generate)
4. Deploy.

### Importante sobre el plan Free de Render

- El servicio se **duerme** después de ~15 minutos sin uso. La primera visita puede tardar 30-60 segundos en despertar.
- La base PostgreSQL free tiene límite de horas. Si no se usa por mucho tiempo puede pausarse.
- Los datos **no se pierden** mientras la base esté activa (a diferencia de usar solo SQLite).

---

## Estructura del proyecto

```
cooperadora_escuela_65/
├── app/
│   ├── main.py          # Rutas y aplicación
│   ├── models.py        # Modelos de datos
│   ├── database.py      # Conexión (SQLite local / Postgres en Render)
│   ├── auth.py          # Autenticación y claves
│   ├── templates/       # Pantallas HTML
│   └── static/
├── data/                # SQLite local (se crea solo)
├── render.yaml          # Configuración para Render
├── requirements.txt
└── README.md
```
