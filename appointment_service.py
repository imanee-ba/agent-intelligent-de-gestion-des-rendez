"""Transactional appointment workflow and SQLite migration."""
import sqlite3, unicodedata, uuid
from datetime import datetime, timedelta
from pathlib import Path
STATUSES={"en_attente":"En attente","confirme":"Confirmé","refuse":"Refusé","annule":"Annulé"}
PRIORITIES=("Normale","Haute","Urgente")

def migrate(c,database,existing):
    if "available_from" in {r[1] for r in c.execute("PRAGMA table_info(appointments)")}:
        return
    c.commit()
    if existing and database != ":memory:":
        p=Path(database)
        backup=p.with_name(p.name+".avant-secretariat-"+uuid.uuid4().hex+".bak")
        target=sqlite3.connect(backup)
        try:
            c.backup(target)
            if target.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
                raise RuntimeError("Sauvegarde invalide.")
        finally: target.close()
        print("Sauvegarde avant migration :",backup)
    c.execute("PRAGMA foreign_keys=OFF")
    try:
        c.execute("BEGIN IMMEDIATE")
        if "available_from" in {r[1] for r in c.execute("PRAGMA table_info(appointments)")}:
            c.rollback(); return
        c.execute("""CREATE TABLE users_new(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL,
            full_name TEXT NOT NULL,password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('admin','doctor','patient','secretaire')))""")
        c.execute("INSERT INTO users_new SELECT * FROM users")
        c.execute("DROP TABLE users")
        c.execute("ALTER TABLE users_new RENAME TO users")
        c.execute("""CREATE TABLE appointments_new(id INTEGER PRIMARY KEY, doctor_id INTEGER,
            patient_id INTEGER NOT NULL, starts_at TEXT, duration INTEGER NOT NULL DEFAULT 30 CHECK(duration>0),
            priority TEXT NOT NULL DEFAULT 'Normale', reason TEXT,
            status TEXT NOT NULL DEFAULT 'en_attente' CHECK(status IN ('en_attente','confirme','refuse','annule')),
            specialty TEXT NOT NULL, available_from TEXT, available_until TEXT, decision_note TEXT,
            handled_by INTEGER, updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            CHECK(status<>'confirme' OR (doctor_id IS NOT NULL AND starts_at IS NOT NULL)),
            FOREIGN KEY(doctor_id) REFERENCES doctors(id),FOREIGN KEY(patient_id) REFERENCES patients(id),
            FOREIGN KEY(handled_by) REFERENCES users(id))""")
        for r in c.execute("SELECT a.*,d.specialty FROM appointments a JOIN doctors d ON d.id=a.doctor_id").fetchall():
            status="".join(x for x in unicodedata.normalize("NFKD",r["status"].casefold()) if not unicodedata.combining(x)).replace(" ","_")
            status={"confirmee":"confirme","refusee":"refuse","annulee":"annule"}.get(status,status)
            if status not in STATUSES: raise RuntimeError("Statut historique inconnu : migration annulée.")
            c.execute("""INSERT INTO appointments_new(id,doctor_id,patient_id,starts_at,duration,priority,reason,status,specialty)
                VALUES(?,?,?,?,?,?,?,?,?)""",(r["id"],r["doctor_id"],r["patient_id"],r["starts_at"],r["duration"],r["priority"],r["reason"],status,r["specialty"]))
        if c.execute("SELECT COUNT(*) FROM appointments_new").fetchone()[0]!=c.execute("SELECT COUNT(*) FROM appointments").fetchone()[0]:
            raise RuntimeError("Nombre de rendez-vous incompatible.")
        c.execute("DROP TABLE appointments")
        c.execute("ALTER TABLE appointments_new RENAME TO appointments")
        c.execute("CREATE INDEX appointments_doctor_time ON appointments(doctor_id,status,starts_at)")
        c.execute("CREATE INDEX appointments_patient_time ON appointments(patient_id,status,starts_at)")
        for event in ("INSERT","UPDATE"):
            c.execute(f"""CREATE TRIGGER appointment_overlap_{event.lower()} BEFORE {event} ON appointments
                WHEN NEW.status='confirme' AND EXISTS(SELECT 1 FROM appointments a WHERE a.status='confirme'
                AND a.id<>COALESCE(NEW.id,-1) AND (a.doctor_id=NEW.doctor_id OR a.patient_id=NEW.patient_id)
                AND datetime(a.starts_at)<datetime(NEW.starts_at,'+'||NEW.duration||' minutes')
                AND datetime(a.starts_at,'+'||a.duration||' minutes')>datetime(NEW.starts_at))
                BEGIN SELECT RAISE(ABORT,'appointment_overlap'); END""")
        if c.execute("PRAGMA foreign_key_check").fetchone(): raise RuntimeError("Relations invalides.")
        c.commit()
    except Exception:
        c.rollback(); raise
    finally: c.execute("PRAGMA foreign_keys=ON")

def parse_datetime(value):
    try:
        dt=datetime.fromisoformat(value)
        if dt.tzinfo or dt.second or dt.microsecond: raise ValueError
        return dt
    except (ValueError,TypeError): raise ValueError("Date ou heure invalide (précision à la minute).") from None

def iso(dt): return dt.isoformat(timespec="minutes")

def create_request(c,patient_id,specialty,available_from,available_until,reason=""):
    start,end=parse_datetime(available_from),parse_datetime(available_until)
    if start<datetime.now().replace(second=0,microsecond=0) or not timedelta(minutes=30)<=end-start<=timedelta(days=31):
        raise ValueError("Indiquez une disponibilité future de 30 minutes à 31 jours.")
    if not c.execute("SELECT 1 FROM doctors WHERE specialty=?",(specialty,)).fetchone(): raise ValueError("Spécialité introuvable.")
    if len(reason)>500: raise ValueError("Remarque limitée à 500 caractères.")
    return c.execute("""INSERT INTO appointments(patient_id,specialty,available_from,available_until,reason,status)
        VALUES(?,?,?,?,?,'en_attente')""",(patient_id,specialty,iso(start),iso(end),reason)).lastrowid

def overlaps(c,doctor_id,patient_id,start,duration,exclude_id):
    return bool(c.execute("""SELECT 1 FROM appointments WHERE status='confirme' AND id<>? AND (doctor_id=? OR patient_id=?)
        AND datetime(starts_at)<datetime(?) AND datetime(starts_at,'+'||duration||' minutes')>datetime(?) LIMIT 1""",
        (exclude_id,doctor_id,patient_id,iso(start+timedelta(minutes=duration)),iso(start))).fetchone())

def check_slot(c,item,doctor,start):
    end=start+timedelta(minutes=item["duration"])
    ds=datetime.combine(start.date(),datetime.strptime(doctor["starts"],"%H:%M").time())
    de=datetime.combine(start.date(),datetime.strptime(doctor["ends"],"%H:%M").time())
    if start<datetime.now().replace(second=0,microsecond=0) or start<ds or end>de: raise ValueError("Créneau passé ou hors des horaires du médecin.")
    if (item["available_from"] and start<parse_datetime(item["available_from"])) or (item["available_until"] and end>parse_datetime(item["available_until"])):
        raise ValueError("Créneau hors des disponibilités déclarées par le patient.")
    if doctor["specialty"]!=item["specialty"]: raise ValueError("Le médecin ne correspond pas à la spécialité demandée.")
    if overlaps(c,doctor["id"],item["patient_id"],start,item["duration"],item["id"]): raise ValueError("Ce créneau chevauche un rendez-vous confirmé du médecin ou du patient.")

def decide(c,appointment_id,actor_id,action,doctor_id=None,starts_at=None,priority="Normale",note=""):
    if priority not in PRIORITIES or len(note)>500: raise ValueError("Priorité ou remarque invalide.")
    try:
        c.execute("BEGIN IMMEDIATE")
        if not c.execute("SELECT 1 FROM users WHERE id=? AND role='secretaire'",(actor_id,)).fetchone(): raise ValueError("Seule la secrétaire peut gérer les rendez-vous.")
        item=c.execute("SELECT * FROM appointments WHERE id=?",(appointment_id,)).fetchone()
        if not item: raise ValueError("Demande introuvable.")
        expected={"confirm":("en_attente",),"reject":("en_attente",),"modify":("confirme",),"cancel":("en_attente","confirme"),"priority":("en_attente","confirme")}
        if action not in expected or item["status"] not in expected[action]: raise ValueError("Action impossible pour le statut actuel.")
        if action in ("confirm","modify"):
            doctor=c.execute("SELECT * FROM doctors WHERE id=?",(doctor_id,)).fetchone()
            if not doctor: raise ValueError("Choisissez un médecin valide.")
            start=parse_datetime(starts_at); check_slot(c,item,doctor,start)
            c.execute("UPDATE appointments SET doctor_id=?,starts_at=?,status='confirme',priority=?,decision_note=?,handled_by=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",(doctor_id,iso(start),priority,note,actor_id,appointment_id))
        elif action in ("reject","cancel"):
            c.execute("UPDATE appointments SET status=?,decision_note=?,handled_by=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",("refuse" if action=="reject" else "annule",note,actor_id,appointment_id))
        else:
            c.execute("UPDATE appointments SET priority=?,handled_by=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",(priority,actor_id,appointment_id))
        c.commit()
    except Exception: c.rollback(); raise

def free_slots(c,item,limit=3):
    if not item["available_from"] or not item["available_until"]: return []
    start=max(parse_datetime(item["available_from"]),datetime.now().replace(second=0,microsecond=0)+timedelta(minutes=1))
    end=parse_datetime(item["available_until"])
    doctors=c.execute("SELECT * FROM doctors WHERE specialty=? ORDER BY name",(item["specialty"],)).fetchall()
    result=[]; day=start.date()
    while day<=end.date() and len(result)<limit:
        candidates=[]
        for doctor in doctors:
            dt=max(start,datetime.combine(day,datetime.strptime(doctor["starts"],"%H:%M").time()))
            dt+=timedelta(minutes=(-dt.minute)%30)
            stop=min(end,datetime.combine(day,datetime.strptime(doctor["ends"],"%H:%M").time()))
            count=0
            while dt+timedelta(minutes=item["duration"])<=stop and count<limit:
                if not overlaps(c,doctor["id"],item["patient_id"],dt,item["duration"],item["id"]):
                    candidates.append({"doctor_id":doctor["id"],"medecin":doctor["name"],"creneau":iso(dt)}); count+=1
                dt+=timedelta(minutes=30)
        result.extend(sorted(candidates,key=lambda x:(x["creneau"],x["doctor_id"]))[:limit-len(result)])
        day+=timedelta(days=1)
    return result

