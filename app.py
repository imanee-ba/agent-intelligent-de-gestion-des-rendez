from __future__ import annotations

import sqlite3
import os
import tempfile
import json
from functools import wraps
from html import escape
from datetime import datetime, timedelta
from flask import Flask, g, redirect, render_template_string, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = "demo-hospital-secret"
# Some Windows installations protect Documents from application writes. The
# temporary directory is always writable and keeps the SQLite database local.
DB_FILE = os.path.join(tempfile.gettempdir(), "hospital-rendezvous.db")

STYLE = """
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f7fb;color:#1c2938;font:15px Segoe UI,Arial,sans-serif}.side{position:fixed;width:235px;inset:0 auto 0 0;padding:30px 18px;background:#10233a;color:#dce8f6}.brand{font-size:23px;font-weight:800;color:white;margin-bottom:4px}.sub{font-size:12px;color:#94a9bf;margin-bottom:30px}nav a{display:block;padding:11px 12px;margin:3px 0;color:#c3d1df;text-decoration:none;border-radius:7px}nav a:hover{color:#fff;background:#203955}.note{position:absolute;bottom:25px;left:18px;right:18px;background:#1c3551;padding:12px;border-radius:8px;font-size:12px;line-height:1.5}main{margin-left:235px;padding:36px max(30px,5vw)}h1{font-size:28px;margin:0}h2{margin:0 0 17px;font-size:17px}header p,.muted{color:#68788b}.head{display:flex;justify-content:space-between;align-items:start;margin-bottom:25px}.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:15px;margin-bottom:20px}.card,.panel{border:1px solid #e1e8f0;background:white;border-radius:11px;box-shadow:0 3px 11px #23354b0c}.card{padding:19px}.card strong{display:block;font-size:27px;margin-bottom:7px}.card span{font-size:13px;color:#68788b}.panel{padding:21px}.grid{display:grid;grid-template-columns:minmax(280px,.8fr) minmax(420px,1.5fr);gap:20px}.form label{display:block;margin-bottom:13px;font-weight:650;font-size:13px}.form input,.form select,.form textarea,.filters input,.filters select{width:100%;display:block;margin-top:6px;padding:10px;border:1px solid #cad7e4;border-radius:7px;font:inherit;background:#fff}.form textarea{min-height:74px;resize:vertical}.two{display:grid;grid-template-columns:1fr 1fr;gap:11px}button,.button{background:#2368f2;color:white;border:0;border-radius:7px;padding:10px 14px;text-decoration:none;font:inherit;font-weight:650;cursor:pointer}table{border-collapse:collapse;width:100%;text-align:left}th{font-size:11px;letter-spacing:.4px;text-transform:uppercase;color:#758499;padding:0 8px 11px}td{padding:11px 8px;border-top:1px solid #e5ebf1}.table{overflow:auto}.badge{display:inline-block;padding:4px 8px;border-radius:20px;font-size:12px;font-weight:700;background:#e2f3e9;color:#157551}.badge.Haute{background:#fff0d9;color:#ad6614}.badge.Urgente{background:#fde5e5;color:#a13c3c}.flash{padding:12px 15px;margin-bottom:17px;border-radius:8px;background:#e2f3e9;color:#156b49}.flash.error{background:#fce9e9;color:#963838}.filters{display:flex;gap:12px;align-items:end}.filters label{flex:1;font-size:13px;font-weight:650}.slots{display:flex;flex-wrap:wrap;gap:10px}.slots span{padding:10px 15px;border-radius:7px;background:#e8efff;color:#2056bd;font-weight:700}.cancel{background:none;color:#ae3c3c;padding:0}.empty{color:#6c7b8d;padding:10px 0}@media(max-width:850px){.side{position:static;width:auto;padding:18px}.note{display:none}.sub{display:none}nav{display:flex;overflow:auto}nav a{white-space:nowrap;padding:7px}main{margin:0;padding:24px 16px}.stats,.grid{grid-template-columns:1fr 1fr}.grid .form{grid-column:1/-1}}@media(max-width:520px){.stats,.grid{grid-template-columns:1fr}.head{display:block}.filters{flex-wrap:wrap}.two{grid-template-columns:1fr}}
</style>
"""

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_FILE)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(error=None):
    connection = g.pop("db", None)
    if connection:
        connection.close()

def seed_demo_data():
    """Load a local, fully fictitious dataset when the application is brand new."""
    try:
        with open("demo_data.json", encoding="utf-8") as stream:
            dataset = json.load(stream)
    except (OSError, json.JSONDecodeError):
        return
    doctor_ids, patient_ids = [], []
    for doctor in dataset["doctors"]:
        cursor = db().execute("INSERT INTO doctors(name, specialty, starts, ends) VALUES(?, ?, ?, ?)", (doctor["name"], doctor["specialty"], doctor["starts"], doctor["ends"]))
        doctor_ids.append(cursor.lastrowid)
    for patient in dataset["patients"]:
        cursor = db().execute("INSERT INTO patients(name, phone, note) VALUES(?, ?, ?)", (patient["name"], patient["phone"], patient["note"]))
        patient_ids.append(cursor.lastrowid)
    for appointment in dataset["appointments"]:
        start = datetime.combine(datetime.now().date() + timedelta(days=appointment["days_from_today"]), datetime.strptime(appointment["time"], "%H:%M").time())
        db().execute("INSERT INTO appointments(doctor_id, patient_id, starts_at, duration, priority, reason) VALUES(?, ?, ?, ?, ?, ?)", (doctor_ids[appointment["doctor"]], patient_ids[appointment["patient"]], start.isoformat(timespec="minutes"), appointment["duration"], appointment["priority"], appointment["reason"]))

def seed_demo_users():
    """Local accounts for classroom demonstration only; replace them in production."""
    accounts = [
        ("admin", "Administrateur", "admin", "admin123"),
        ("secretaire", "Secrétaire d’accueil", "secretaire", "secret123"),
        ("medecin", "Médecin de démonstration", "medecin", "medecin123"),
        ("patient", "Patient de démonstration", "patient", "patient123"),
    ]
    for username, full_name, role, password in accounts:
        db().execute("INSERT INTO users(username, full_name, role, password_hash) VALUES(?, ?, ?, ?)", (username, full_name, role, generate_password_hash(password)))

def setup():
    db().executescript("""
    CREATE TABLE IF NOT EXISTS doctors(id INTEGER PRIMARY KEY, name TEXT NOT NULL, specialty TEXT NOT NULL, starts TEXT NOT NULL, ends TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS patients(id INTEGER PRIMARY KEY, name TEXT NOT NULL, phone TEXT NOT NULL, note TEXT);
    CREATE TABLE IF NOT EXISTS appointments(id INTEGER PRIMARY KEY, doctor_id INTEGER NOT NULL, patient_id INTEGER NOT NULL, starts_at TEXT NOT NULL, duration INTEGER NOT NULL, priority TEXT NOT NULL, reason TEXT, status TEXT NOT NULL DEFAULT 'Confirmé');
    CREATE TABLE IF NOT EXISTS agent_runs(id INTEGER PRIMARY KEY, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, report TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS llm_advice(id INTEGER PRIMARY KEY, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, question TEXT NOT NULL, answer TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS agent_events(id INTEGER PRIMARY KEY, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, agent TEXT NOT NULL, tool_name TEXT NOT NULL, details TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS chat_messages(id INTEGER PRIMARY KEY, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, role TEXT NOT NULL, content TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE, full_name TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('admin', 'secretaire', 'medecin', 'patient')), password_hash TEXT NOT NULL);
    """)
    if db().execute("SELECT COUNT(*) FROM doctors").fetchone()[0] == 0 and db().execute("SELECT COUNT(*) FROM patients").fetchone()[0] == 0 and db().execute("SELECT COUNT(*) FROM appointments").fetchone()[0] == 0:
        seed_demo_data()
    if db().execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        seed_demo_users()
    db().commit()

ROLE_LABELS = {"admin": "Administrateur", "secretaire": "Secrétaire", "medecin": "Médecin", "patient": "Patient"}

def current_user():
    user_id = session.get("user_id")
    return db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone() if user_id else None

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped

def roles_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = current_user()
            if not user:
                return redirect(url_for("login"))
            if user["role"] not in roles:
                return redirect(url_for("home", access="denied"))
            return view(*args, **kwargs)
        return wrapped
    return decorator

@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user():
        return redirect(url_for("home"))
    message = ""
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = db().execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            return redirect(url_for("home"))
        message = "Identifiant ou mot de passe incorrect."
    return render_template_string("""<!doctype html><html lang=\"fr\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><title>Connexion · Hospitâl</title>{{ style|safe }}</head><body><main style=\"margin:0;max-width:440px;padding:8vh 24px\"><section class=\"panel form\"><div class=\"brand\" style=\"color:#10233a\">✚ Hospitâl</div><p class=\"muted\">Connexion sécurisée de démonstration</p>{% if message %}<div class=\"flash error\">{{ message }}</div>{% endif %}<form method=\"post\"><label>Identifiant<input name=\"username\" required autofocus></label><label>Mot de passe<input name=\"password\" type=\"password\" required></label><button style=\"width:100%\">Se connecter</button></form></section></main></body></html>""", style=STYLE, message=message)

@app.get("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

def layout(title, subtitle, content, message="", error=False):
    user = current_user()
    links = [("home", "Tableau de bord")]
    if user and user["role"] in {"admin", "secretaire"}:
        links += [("appointments", "Rendez-vous"), ("suggestions", "Créneaux suggérés"), ("agents", "Agents & automatisation"), ("doctors", "Médecins"), ("patients", "Patients")]
    nav = "".join(f'<a href="{url_for(endpoint)}">{label}</a>' for endpoint, label in links)
    if user:
        nav += f'<a href="{url_for("logout")}">Déconnexion · {ROLE_LABELS[user["role"]]}</a>'
    notice = f'<div class="flash {"error" if error else ""}">{message}</div>' if message else ""
    return render_template_string("""<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{{ title }} · Hospitâl</title>{{ style|safe }}</head><body><aside class="side"><div class="brand">✚ Hospitâl</div><div class="sub">Gestion intelligente</div><nav>{{ nav|safe }}</nav><div class="note">Chaque réservation est contrôlée contre les conflits médecin, patient et disponibilité.</div></aside><main><header class="head"><div><h1>{{ title }}</h1><p>{{ subtitle }}</p></div></header>{{ notice|safe }}{{ content|safe }}</main></body></html>""", title=title, subtitle=subtitle, style=STYLE, nav=nav, notice=notice, content=content)

def table(headers, rows):
    head = "".join(f"<th>{h}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{v}</td>" for v in row) + "</tr>" for row in rows)
    return f'<div class="table"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>' if rows else '<p class="empty">Aucune donnée pour le moment.</p>'

def conflict(doctor_id, patient_id, start, duration):
    end = start + timedelta(minutes=duration)
    rows = db().execute("SELECT a.*,d.name doctor,p.name patient FROM appointments a JOIN doctors d ON d.id=a.doctor_id JOIN patients p ON p.id=a.patient_id WHERE a.status!='Annulé' AND (a.doctor_id=? OR a.patient_id=?)", (doctor_id, patient_id)).fetchall()
    for row in rows:
        old_start = datetime.fromisoformat(row["starts_at"])
        old_end = old_start + timedelta(minutes=row["duration"])
        if start < old_end and old_start < end:
            return f"Conflit : {'le médecin' if row['doctor_id'] == doctor_id else 'le patient'} est déjà réservé à {old_start:%d/%m à %H:%M}."

@app.get("/")
@login_required
def home():
    user = current_user()
    if user["role"] in {"medecin", "patient"}:
        role_title = ROLE_LABELS[user["role"]]
        content = f'<section class="panel"><h2>Bonjour, {escape(user["full_name"])}</h2><p class="muted">Votre espace {role_title.lower()} est prêt. Dans cette version de démonstration, le planning détaillé est réservé à l’administration et au secrétariat.</p></section>'
        return layout("Espace personnel", "Accès restreint selon votre rôle.", content, "Accès aux données opérationnelles limité par votre rôle." if request.args.get("access") == "denied" else "", request.args.get("access") == "denied")
    today = datetime.now().date().isoformat()
    stats = [db().execute("SELECT COUNT(*) FROM appointments WHERE date(starts_at)=? AND status!='Annulé'", (today,)).fetchone()[0], db().execute("SELECT COUNT(*) FROM doctors").fetchone()[0], db().execute("SELECT COUNT(*) FROM patients").fetchone()[0], db().execute("SELECT COUNT(*) FROM appointments WHERE priority='Urgente' AND status!='Annulé'").fetchone()[0]]
    appts = db().execute("SELECT a.*,d.name doctor,d.specialty,p.name patient FROM appointments a JOIN doctors d ON d.id=a.doctor_id JOIN patients p ON p.id=a.patient_id WHERE a.status!='Annulé' ORDER BY CASE a.priority WHEN 'Urgente' THEN 1 WHEN 'Haute' THEN 2 ELSE 3 END,a.starts_at LIMIT 8").fetchall()
    cards = ''.join(f'<div class="card"><strong>{n}</strong><span>{label}</span></div>' for n,label in zip(stats,["Rendez-vous aujourd'hui","Médecins actifs","Patients enregistrés","Priorités urgentes"]))
    rows = [(a['starts_at'].replace('T',' · '),a['patient'],a['doctor'],a['specialty'],f'<span class="badge {a["priority"]}">{a["priority"]}</span>') for a in appts]
    messages = db().execute("SELECT * FROM chat_messages ORDER BY id DESC LIMIT 8").fetchall()[::-1]
    chat_history = "".join(f'<div style="margin:9px 0;padding:10px 12px;border-radius:8px;background:{"#e8efff" if message["role"] == "user" else "#f4f7fb"}"><strong>{"Vous" if message["role"] == "user" else "Assistant"}</strong><br>{escape(message["content"]).replace(chr(10), "<br>")}</div>' for message in messages) or '<p class="empty">Bonjour ! Posez une question administrative sur le planning.</p>'
    notice = "Réponse générée par le chatbot." if request.args.get("chat") == "ok" else ("Le chatbot LLM est indisponible. Vérifiez la configuration Groq ou OpenAI." if request.args.get("chat") == "error" else "")
    content = f'''<section class="stats">{cards}</section><section class="panel"><h2>Prochains rendez-vous</h2>{table(["Créneau","Patient","Médecin","Spécialité","Priorité"],rows)}</section><aside style="position:fixed;right:24px;bottom:24px;z-index:10;width:350px;max-width:calc(100vw - 32px);padding:16px;background:#fff;border:1px solid #dce5f0;border-radius:12px;box-shadow:0 12px 30px #12203335"><h2 style="margin-bottom:6px">✦ Mini assistant</h2><p class="muted" style="font-size:12px;margin:0 0 10px">Urgences, priorités et créneaux. Sans modification automatique.</p><div style="max-height:220px;overflow:auto;margin-bottom:10px">{chat_history}</div><form method="post" action="{url_for('dashboard_chat')}"><textarea name="question" maxlength="1000" required placeholder="Posez votre question…" style="width:100%;min-height:58px;padding:9px;border:1px solid #cad7e4;border-radius:7px;font:inherit;resize:vertical"></textarea><button style="margin-top:8px;width:100%">Envoyer</button></form></aside>'''
    return layout("Tableau de bord", "Vue consolidée des rendez-vous et des priorités.", content, notice, request.args.get("chat") == "error")

@app.post("/dashboard/chat")
@roles_required("admin", "secretaire")
def dashboard_chat():
    question = request.form.get("question", "").strip()
    if not question:
        return redirect(url_for("home", chat="error"))
    normalized = question.lower().strip(" .,!?:;")
    if normalized in {"bonjour", "salut", "bonsoir", "hello"}:
        answer = "Bonjour ! Je suis l’assistant intelligent de planification hospitalière. Je peux vous aider à analyser les urgences, priorités, créneaux libres et conflits de rendez-vous."
    else:
        answer, error = ask_planning_llm(question, agent_report())
        if error:
            return redirect(url_for("home", chat="error"))
    db().execute("INSERT INTO chat_messages(role, content) VALUES(?, ?)", ("user", question))
    db().execute("INSERT INTO chat_messages(role, content) VALUES(?, ?)", ("assistant", answer))
    db().commit()
    return redirect(url_for("home", chat="ok"))

@app.route("/doctors", methods=["GET","POST"])
@roles_required("admin", "secretaire")
def doctors():
    message = ""
    if request.method == "POST":
        name,specialty,start,end = (request.form.get(k,"").strip() for k in ("name","specialty","starts","ends"))
        if not name or not specialty or not start or not end or start >= end: message = "Renseignez un médecin, une spécialité et des horaires valides."
        else: db().execute("INSERT INTO doctors(name,specialty,starts,ends) VALUES(?,?,?,?)",(name,specialty,start,end)); db().commit(); return redirect(url_for("doctors"))
    rows = [(d['name'],d['specialty'],f"{d['starts']} – {d['ends']}") for d in db().execute("SELECT * FROM doctors ORDER BY specialty,name")]
    form = '''<form method="post" class="panel form"><h2>Ajouter un médecin</h2><label>Nom complet<input name="name" required placeholder="Dr. Amina El Idrissi"></label><label>Spécialité<input name="specialty" required placeholder="Cardiologie"></label><div class="two"><label>Disponible de<input type="time" name="starts" value="08:00" required></label><label>à<input type="time" name="ends" value="17:00" required></label></div><button>Enregistrer</button></form>'''
    return layout("Médecins", "Spécialités et plages de disponibilité.", f'<section class="grid">{form}<section class="panel"><h2>Répertoire</h2>{table(["Médecin","Spécialité","Horaires"],rows)}</section></section>', message, bool(message))

@app.route("/patients", methods=["GET","POST"])
@roles_required("admin", "secretaire")
def patients():
    message = ""
    if request.method == "POST":
        name,phone,note = (request.form.get(k,"").strip() for k in ("name","phone","note"))
        if not name or not phone: message = "Le nom et le téléphone sont obligatoires."
        else: db().execute("INSERT INTO patients(name,phone,note) VALUES(?,?,?)",(name,phone,note)); db().commit(); return redirect(url_for("patients"))
    rows = [(p['name'],p['phone'],p['note'] or '—') for p in db().execute("SELECT * FROM patients ORDER BY name")]
    form = '''<form method="post" class="panel form"><h2>Ajouter un patient</h2><label>Nom complet<input name="name" required></label><label>Téléphone<input name="phone" required placeholder="06 00 00 00 00"></label><label>Contrainte / remarque<textarea name="note" placeholder="Indisponible le matin, transport…"></textarea></label><button>Enregistrer</button></form>'''
    return layout("Patients", "Contraintes utiles à la planification.", f'<section class="grid">{form}<section class="panel"><h2>Répertoire</h2>{table(["Patient","Téléphone","Contrainte"],rows)}</section></section>', message, bool(message))

@app.route("/appointments", methods=["GET","POST"])
def appointments():
    message = ""; error = False
    doctors_list = db().execute("SELECT * FROM doctors ORDER BY specialty,name").fetchall(); patients_list = db().execute("SELECT * FROM patients ORDER BY name").fetchall()
    if request.method == "POST":
        try:
            doctor_id=int(request.form['doctor_id']); patient_id=int(request.form['patient_id']); start=datetime.fromisoformat(request.form['starts_at']); duration=int(request.form['duration']); priority=request.form['priority']
            doctor=db().execute("SELECT * FROM doctors WHERE id=?",(doctor_id,)).fetchone()
            open_at=datetime.combine(start.date(),datetime.strptime(doctor['starts'],'%H:%M').time()); close_at=datetime.combine(start.date(),datetime.strptime(doctor['ends'],'%H:%M').time())
            message = conflict(doctor_id,patient_id,start,duration) or (f"Créneau hors disponibilité : {doctor['starts']}–{doctor['ends']}." if start < open_at or start+timedelta(minutes=duration)>close_at else "")
            if not message: db().execute("INSERT INTO appointments(doctor_id,patient_id,starts_at,duration,priority,reason) VALUES(?,?,?,?,?,?)",(doctor_id,patient_id,start.isoformat(timespec='minutes'),duration,priority,request.form.get('reason','').strip())); db().commit(); return redirect(url_for('appointments'))
            error=True
        except (ValueError,TypeError,KeyError,AttributeError): message="Les informations du rendez-vous sont invalides."; error=True
    doctor_options=''.join(f'<option value="{d["id"]}">{d["name"]} — {d["specialty"]}</option>' for d in doctors_list); patient_options=''.join(f'<option value="{p["id"]}">{p["name"]}</option>' for p in patients_list)
    form=f'''<form method="post" class="panel form"><h2>Planifier</h2><label>Médecin<select name="doctor_id" required><option value="">Sélectionner…</option>{doctor_options}</select></label><label>Patient<select name="patient_id" required><option value="">Sélectionner…</option>{patient_options}</select></label><label>Date et heure<input type="datetime-local" name="starts_at" required></label><div class="two"><label>Durée<select name="duration"><option value="15">15 min</option><option value="30" selected>30 min</option><option value="45">45 min</option><option value="60">60 min</option></select></label><label>Priorité<select name="priority"><option>Normale</option><option>Haute</option><option>Urgente</option></select></label></div><label>Motif<textarea name="reason"></textarea></label><button>Vérifier et planifier</button></form>'''
    appts=db().execute("SELECT a.*,d.name doctor,d.specialty,p.name patient FROM appointments a JOIN doctors d ON d.id=a.doctor_id JOIN patients p ON p.id=a.patient_id ORDER BY a.starts_at DESC").fetchall()
    rows=[(a['starts_at'].replace('T',' · ')+f'<small>{a["duration"]} min</small>',a['patient'],a['doctor']+f'<small>{a["specialty"]}</small>',f'<span class="badge {a["priority"]}">{a["priority"]}</span>',a['status'],'' if a['status']=='Annulé' else f'<form method="post" action="/appointments/{a["id"]}/cancel"><button class="cancel">Annuler</button></form>') for a in appts]
    return layout("Rendez-vous", "La réservation est bloquée en cas de conflit médecin ou patient.", f'<section class="grid">{form}<section class="panel"><h2>Historique des réservations</h2>{table(["Créneau","Patient","Médecin","Priorité","État",""],rows)}</section></section>', message, error)

@app.post("/appointments/<int:appointment_id>/cancel")
def cancel(appointment_id):
    db().execute("UPDATE appointments SET status='Annulé' WHERE id=?",(appointment_id,)); db().commit(); return redirect(url_for('appointments'))

@app.get("/suggestions")
def suggestions():
    doctors_list=db().execute("SELECT * FROM doctors ORDER BY specialty,name").fetchall(); selected_id=request.args.get('doctor_id',type=int); date_text=request.args.get('date') or datetime.now().date().isoformat(); slots=[]; selected=None
    if selected_id:
        selected=db().execute("SELECT * FROM doctors WHERE id=?",(selected_id,)).fetchone()
        if selected:
            current=datetime.combine(datetime.fromisoformat(date_text).date(),datetime.strptime(selected['starts'],'%H:%M').time()); close=datetime.combine(current.date(),datetime.strptime(selected['ends'],'%H:%M').time())
            while current+timedelta(minutes=30)<=close:
                if not conflict(selected_id,-1,current,30): slots.append(current.strftime('%H:%M'))
                current+=timedelta(minutes=30)
    options=''.join(f'<option value="{d["id"]}" {"selected" if d["id"]==selected_id else ""}>{d["name"]} — {d["specialty"]}</option>' for d in doctors_list)
    content=f'''<section class="panel"><form class="filters"><label>Médecin<select name="doctor_id" required><option value="">Sélectionner…</option>{options}</select></label><label>Date<input type="date" name="date" value="{date_text}"></label><button>Rechercher</button></form></section>'''
    if selected: content+=f'<section class="panel" style="margin-top:20px"><h2>{selected["name"]} <span class="muted">· {selected["specialty"]}</span></h2><div class="slots">{"".join(f"<span>{slot}</span>" for slot in slots) or "<p class=empty>Aucun créneau libre.</p>"}</div></section>'
    return layout("Créneaux suggérés", "Créneaux libres calculés à partir des disponibilités et réservations existantes.",content)

def agent_report():
    """Analyse non destructive du planning par l'agent autonome."""
    active = db().execute("SELECT a.*, d.name AS doctor, d.specialty AS specialty, p.name AS patient FROM appointments a JOIN doctors d ON d.id=a.doctor_id JOIN patients p ON p.id=a.patient_id WHERE a.status != 'Annulé' ORDER BY a.starts_at").fetchall()
    urgent = [item for item in active if item["priority"] == "Urgente"]
    conflicts = []
    for index, first in enumerate(active):
        first_start = datetime.fromisoformat(first["starts_at"])
        first_end = first_start + timedelta(minutes=first["duration"])
        for second in active[index + 1:]:
            if first["doctor_id"] != second["doctor_id"] and first["patient_id"] != second["patient_id"]:
                continue
            second_start = datetime.fromisoformat(second["starts_at"])
            second_end = second_start + timedelta(minutes=second["duration"])
            if first_start < second_end and second_start < first_end:
                conflicts.append(f"{first['doctor']} : chevauchement le {first_start:%d/%m à %H:%M}")
    return {"total": len(active), "urgent": urgent, "conflicts": conflicts, "active": active}

def record_agent_event(agent, tool_name, details):
    """Shared audit log: all entries are deliberately free of patient identifiers."""
    db().execute("INSERT INTO agent_events(agent, tool_name, details) VALUES(?, ?, ?)", (agent, tool_name, details[:1000]))
    db().commit()

def planning_summary(report):
    return {"rendez_vous_actifs": report["total"], "urgences": len(report["urgent"]), "conflits": len(report["conflicts"])}

def priority_queue(report):
    ranked = sorted(report["active"], key=lambda item: ({"Urgente": 0, "Haute": 1, "Normale": 2}.get(item["priority"], 3), item["starts_at"]))
    return [{"specialite": item["specialty"], "creneau": item["starts_at"], "priorite": item["priority"], "duree_minutes": item["duration"]} for item in ranked[:12]]

def available_capacity():
    """Capacity worker: suggest the first three 30-minute slots per doctor, without names."""
    day = datetime.now().date()
    results = []
    for doctor in db().execute("SELECT * FROM doctors ORDER BY specialty, id").fetchall():
        current = datetime.combine(day, datetime.strptime(doctor["starts"], "%H:%M").time())
        closes = datetime.combine(day, datetime.strptime(doctor["ends"], "%H:%M").time())
        slots = []
        while current + timedelta(minutes=30) <= closes and len(slots) < 3:
            if not conflict(doctor["id"], -1, current, 30):
                slots.append(current.strftime("%Y-%m-%d %H:%M"))
            current += timedelta(minutes=30)
        results.append({"medecin_anonyme": f"medecin_{doctor['id']}", "specialite": doctor["specialty"], "premiers_creneaux_libres": slots})
    return results

def validate_policy(report):
    return {"modification_automatique_autorisee": False, "validation_humaine_requise": True, "conflits_detectes": len(report["conflicts"]), "regle": "L’agent peut proposer et expliquer, jamais réserver, déplacer ou annuler."}

TOOL_REGISTRY = [
    {"type": "function", "name": "get_planning_summary", "description": "Retourne le nombre de rendez-vous actifs, urgences et conflits. À utiliser pour une synthèse globale.", "parameters": {"type": "object", "properties": {}, "required": [], "additionalProperties": False}, "strict": True},
    {"type": "function", "name": "get_priority_queue", "description": "Retourne une file de rendez-vous anonymisée, ordonnée par priorité puis créneau. À utiliser pour organiser les urgences.", "parameters": {"type": "object", "properties": {}, "required": [], "additionalProperties": False}, "strict": True},
    {"type": "function", "name": "find_available_capacity", "description": "Retourne les premiers créneaux libres anonymisés par spécialité. À utiliser pour discuter de capacité ou de report.", "parameters": {"type": "object", "properties": {}, "required": [], "additionalProperties": False}, "strict": True},
    {"type": "function", "name": "validate_operational_policy", "description": "Retourne les contraintes de sécurité et de validation humaine. À utiliser avant toute proposition opérationnelle.", "parameters": {"type": "object", "properties": {}, "required": [], "additionalProperties": False}, "strict": True},
]

def execute_tool(tool_name, report):
    """Tool executor: a closed registry prevents the LLM from invoking arbitrary code."""
    workers = {
        "get_planning_summary": ("agent_superviseur", planning_summary),
        "get_priority_queue": ("agent_priorisation", priority_queue),
        "find_available_capacity": ("agent_capacite", lambda _: available_capacity()),
        "validate_operational_policy": ("agent_validateur", validate_policy),
    }
    if tool_name not in workers:
        return {"erreur": "Outil non autorisé."}
    agent, handler = workers[tool_name]
    result = handler(report)
    record_agent_event(agent, tool_name, "Outil exécuté en lecture seule.")
    return result

def get_llm_client():
    """Select an OpenAI-compatible provider without storing credentials in code."""
    from openai import OpenAI
    provider = os.getenv("LLM_PROVIDER", "openai").lower()
    if provider == "groq":
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            return None, None, "La clé GROQ_API_KEY n’est pas configurée."
        return OpenAI(api_key=api_key, base_url="https://api.groq.com/openai/v1"), os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"), None
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None, None, "La clé OPENAI_API_KEY n’est pas configurée."
    return OpenAI(api_key=api_key), os.getenv("OPENAI_MODEL", "gpt-6.2-astra"), None

def ask_planning_llm(question, report):
    """Supervisor loop: the LLM selects approved tools, observes results, then answers."""
    instructions = ("Tu es le superviseur d’une équipe d’agents de planification hospitalière. "
                    "Pour répondre, appelle les outils nécessaires en interne, puis rédige au plus cinq recommandations administratives en français. "
                    "N’écris jamais qu’un utilisateur doit appeler un outil : utilise-le toi-même et présente uniquement son résultat. "
                    "Appuie chaque recommandation sur les informations fournies par les outils. N’invente jamais de salle, scanner, personnel, équipement, canal de communication ou disponibilité qui n’est pas dans les résultats. "
                    "Tu ne donnes ni diagnostic ni conseil médical. Tu ne réserves, ne déplaces, n’annules et n’envoies aucun message. "
                    "Les résultats des outils sont anonymisés : ne tente jamais d’identifier un patient ou un médecin. "
                    "Toute action future doit être explicitement validée par un humain.")
    try:
        client, model, configuration_error = get_llm_client()
        if configuration_error:
            return None, configuration_error
        items = [{"role": "user", "content": question[:1000]}]
        for step in range(4):
            response = client.responses.create(model=model, instructions=instructions, tools=TOOL_REGISTRY, input=items, tool_choice="required" if step == 0 else "auto")
            items.extend(response.output)
            calls = [item for item in response.output if item.type == "function_call"]
            if not calls:
                return response.output_text.strip(), None
            for call in calls:
                tool_result = execute_tool(call.name, report)
                items.append({"type": "function_call_output", "call_id": call.call_id, "output": json.dumps(tool_result, ensure_ascii=False)})
        return None, "Le conseiller a dépassé la limite d’étapes autorisées."
    except Exception:
        return None, "Le conseiller LLM n’est pas disponible. Vérifiez la clé API, le modèle et la connexion Internet."

@app.route("/agents", methods=["GET", "POST"])
def agents():
    report = agent_report()
    if request.method == "POST":
        text_report = f"Analyse : {report['total']} rendez-vous actifs, {len(report['urgent'])} urgences, {len(report['conflicts'])} conflits détectés."
        db().execute("INSERT INTO agent_runs(report) VALUES(?)", (text_report,))
        db().commit()
        record_agent_event("agent_superviseur", "analyse_deterministe", text_report)
        return redirect(url_for("agents"))
    recent_runs = db().execute("SELECT * FROM agent_runs ORDER BY id DESC LIMIT 5").fetchall()
    recent_events = db().execute("SELECT * FROM agent_events ORDER BY id DESC LIMIT 8").fetchall()
    latest_advice = db().execute("SELECT * FROM llm_advice ORDER BY id DESC LIMIT 1").fetchone()
    urgent_rows = "".join(f"<li><strong>{item['patient']}</strong> — {item['doctor']} · {item['starts_at'].replace('T', ' à ')}</li>" for item in report["urgent"]) or "<li>Aucune urgence à traiter.</li>"
    conflict_rows = "".join(f"<li>{item}</li>" for item in report["conflicts"]) or "<li>Aucun conflit détecté.</li>"
    run_rows = [(run["created_at"], run["report"]) for run in recent_runs]
    event_rows = [(event["created_at"], event["agent"], event["tool_name"], event["details"]) for event in recent_events]
    advice = escape(latest_advice["answer"]).replace("\n", "<br>") if latest_advice else "Aucun conseil généré pour le moment."
    content = f'''<section class="panel"><h2>Architecture multi-agents</h2><p class="muted"><strong>Superviseur LLM</strong> coordonne les agents <strong>Priorisation</strong>, <strong>Capacité</strong> et <strong>Validation</strong>. Chaque agent possède un rôle explicite et un outil en lecture seule ; le superviseur consolide les résultats avant toute recommandation.</p><div class="table"><table><thead><tr><th>Agent</th><th>Responsabilité</th><th>Outil</th><th>Autorisation</th></tr></thead><tbody><tr><td>Superviseur</td><td>Orchestration et synthèse</td><td>get_planning_summary</td><td>Lecture</td></tr><tr><td>Priorisation</td><td>File des urgences</td><td>get_priority_queue</td><td>Lecture</td></tr><tr><td>Capacité</td><td>Créneaux libres</td><td>find_available_capacity</td><td>Lecture</td></tr><tr><td>Validateur</td><td>Règles et garde-fous</td><td>validate_operational_policy</td><td>Validation humaine</td></tr></tbody></table></div></section><section class="stats" style="margin-top:20px"><div class="card"><strong>Actif</strong><span>Superviseur LLM</span></div><div class="card"><strong>{report['total']}</strong><span>Rendez-vous analysés</span></div><div class="card"><strong>{len(report['urgent'])}</strong><span>Priorités urgentes</span></div><div class="card"><strong>{len(report['conflicts'])}</strong><span>Conflits détectés</span></div></section><section class="grid"><section class="panel"><h2>Analyse déterministe</h2><p class="muted">Ce workflow applique les règles de planning avant l’interprétation du LLM. Il ne crée ni n’annule de rendez-vous sans validation humaine.</p><form method="post"><button>Exécuter l’analyse maintenant</button></form><h2 style="margin-top:25px">Registre d’outils</h2><ul><li>Détection des conflits médecin/patient</li><li>Priorisation des urgences</li><li>Proposition de créneaux libres</li><li>Validation de politique et journal d’audit</li></ul></section><section class="panel"><h2>Alertes de l’agent</h2><h3>Urgences</h3><ul>{urgent_rows}</ul><h3>Conflits</h3><ul>{conflict_rows}</ul></section></section><section class="grid" style="margin-top:20px"><section class="panel form"><h2>Conseiller LLM multi-outils</h2><p class="muted">Le superviseur choisit les outils pertinents, récupère leurs résultats anonymisés puis propose une réponse. Aucune donnée identifiante de patient n’est transmise au modèle.</p><form method="post" action="{url_for('llm_advice')}"><label>Question administrative<input name="question" maxlength="1000" required placeholder="Comment répartir les urgences de la journée ?"></label><button>Interroger le superviseur</button></form></section><section class="panel"><h2>Dernier conseil</h2><p>{advice}</p></section></section><section class="panel" style="margin-top:20px"><h2>Journal d’automatisation</h2>{table(["Exécuté le", "Résultat"], run_rows)}<h2 style="margin-top:25px">Traces inter-agents</h2>{table(["Date", "Agent", "Outil", "Événement"], event_rows)}</section>'''
    note = "Conseil LLM généré." if request.args.get("llm") == "ok" else ("Impossible de joindre le conseiller LLM." if request.args.get("llm") == "error" else "")
    return layout("Agents autonomes, outils et automatisation", "Supervisez l’agent qui assiste l’équipe dans la planification hospitalière.", content, note, request.args.get("llm") == "error")

@app.post("/agents/llm")
def llm_advice():
    question = request.form.get("question", "").strip()
    if not question:
        return redirect(url_for("agents", llm="error"))
    answer, error = ask_planning_llm(question, agent_report())
    if error:
        return redirect(url_for("agents", llm="error"))
    db().execute("INSERT INTO llm_advice(question, answer) VALUES(?, ?)", (question, answer))
    db().commit()
    return redirect(url_for("agents", llm="ok"))

with app.app_context(): setup()
if __name__ == "__main__": app.run(debug=True)
