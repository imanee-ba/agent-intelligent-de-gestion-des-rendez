"""Hospitâl Portal - complete role-based appointment management demo."""
from __future__ import annotations

import os
import base64
import io
import re
import secrets
import unicodedata
from pathlib import Path
from html import escape
import json
import sqlite3
import tempfile
from datetime import datetime, timedelta
from functools import wraps

from flask import Flask, flash, g, get_flashed_messages, redirect, render_template, render_template_string, request, session, url_for, send_file, abort
from werkzeug.security import check_password_hash, generate_password_hash
from appointment_service import migrate, create_request, decide, free_slots, STATUSES, PRIORITIES

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("HOSPITAL_SECRET_KEY") or secrets.token_hex(32)
DATABASE = os.getenv("HOSPITAL_DATABASE", os.path.join(tempfile.gettempdir(), "hospital-portal-v2.db"))
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
ROLE_LABELS = {"admin": "Administrateur", "doctor": "Médecin", "patient": "Patient", "secretaire": "Secrétaire"}

CSS = """<style>
:root{--navy:#08253d;--teal:#109b9a;--sky:#dff4f4;--blue:#2f68d8;--ink:#16334a;--muted:#6d8293;--line:#dbe7ef;--canvas:#f4f8fb;--white:#fff}*{box-sizing:border-box}body{margin:0;background:var(--canvas);color:var(--ink);font:16px Inter,Segoe UI,Arial,sans-serif}.top{height:78px;display:flex;align-items:center;justify-content:space-between;padding:0 clamp(24px,6vw,90px);background:#fff;border-bottom:1px solid var(--line)}.logo{font-size:1.4rem;font-weight:800;letter-spacing:-.04em}.logo i{font-style:normal;color:var(--teal);margin-right:7px}.nav{display:flex;align-items:center;gap:18px}.nav a{color:#456075;text-decoration:none;font-weight:650}.nav .primary,button{border:0;border-radius:9px;padding:11px 16px;background:linear-gradient(135deg,var(--teal),#0d7b92);color:#fff;font:inherit;font-weight:750;text-decoration:none;cursor:pointer;box-shadow:0 8px 17px #0b797528}.hero{padding:72px clamp(24px,8vw,130px);min-height:450px;background:radial-gradient(circle at 80% 20%,#cbf4f1 0,#cbf4f100 30%),linear-gradient(120deg,#08253d,#0d3e5a);color:#fff}.hero-grid{max-width:1260px;display:grid;grid-template-columns:1.2fr .8fr;gap:45px;margin:auto}.eyebrow{color:#7ee2d9;text-transform:uppercase;letter-spacing:.12em;font-size:.75rem;font-weight:800}.hero h1{font-size:clamp(2.3rem,5vw,4.4rem);line-height:1.02;letter-spacing:-.055em;margin:15px 0}.hero p{color:#c1d8e7;max-width:610px;line-height:1.65}.actions{display:flex;gap:12px;flex-wrap:wrap;margin-top:28px}.actions a{padding:13px 17px;border-radius:9px;text-decoration:none;font-weight:800}.actions .main{background:#fff;color:#0a6170}.actions .ghost{border:1px solid #81b7cc;color:#fff}.hero-card{align-self:center;padding:27px;border:1px solid #5590a4;background:#ffffff14;backdrop-filter:blur(8px);border-radius:18px}.hero-card strong{display:block;font-size:2.2rem}.hero-card p{margin:.3rem 0 1.2rem}.metrics{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}.metrics div{padding:12px;background:#ffffff13;border-radius:10px}.metrics b{display:block;color:#92e9e3;font-size:1.2rem}.shell{max-width:1260px;margin:auto;padding:44px 24px}.section-head{display:flex;justify-content:space-between;gap:20px;align-items:end;margin-bottom:20px}.section-head h2{font-size:1.8rem;margin:0;letter-spacing:-.04em}.section-head p{color:var(--muted);margin:5px 0}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:18px}.card,.panel{background:#fff;border:1px solid var(--line);border-radius:15px;box-shadow:0 12px 30px #23445b0c}.card{padding:22px}.card h3{margin:13px 0 5px}.card p{color:var(--muted);line-height:1.5;margin:0}.pill{display:inline-block;border-radius:99px;padding:6px 9px;background:#e7f7f5;color:#087978;font-size:.75rem;font-weight:800}.footer{padding:30px;text-align:center;color:var(--muted)}.auth{max-width:480px;margin:7vh auto;padding:0 20px}.panel{padding:27px}.panel h1{margin-top:0}.form label{display:block;font-size:.86rem;font-weight:750;margin:15px 0 6px}.form input,.form select,.form textarea{width:100%;padding:12px;border:1px solid #cbdbe5;border-radius:8px;background:#fbfdff;font:inherit}.form textarea{min-height:85px;resize:vertical}.form button{width:100%;margin-top:20px}.alert{padding:12px 14px;border-radius:8px;margin:13px 0;background:#e2f5f2;color:#08706f}.alert.error{background:#fde9eb;color:#a22c40}.app-layout{display:grid;grid-template-columns:245px 1fr;min-height:100vh}.sidebar{padding:28px 18px;background:linear-gradient(180deg,#08253d,#0b324e);color:#d0e1ea}.sidebar .logo{color:#fff;margin:3px 7px 34px}.sidebar a{display:block;padding:11px 12px;margin:4px 0;border-radius:8px;color:#c3d5df;text-decoration:none;font-size:.92rem;font-weight:650}.sidebar a:hover{background:#ffffff15;color:#fff}.sidebar .who{padding:13px;margin:25px 4px;background:#ffffff12;border-radius:10px;font-size:.8rem}.content{padding:38px clamp(24px,5vw,70px);max-width:1600px}.page-title{display:flex;justify-content:space-between;align-items:start;margin-bottom:26px}.page-title h1{margin:0;font-size:2rem;letter-spacing:-.05em}.page-title p{margin:7px 0;color:var(--muted)}.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;margin-bottom:20px}.stat{padding:20px;background:#fff;border:1px solid var(--line);border-radius:13px}.stat b{display:block;font-size:1.9rem}.stat span{color:var(--muted);font-size:.83rem}.two{display:grid;grid-template-columns:.8fr 1.4fr;gap:20px}.table{overflow:auto}.table table{width:100%;border-collapse:collapse}.table th{text-align:left;font-size:.72rem;color:#668095;text-transform:uppercase;letter-spacing:.06em;padding:0 8px 12px}.table td{padding:13px 8px;border-top:1px solid #e5edf2}.badge{font-size:.75rem;border-radius:99px;padding:5px 8px;background:#e5f5f1;color:#087573;font-weight:800}.badge.urgent{background:#ffe6e9;color:#b62d46}.badge.high{background:#fff2da;color:#a86409}.notice{padding:14px;border-radius:9px;background:#e5f5f1;color:#08706f;margin-bottom:18px}.notice.error{background:#fde9eb;color:#a22c40}@media(max-width:850px){.hero-grid,.two{grid-template-columns:1fr}.grid,.stats{grid-template-columns:1fr 1fr}.app-layout{grid-template-columns:1fr}.sidebar{padding:13px;display:flex;align-items:center;gap:8px;overflow:auto}.sidebar .logo{margin:0 12px 0 0;white-space:nowrap}.sidebar a{white-space:nowrap;margin:0}.sidebar .who{display:none}.content{padding:26px 18px}}@media(max-width:560px){.grid,.stats{grid-template-columns:1fr}.top{padding:0 18px}.nav a:not(.primary){display:none}.hero{padding:48px 24px}.page-title{display:block}}
</style>"""

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE, timeout=15)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

@app.teardown_appcontext
def close_db(_error=None):
    connection = g.pop("db", None)
    if connection:
        connection.close()

def setup():
    existing=bool(db().execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='users'").fetchone())
    db().executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, full_name TEXT NOT NULL, password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('admin','doctor','patient')));
    CREATE TABLE IF NOT EXISTS doctors(id INTEGER PRIMARY KEY, user_id INTEGER UNIQUE, name TEXT NOT NULL, specialty TEXT NOT NULL, starts TEXT NOT NULL, ends TEXT NOT NULL, FOREIGN KEY(user_id) REFERENCES users(id));
    CREATE TABLE IF NOT EXISTS patients(id INTEGER PRIMARY KEY, user_id INTEGER UNIQUE NOT NULL, name TEXT NOT NULL, phone TEXT NOT NULL, note TEXT, FOREIGN KEY(user_id) REFERENCES users(id));
    CREATE TABLE IF NOT EXISTS appointments(id INTEGER PRIMARY KEY, doctor_id INTEGER NOT NULL, patient_id INTEGER NOT NULL, starts_at TEXT NOT NULL, duration INTEGER NOT NULL DEFAULT 30, priority TEXT NOT NULL DEFAULT 'Normale', reason TEXT, status TEXT NOT NULL DEFAULT 'Confirmé', FOREIGN KEY(doctor_id) REFERENCES doctors(id), FOREIGN KEY(patient_id) REFERENCES patients(id));
    CREATE TABLE IF NOT EXISTS agent_logs(id INTEGER PRIMARY KEY, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, question TEXT NOT NULL, answer TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS doctor_requests(id INTEGER PRIMARY KEY, username TEXT COLLATE NOCASE UNIQUE NOT NULL, name TEXT NOT NULL, email TEXT COLLATE NOCASE UNIQUE NOT NULL, license TEXT COLLATE NOCASE UNIQUE NOT NULL, specialty TEXT NOT NULL, starts TEXT NOT NULL, ends TEXT NOT NULL, password_hash TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected')), created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, reviewed_at TEXT, reviewed_by INTEGER, doctor_id INTEGER, FOREIGN KEY(reviewed_by) REFERENCES users(id), FOREIGN KEY(doctor_id) REFERENCES doctors(id));
    """)
    db().execute("""CREATE TABLE IF NOT EXISTS personal_agent_logs(
        id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, question TEXT NOT NULL,
        answer TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id))""")
    if db().execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        create_demo_data()
    db().commit()
    migrate(db(),DATABASE,existing)

def create_demo_data():
    accounts = [("admin", "Administrateur", "admin", "admin123"), ("medecin", "Dr. Sara Amrani", "doctor", "medecin123"), ("patient", "Patient Démonstration", "patient", "patient123")]
    ids = {}
    for username, name, role, password in accounts:
        cursor = db().execute("INSERT INTO users(username,full_name,password_hash,role) VALUES(?,?,?,?)", (username, name, generate_password_hash(password), role))
        ids[username] = cursor.lastrowid
    doctor = db().execute("INSERT INTO doctors(user_id,name,specialty,starts,ends) VALUES(?,?,?,?,?)", (ids["medecin"], "Dr. Sara Amrani", "Cardiologie", "08:00", "17:00"))
    doctor_id = doctor.lastrowid
    patient = db().execute("INSERT INTO patients(user_id,name,phone,note) VALUES(?,?,?,?)", (ids["patient"], "Patient Démonstration", "0600000000", "Disponible après 10h"))
    patient_id = patient.lastrowid
    db().execute("INSERT INTO doctors(name,specialty,starts,ends) VALUES(?,?,?,?)", ("Dr. Karim El Fassi", "Neurologie", "09:00", "17:00"))
    start = datetime.combine(datetime.now().date() + timedelta(days=1), datetime.strptime("10:30", "%H:%M").time())
    db().execute("INSERT INTO appointments(doctor_id,patient_id,starts_at,duration,priority,reason) VALUES(?,?,?,?,?,?)", (doctor_id, patient_id, start.isoformat(timespec="minutes"), 30, "Normale", "Consultation de suivi"))

def user():
    identifier = session.get("user_id")
    return db().execute("SELECT * FROM users WHERE id=?", (identifier,)).fetchone() if identifier else None

def admin_agent_data():
    appointments = db().execute("SELECT a.*, d.specialty FROM appointments a JOIN doctors d ON d.id=a.doctor_id WHERE a.status='confirme' ORDER BY a.starts_at").fetchall()
    urgent = [item for item in appointments if item["priority"] == "Urgente"]
    return {"total": len(appointments), "urgent": urgent, "appointments": appointments}

def agent_summary(report):
    return {"rendez_vous_confirmes": report["total"], "urgences": len(report["urgent"]), "demandes_en_attente": db().execute("SELECT COUNT(*) FROM appointments WHERE status='en_attente'").fetchone()[0]}

def agent_urgent_queue(report):
    return [{"specialite": item["specialty"], "creneau": item["starts_at"], "priorite": item["priority"]} for item in report["urgent"][:12]]

def agent_capacity(_report):
    return [{"specialite": doctor["specialty"], "horaires": f"{escape(doctor['starts'])}–{escape(doctor['ends'])}"} for doctor in db().execute("SELECT * FROM doctors ORDER BY specialty").fetchall()]

def agent_policy(_report):
    return {"modification_automatique": False, "validation_humaine": True, "regle": "Le chatbot conseille ; seule la secrétaire confirme ou modifie les rendez-vous ; l’administration valide les inscriptions des médecins."}

AGENT_TOOLS = [
    {"type":"function","name":"planning_summary","description":"Synthèse chiffrée du planning. À utiliser pour toute vue globale.","parameters":{"type":"object","properties":{},"required":[],"additionalProperties":False},"strict":True},
    {"type":"function","name":"urgent_priority_queue","description":"File anonymisée des rendez-vous urgents, avec spécialité et créneau.","parameters":{"type":"object","properties":{},"required":[],"additionalProperties":False},"strict":True},
    {"type":"function","name":"available_capacity","description":"Horaires déclarés par spécialité. À utiliser pour une question de capacité.","parameters":{"type":"object","properties":{},"required":[],"additionalProperties":False},"strict":True},
    {"type":"function","name":"operational_policy","description":"Règles de sécurité et de validation humaine.","parameters":{"type":"object","properties":{},"required":[],"additionalProperties":False},"strict":True},
]

def execute_agent_tool(name, report):
    registry = {"planning_summary":agent_summary,"urgent_priority_queue":agent_urgent_queue,"available_capacity":agent_capacity,"operational_policy":agent_policy}
    return registry.get(name, lambda _: {"erreur":"outil non autorisé"})(report)

def ask_admin_agent(question):
    return ask_role_agent(question, "admin")


def ask_role_agent(question, role, account_id=None):
    from role_assistant import ROLE_INSTRUCTIONS, role_tools
    if question.strip().casefold().strip(" !?.") in {"bonjour", "salut", "bonsoir", "hello", "coucou"}:
        return "Bonjour ! Comment puis-je vous aider avec vos rendez-vous ?", None
    provider = os.getenv("LLM_PROVIDER", "groq").lower()
    key = os.getenv("GROQ_API_KEY") if provider == "groq" else os.getenv("OPENAI_API_KEY")

    if not key:
        return None, "Configurez la clé API du fournisseur LLM dans le terminal avant de lancer l’application."
    try:
        from openai import OpenAI
        client = OpenAI(api_key=key, base_url="https://api.groq.com/openai/v1") if provider == "groq" else OpenAI(api_key=key)
        model = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b") if provider == "groq" else os.getenv("OPENAI_MODEL", "gpt-6.2-astra")
        instructions = ("Tu es le superviseur multi-agents d’un portail hospitalier. Utilise les outils en interne avant de répondre. "
                        "Réponds en français avec au plus cinq recommandations administratives. N’invente pas de ressources, de personnel ni de disponibilité. "
                        "Ne fournis aucun diagnostic médical et ne modifies jamais un rendez-vous. Ne révèle aucune donnée identifiante de patient.")
        if role == "admin":
            tools = AGENT_TOOLS
            report = admin_agent_data()
            execute = lambda name: execute_agent_tool(name, report)
        else:
            instructions = ROLE_INSTRUCTIONS[role]
            tools, execute = role_tools(db(), role, account_id)
        items = [{"role":"user","content":question[:1000]}]
        for step in range(4):
            response = client.responses.create(model=model, instructions=instructions, tools=tools, input=items, tool_choice="auto")
            items.extend(response.output)
            calls = [item for item in response.output if item.type == "function_call"]
            if not calls:
                return response.output_text.strip(), None
            for call in calls:
                items.append({"type":"function_call_output","call_id":call.call_id,"output":json.dumps(execute(call.name), ensure_ascii=False)})
        return None, "Le chatbot a dépassé la limite d’étapes autorisées."
    except Exception:
        return None, "Le chatbot LLM est indisponible. Vérifiez la clé Groq, le modèle et la connexion Internet."

def roles(*allowed):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            current = user()
            if not current:
                return redirect(url_for("login"))
            if current["role"] not in allowed:
                flash("Accès non autorisé pour votre rôle.", "error")
                return redirect(url_for("portal"))
            return view(*args, **kwargs)
        return wrapped
    return decorator

def render(title, subtitle, body):
    current = user()
    messages = "".join(f'<div class="notice {category}">{text}</div>' for category, text in [])
    if not current:
        return render_template_string("<!doctype html><html lang='fr'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>{{css|safe}}</head><body>{{body|safe}}</body></html>", css=CSS, body=body)
    links = [("portal", "Vue d’ensemble")]
    if current["role"] == "admin": links += [("admin", "Administration"), ("admin_doctors", "Médecins"), ("admin_patients", "Patients"), ("admin_requests", "Demandes médecins"), ("admin_secretaries", "Secrétaires")]
    if current["role"] == "doctor": links += [("doctor_dashboard", "Mon agenda"), ("doctor_patients", "Mes patients")]
    if current["role"] == "patient": links += [("patient_dashboard", "Mes rendez-vous"), ("book", "Demander un rendez-vous")]
    if current["role"]=="secretaire": links += [("secretary_dashboard","Gestion des rendez-vous")]
    if current["role"] in ("doctor", "patient", "secretaire"):
        links.append(("personal_assistant", "Assistant IA"))
    nav = "".join(f'<a href="{url_for(endpoint)}">{label}</a>' for endpoint, label in links)
    flash_html = "".join(f'<div class="notice {escape(category)}">{escape(message)}</div>' for category, message in get_flashed_messages(with_categories=True))
    return render_template_string("""<!doctype html><html lang='fr'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>{{title}} · Hospitâl</title>{{css|safe}}</head><body><div class='app-layout'><aside class='sidebar'><div class='logo'><i>✚</i>Hospitâl</div>{{nav|safe}}<div class='who'><b>{{name}}</b><br>{{role}}</div><form method="post" action='{{url_for("logout")}}'><input type="hidden" name="_csrf" value="{{ csrf_token() }}"><button type="submit" style="background:transparent;box-shadow:none;padding:11px 12px;color:#c3d5df">Déconnexion</button></form></aside><main class='content'><div class='page-title'><div><h1>{{title}}</h1><p>{{subtitle}}</p></div></div>{{flash|safe}}{{body|safe}}</main></div></body></html>""", css=CSS, title=title, subtitle=subtitle, nav=nav, name=current["full_name"], role=ROLE_LABELS[current["role"]], flash=flash_html, body=body)

def csrf_token():
    return session.setdefault("_csrf", secrets.token_urlsafe(32))

app.jinja_env.globals["csrf_token"] = csrf_token


def check_csrf():
    token = session.get("_csrf", "")
    if not token or not secrets.compare_digest(token, request.form.get("_csrf", "")):
        abort(400, "Formulaire expiré. Rechargez la page.")


@app.before_request
def protect_writes():
    if request.method in ("POST","PUT","PATCH","DELETE"):
        check_csrf()

def normal_name(value):
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(c for c in value if not unicodedata.combining(c))
    value = re.sub(r"^(dr\.?|docteur)\s+", "", value.strip())
    return " ".join(value.split())


def doctor_exists(name, specialty):
    key = (normal_name(name), normal_name(specialty))
    return any((normal_name(d["name"]), normal_name(d["specialty"])) == key
               for d in db().execute("SELECT name,specialty FROM doctors UNION ALL SELECT name,specialty FROM doctor_requests"))


def username_taken(username, exclude_request=None):
    if db().execute("SELECT 1 FROM users WHERE username=? COLLATE NOCASE", (username,)).fetchone():
        return True
    return bool(db().execute("SELECT 1 FROM doctor_requests WHERE username=? COLLATE NOCASE AND id<>?",
                             (username, exclude_request or -1)).fetchone())


def validate_account(name, username, password):
    if not name.strip() or len(name)>120:
        raise ValueError("Renseignez un nom complet valide.")
    if not re.fullmatch(r"[A-Za-z0-9._@-]{3,80}", username):
        raise ValueError("Identifiant : de 3 à 80 caractères, lettres, chiffres, points ou tirets.")
    if not 8 <= len(password) <= 128:
        raise ValueError("Le mot de passe doit contenir de 8 à 128 caractères.")


def validate_hours(starts, ends):
    try:
        start = datetime.strptime(starts, "%H:%M")
        end = datetime.strptime(ends, "%H:%M")
        if end-start < timedelta(minutes=30):
            raise ValueError
    except ValueError:
        raise ValueError("La plage de consultation doit durer au moins 30 minutes.") from None


@app.get("/media/<name>")
def public_image(name):
    if name not in ("hero", "auth"):
        abort(404)
    file = Path(__file__).resolve().parent / "assets" / (name+".b64")
    if not file.is_file():
        abort(404)
    return send_file(io.BytesIO(base64.b64decode(file.read_text(encoding="ascii"))),
                     mimetype="image/png", max_age=86400)


@app.get("/")
def landing():
    doctors = db().execute("SELECT * FROM doctors ORDER BY specialty LIMIT 6").fetchall()
    count_doctors = db().execute("SELECT COUNT(*) FROM doctors").fetchone()[0]
    count_patients = db().execute("SELECT COUNT(*) FROM patients").fetchone()[0]
    return render_template("public.html", page="home", doctors=doctors,
                           count_doctors=count_doctors, count_patients=count_patients, current=user())


@app.route("/register", methods=["GET", "POST"])
def register():
    role = request.form.get("role", request.args.get("role", "patient"))
    if role not in ("patient", "doctor"):
        role = "patient"
    message = ""
    if request.method == "POST":
        check_csrf()
        name, username = (request.form.get(k, "").strip() for k in ("name", "username"))
        password = request.form.get("password", "")
        try:
            validate_account(name, username, password)
            if password != request.form.get("confirm", ""):
                raise ValueError("Les mots de passe ne correspondent pas.")
            db().execute("BEGIN IMMEDIATE")
            if username_taken(username):
                raise ValueError("Cet identifiant est déjà utilisé ou une demande existe.")
            if role == "doctor":
                email = request.form.get("email", "").strip().lower()
                license = request.form.get("license", "").strip().upper()
                specialty = request.form.get("specialty", "").strip()
                starts, ends = request.form.get("starts", ""), request.form.get("ends", "")
                if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or len(email)>180:
                    raise ValueError("Adresse e-mail professionnelle invalide.")
                if not re.fullmatch(r"[A-Z0-9 /-]{3,80}", license):
                    raise ValueError("Renseignez un numéro professionnel valide.")
                license = re.sub(r"\s+", "", license)
                if not specialty or len(specialty)>100:
                    raise ValueError("Renseignez une spécialité.")
                validate_hours(starts, ends)
                if doctor_exists(name, specialty) or db().execute("SELECT 1 FROM doctor_requests WHERE email=? OR license=?", (email,license)).fetchone():
                    raise ValueError("Ce médecin existe déjà ou a déjà soumis une demande.")
                db().execute("INSERT INTO doctor_requests(username,name,email,license,specialty,starts,ends,password_hash) VALUES(?,?,?,?,?,?,?,?)",
                             (username,name,email,license,specialty,starts,ends,generate_password_hash(password)))
                db().commit()
                flash("Votre demande a été envoyée à l’administrateur. Vous pourrez vous connecter après validation.", "success")
                return redirect(url_for("login"))
            phone = request.form.get("phone", "").strip()
            note = request.form.get("note", "").strip()
            if not phone or len(phone)>35 or len(note)>500:
                raise ValueError("Renseignez un téléphone valide et une contrainte de 500 caractères maximum.")
            cursor = db().execute("INSERT INTO users(username,full_name,password_hash,role) VALUES(?,?,?,?)",(username,name,generate_password_hash(password),"patient"))
            db().execute("INSERT INTO patients(user_id,name,phone,note) VALUES(?,?,?,?)",(cursor.lastrowid,name,phone,note))
            db().commit()
            session.clear()
            session["user_id"] = cursor.lastrowid
            return redirect(url_for("patient_dashboard"))
        except (ValueError, sqlite3.IntegrityError) as error:
            db().rollback()
            message = str(error) if isinstance(error, ValueError) else "Un compte ou une demande existe déjà."
    return render_template("public.html", page="register", role=role, message=message, current=user())


@app.route("/login", methods=["GET", "POST"])
def login():
    message = ""
    if request.method == "POST":
        check_csrf()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        record = db().execute("SELECT * FROM users WHERE username=? COLLATE NOCASE",(username,)).fetchone()
        if record and check_password_hash(record["password_hash"],password):
            session.clear()
            session["user_id"]=record["id"]
            return redirect(url_for("portal"))
        pending = db().execute("SELECT * FROM doctor_requests WHERE username=? COLLATE NOCASE",(username,)).fetchone()
        if pending and check_password_hash(pending["password_hash"],password):
            if pending["status"]=="pending":
                message="Votre demande est en attente de validation par l’administrateur."
            elif pending["status"]=="rejected":
                message="Votre demande a été refusée. Contactez l’administration."
            else:
                message="Compte indisponible. Contactez l’administration."
        else:
            message="Identifiant ou mot de passe incorrect."
    return render_template("public.html", page="login", message=message, current=user())


@app.get("/admin/requests")
@roles("admin")
def admin_requests():
    records=db().execute("SELECT id,username,name,email,license,specialty,starts,ends,status,created_at,reviewed_at FROM doctor_requests ORDER BY CASE status WHEN 'pending' THEN 0 ELSE 1 END, id DESC").fetchall()
    return render("Demandes de médecins", "Consultez les inscriptions professionnelles et décidez de leur activation.",
                  render_template("doctor_requests.html", records=records))


@app.post("/admin/requests/<int:request_id>/<action>")
@roles("admin")
def review_request(request_id, action):
    check_csrf()
    if action not in ("approve","reject"):
        abort(404)
    try:
        db().execute("BEGIN IMMEDIATE")
        item=db().execute("SELECT * FROM doctor_requests WHERE id=?",(request_id,)).fetchone()
        if not item or item["status"]!="pending":
            raise ValueError("Cette demande n’est plus en attente.")
        if action=="approve":
            if username_taken(item["username"], request_id):
                raise ValueError("Un compte utilise déjà cet identifiant.")
            if any((normal_name(d["name"]),normal_name(d["specialty"]))==(normal_name(item["name"]),normal_name(item["specialty"]))
                   for d in db().execute("SELECT name,specialty FROM doctors")):
                raise ValueError("Ce médecin figure déjà dans le répertoire.")
            cur=db().execute("INSERT INTO users(username,full_name,password_hash,role) VALUES(?,?,?,?)",
                             (item["username"],item["name"],item["password_hash"],"doctor"))
            doctor=db().execute("INSERT INTO doctors(user_id,name,specialty,starts,ends) VALUES(?,?,?,?,?)",
                                (cur.lastrowid,item["name"],item["specialty"],item["starts"],item["ends"]))
            db().execute("UPDATE doctor_requests SET status='approved',reviewed_at=CURRENT_TIMESTAMP,reviewed_by=?,doctor_id=? WHERE id=?",
                         (user()["id"],doctor.lastrowid,request_id))
            flash("Demande acceptée. Le médecin peut désormais se connecter.", "success")
        else:
            db().execute("UPDATE doctor_requests SET status='rejected',reviewed_at=CURRENT_TIMESTAMP,reviewed_by=? WHERE id=?",(user()["id"],request_id))
            flash("Demande refusée.", "success")
        db().commit()
    except (ValueError,sqlite3.IntegrityError) as error:
        db().rollback()
        flash(str(error) if isinstance(error,ValueError) else "Un compte existe déjà.", "error")
    return redirect(url_for("admin_requests"))


@app.post("/logout")
def logout():
    session.clear(); return redirect(url_for("landing"))

@app.get("/portal")
@roles("admin", "doctor", "patient", "secretaire")
def portal():
    current = user()
    return redirect(url_for({"admin":"admin", "doctor":"doctor_dashboard", "patient":"patient_dashboard","secretaire":"secretary_dashboard"}[current["role"]]))

@app.route("/admin", methods=["GET", "POST"])
@roles("admin")
def admin():
    if request.method == "POST":
        check_csrf()
        name, specialty, username = (request.form.get(k, "").strip() for k in ("name","specialty","username"))
        password=request.form.get("password","")
        starts,ends=request.form.get("starts",""),request.form.get("ends","")
        try:
            validate_account(name,username,password)
            validate_hours(starts,ends)
            if not specialty or len(specialty)>100:
                raise ValueError("Spécialité invalide.")
            db().execute("BEGIN IMMEDIATE")
            if username_taken(username) or doctor_exists(name,specialty):
                raise ValueError("Ce médecin existe déjà ou une demande est enregistrée.")
            cur=db().execute("INSERT INTO users(username,full_name,password_hash,role) VALUES(?,?,?,?)",(username,name,generate_password_hash(password),"doctor"))
            db().execute("INSERT INTO doctors(user_id,name,specialty,starts,ends) VALUES(?,?,?,?,?)",(cur.lastrowid,name,specialty,starts,ends))
            db().commit()
            flash("Médecin enregistré avec son compte.")
        except (ValueError,sqlite3.IntegrityError) as error:
            db().rollback()
            flash(str(error) if isinstance(error,ValueError) else "Un compte existe déjà.","error")
        return redirect(url_for("admin"))
    stats = [db().execute("SELECT COUNT(*) FROM doctors").fetchone()[0], db().execute("SELECT COUNT(*) FROM patients").fetchone()[0], db().execute("SELECT COUNT(*) FROM appointments WHERE status='confirme'").fetchone()[0], db().execute("SELECT COUNT(*) FROM appointments WHERE priority='Urgente' AND status='confirme'").fetchone()[0]]
    labels = ["Médecins enregistrés", "Patients inscrits", "Rendez-vous confirmés", "Priorités urgentes"]
    pending_count=db().execute("SELECT COUNT(*) FROM doctor_requests WHERE status='pending'").fetchone()[0]
    cards = "".join(f"<article class='stat'><b>{value}</b><span>{label}</span></article>" for value, label in zip(stats, labels))
    form = f"""<section class='panel form'><h2>Enregistrer un médecin</h2><form method='post'><input type='hidden' name='_csrf' value='{csrf_token()}' ><label>Nom complet<input name='name' required></label><label>Spécialité<input name='specialty' required></label><div class='two'><label>Disponible de<input name='starts' type='time' value='08:00'></label><label>à<input name='ends' type='time' value='17:00'></label></div><label>Identifiant du médecin<input name='username' required></label><label>Mot de passe initial<input name='password' type='password' minlength='8' required></label><button>Créer le compte médecin</button></form></section>"""
    logs = db().execute("SELECT * FROM agent_logs ORDER BY id DESC LIMIT 4").fetchall()[::-1]
    history = "".join(f"<div style='padding:9px 0;border-bottom:1px solid #e6eef3'><b>Admin :</b> {escape(entry['question'])}<br><span class='muted'><b>Agent :</b> {escape(entry['answer'])}</span></div>" for entry in logs) or "<p class='muted'>Posez une première question à l’assistant.</p>"
    chat = f"""<section class='panel form' style='margin-top:20px'><h2>✦ Assistant multi-agents</h2><p class='muted'>Analyse des urgences, capacité et règles de validation. Le chatbot ne modifie aucune donnée.</p><div style='max-height:230px;overflow:auto;margin-bottom:12px'>{history}</div><form method='post' action='{url_for('admin_agent_chat')}'><input type='hidden' name='_csrf' value='{csrf_token()}'><label>Question administrative<textarea name='question' maxlength='1000' required placeholder='Quelles urgences doivent être priorisées aujourd’hui ?'></textarea></label><button>Analyser le planning</button></form></section>"""
    return render("Administration", "Pilotez les comptes, médecins, patients et rendez-vous.", f"<section class='stats'>{cards}</section><section class='two'>{form}<section class='panel'><h2>Demandes d’inscription</h2><p class='muted'>{pending_count} demande(s) de médecins en attente de validation.</p><p><a class='primary' href='{url_for('admin_requests')}'>Examiner les demandes</a></p></section></section>{chat}")

@app.post("/admin/agent-chat")
@roles("admin")
def admin_agent_chat():
    question = request.form.get("question", "").strip()
    if not question or len(question)>1000:
        flash("Écrivez une question pour l’assistant.", "error")
        return redirect(url_for("admin"))
    answer, error = ask_admin_agent(question)
    if error:
        flash(error, "error")
    else:
        db().execute("INSERT INTO agent_logs(question,answer) VALUES(?,?)", (question, answer))
        db().commit()
        flash("Analyse du chatbot terminée.")
    return redirect(url_for("admin"))

@app.get("/admin/doctors")
@roles("admin")
def admin_doctors():
    records = db().execute("SELECT * FROM doctors ORDER BY specialty,name").fetchall()
    rows = "".join(f"<tr><td>{escape(d['name'])}</td><td>{escape(d['specialty'])}</td><td>{escape(d['starts'])} - {escape(d['ends'])}</td></tr>" for d in records)
    return render("Médecins", "Répertoire et disponibilités médicales.", f"<section class='panel table'><table><thead><tr><th>Médecin</th><th>Spécialité</th><th>Horaires</th></tr></thead><tbody>{rows}</tbody></table></section>")

@app.get("/admin/patients")
@roles("admin")
def admin_patients():
    records = db().execute("SELECT * FROM patients ORDER BY name").fetchall()
    rows = "".join(f"<tr><td>{escape(p['name'])}</td><td>{escape(p['phone'])}</td><td>{escape(p['note'] or '—')}</td></tr>" for p in records)
    return render("Patients", "Suivi administratif des patients inscrits.", f"<section class='panel table'><table><thead><tr><th>Patient</th><th>Téléphone</th><th>Contrainte</th></tr></thead><tbody>{rows}</tbody></table></section>")

@app.route("/doctor", methods=["GET", "POST"])
@roles("doctor")
def doctor_dashboard():
    doctor = db().execute("SELECT * FROM doctors WHERE user_id=?", (user()["id"],)).fetchone()
    if request.method == "POST":
        starts,ends=request.form.get("starts",""),request.form.get("ends","")
        try:
            validate_hours(starts,ends)
            db().execute("BEGIN IMMEDIATE")
            blocked=db().execute("SELECT 1 FROM appointments WHERE doctor_id=? AND status='confirme' AND datetime(starts_at)>=datetime('now','localtime') AND (time(starts_at)<time(?) OR time(datetime(starts_at,'+'||duration||' minutes'))>time(?))",(doctor["id"],starts,ends)).fetchone()
            if blocked: raise ValueError("Ces horaires excluent une consultation confirmée. Contactez le secrétariat.")
            db().execute("UPDATE doctors SET starts=?,ends=? WHERE id=?",(starts,ends,doctor["id"]))
            db().commit(); flash("Vos horaires sont enregistrés.")
        except (ValueError,sqlite3.Error) as e:
            db().rollback(); flash(str(e) if isinstance(e,ValueError) else "Modification impossible.","error")
        return redirect(url_for("doctor_dashboard"))
    appointments = db().execute("SELECT a.*,p.name patient,p.phone,p.note FROM appointments a JOIN patients p ON p.id=a.patient_id WHERE a.doctor_id=? AND a.status='confirme' ORDER BY a.starts_at", (doctor["id"],)).fetchall()
    rows = "".join(f"<tr><td>{a['starts_at'].replace('T',' · ')}</td><td>{escape(a['patient'])}<br><small>{escape(a['phone'])}</small></td><td>{escape(a['reason'] or '—')}</td><td><span class='badge'>{escape(a['priority'])}</span></td></tr>" for a in appointments)
    form = f"<section class='panel form'><h2>Mes horaires</h2><form method='post'><input type='hidden' name='_csrf' value='{csrf_token()}'><label>Début<input type='time' name='starts' value='{escape(doctor['starts'])}'></label><label>Fin<input type='time' name='ends' value='{escape(doctor['ends'])}'></label><button>Mettre à jour</button></form></section>"
    return render("Mon agenda", f"{doctor['specialty']} · Organisez vos disponibilités et consultez vos patients.", f"<section class='two'>{form}<section class='panel table'><h2>Mes consultations</h2><table><thead><tr><th>Créneau</th><th>Patient</th><th>Motif</th><th>Priorité</th></tr></thead><tbody>{rows or '<tr><td colspan=4>Aucun rendez-vous.</td></tr>'}</tbody></table></section></section>")

@app.get("/doctor/patients")
@roles("doctor")
def doctor_patients():
    doctor = db().execute("SELECT id FROM doctors WHERE user_id=?", (user()["id"],)).fetchone()
    patients = db().execute("SELECT DISTINCT p.* FROM patients p JOIN appointments a ON a.patient_id=p.id WHERE a.doctor_id=? AND a.status='confirme' ORDER BY p.name", (doctor["id"],)).fetchall()
    rows = "".join(f"<tr><td>{escape(p['name'])}</td><td>{escape(p['phone'])}</td><td>{escape(p['note'] or '—')}</td></tr>" for p in patients)
    return render("Mes patients", "Patients ayant un rendez-vous dans votre agenda.", f"<section class='panel table'><table><thead><tr><th>Patient</th><th>Téléphone</th><th>Remarque</th></tr></thead><tbody>{rows or '<tr><td colspan=3>Aucun patient.</td></tr>'}</tbody></table></section>")

@app.get("/patient")
@roles("patient")
def patient_dashboard():
    appointments=db().execute("""SELECT a.*,d.name AS doctor FROM appointments a
      JOIN patients p ON p.id=a.patient_id LEFT JOIN doctors d ON d.id=a.doctor_id
      WHERE p.user_id=? ORDER BY a.id DESC""",(user()["id"],)).fetchall()
    return render("Mes rendez-vous","Suivez vos demandes et les décisions du secrétariat.",
        render_template("patient_requests.html",appointments=appointments,statuses=STATUSES))

@app.route("/patient/book",methods=["GET","POST"])
@roles("patient")
def book():
    patient=db().execute("SELECT id FROM patients WHERE user_id=?",(user()["id"],)).fetchone()
    specialties=db().execute("SELECT DISTINCT specialty FROM doctors ORDER BY specialty").fetchall()
    if request.method=="POST":
        try:
            create_request(db(),patient["id"],request.form.get("specialty",""),request.form.get("available_from",""),request.form.get("available_until",""),request.form.get("reason","").strip())
            db().commit(); flash("Votre demande a été transmise au secrétariat.")
            return redirect(url_for("patient_dashboard"))
        except (ValueError,sqlite3.Error) as e:
            db().rollback(); flash(str(e) if isinstance(e,ValueError) else "Impossible d’envoyer la demande.","error")
    return render("Demander un rendez-vous","Indiquez votre spécialité et votre plage de disponibilité.",
        render_template("patient_request_form.html",specialties=specialties))

@app.route("/admin/secretaries",methods=["GET","POST"])
@roles("admin")
def admin_secretaries():
    if request.method=="POST":
        name,username=(request.form.get(k,"").strip() for k in ("name","username"))
        password=request.form.get("password","")
        try:
            validate_account(name,username,password)
            db().execute("BEGIN IMMEDIATE")
            if username_taken(username): raise ValueError("Cet identifiant est déjà utilisé.")
            db().execute("INSERT INTO users(username,full_name,password_hash,role) VALUES(?,?,?,'secretaire')",(username,name,generate_password_hash(password)))
            db().commit(); flash("Compte secrétaire créé.")
        except (ValueError,sqlite3.Error) as e:
            db().rollback(); flash(str(e) if isinstance(e,ValueError) else "Création impossible.","error")
        return redirect(url_for("admin_secretaries"))
    records=db().execute("SELECT username,full_name FROM users WHERE role='secretaire' ORDER BY full_name").fetchall()
    return render("Secrétaires","Créez et consultez les comptes du secrétariat.",render_template("admin_secretaries.html",records=records))

@app.get("/secretary")
@roles("secretaire")
def secretary_dashboard():
    status=request.args.get("status","en_attente")
    if status not in (*STATUSES,"all"): status="en_attente"
    records=db().execute("""SELECT a.*,p.name AS patient,d.name AS doctor FROM appointments a JOIN patients p ON p.id=a.patient_id
        LEFT JOIN doctors d ON d.id=a.doctor_id WHERE (?='all' OR a.status=?)
        ORDER BY CASE a.priority WHEN 'Urgente' THEN 0 WHEN 'Haute' THEN 1 ELSE 2 END,a.id DESC""",(status,status)).fetchall()
    doctors=db().execute("SELECT id,name,specialty FROM doctors ORDER BY name").fetchall()
    counts={row["status"]:row["n"] for row in db().execute("SELECT status,count(*) n FROM appointments GROUP BY status")}
    suggestions={row["id"]:free_slots(db(),row) for row in records if row["status"]=="en_attente"}
    return render("Secrétariat","Traitez les demandes et gérez le planning.",render_template("secretary_dashboard.html",records=records,doctors=doctors,statuses=STATUSES,priorities=PRIORITIES,counts=counts,status=status,suggestions=suggestions))

@app.post("/secretary/appointments/<int:appointment_id>/<action>")
@roles("secretaire")
def secretary_decision(appointment_id,action):
    try:
        decide(db(),appointment_id,user()["id"],action,request.form.get("doctor_id",type=int),request.form.get("starts_at"),request.form.get("priority","Normale"),request.form.get("note","").strip())
        flash({"confirm":"Rendez-vous confirmé.","modify":"Rendez-vous modifié.","reject":"Demande refusée.","cancel":"Rendez-vous annulé.","priority":"Priorité administrative enregistrée."}[action])
    except (ValueError,sqlite3.Error) as e:
        flash(str(e) if isinstance(e,ValueError) else ("Ce créneau chevauche un rendez-vous confirmé." if "appointment_overlap" in str(e) else "Opération indisponible, réessayez."),"error")
    return redirect(url_for("secretary_dashboard",status="all"))

@app.route("/assistant", methods=["GET", "POST"])
@roles("patient", "doctor", "secretaire")
def personal_assistant():
    current = user()
    account_id, role = current["id"], current["role"]
    if request.method == "POST":
        check_csrf()
        question = request.form.get("question", "").strip()
        if not question or len(question) > 1000:
            flash("Saisissez une question de 1 à 1000 caractères.", "error")
        else:
            answer, error = ask_role_agent(question, role, account_id)
            if error:
                flash(error, "error")
            elif answer:
                db().execute("INSERT INTO personal_agent_logs(user_id,question,answer) VALUES(?,?,?)", (account_id, question, answer))
                db().commit()
            else:
                flash("L'assistant a renvoyé une réponse vide. Réessayez.", "error")
        return redirect(url_for("personal_assistant"))
    history = db().execute("SELECT question,answer FROM personal_agent_logs WHERE user_id=? ORDER BY id DESC LIMIT 12", (account_id,)).fetchall()[::-1]
    body = render_template("personal_assistant.html", role=role, history=history)
    return render("Assistant IA", "Votre assistant personnel de gestion des rendez-vous.", body)


with app.app_context(): setup()
if __name__ == "__main__": app.run(host='127.0.0.1', debug=False, port=5001)
