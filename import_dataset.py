"""Import a compatible fictitious Hospitâl dataset into the local SQLite database."""

import json
import os
import sqlite3
import sys
import tempfile
from datetime import datetime, timedelta

if len(sys.argv) != 2:
    raise SystemExit("Usage: python import_dataset.py chemin\\vers\\dataset_hospitalier_grand.json")

with open(sys.argv[1], encoding="utf-8") as stream:
    dataset = json.load(stream)

required = {"dataset_id", "doctors", "patients", "appointments"}
if not required.issubset(dataset):
    raise SystemExit("Dataset invalide : champs requis manquants.")

db_path = os.path.join(tempfile.gettempdir(), "hospital-rendezvous.db")
connection = sqlite3.connect(db_path)
cursor = connection.cursor()
cursor.execute("CREATE TABLE IF NOT EXISTS dataset_imports(dataset_id TEXT PRIMARY KEY, imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
if cursor.execute("SELECT 1 FROM dataset_imports WHERE dataset_id = ?", (dataset["dataset_id"],)).fetchone():
    raise SystemExit("Ce jeu de données a déjà été importé : aucune donnée n'a été dupliquée.")

doctor_ids, patient_ids = [], []
for doctor in dataset["doctors"]:
    cursor.execute("INSERT INTO doctors(name, specialty, starts, ends) VALUES(?, ?, ?, ?)", (doctor["name"], doctor["specialty"], doctor["starts"], doctor["ends"]))
    doctor_ids.append(cursor.lastrowid)
for patient in dataset["patients"]:
    cursor.execute("INSERT INTO patients(name, phone, note) VALUES(?, ?, ?)", (patient["name"], patient["phone"], patient.get("note", "")))
    patient_ids.append(cursor.lastrowid)
for appointment in dataset["appointments"]:
    start = datetime.combine(datetime.now().date() + timedelta(days=appointment["days_from_today"]), datetime.strptime(appointment["time"], "%H:%M").time())
    cursor.execute("INSERT INTO appointments(doctor_id, patient_id, starts_at, duration, priority, reason) VALUES(?, ?, ?, ?, ?, ?)", (doctor_ids[appointment["doctor"]], patient_ids[appointment["patient"]], start.isoformat(timespec="minutes"), appointment["duration"], appointment["priority"], appointment.get("reason", "")))
cursor.execute("INSERT INTO dataset_imports(dataset_id) VALUES(?)", (dataset["dataset_id"],))
connection.commit()
connection.close()
print(f"Import terminé : {len(doctor_ids)} médecins, {len(patient_ids)} patients, {len(dataset['appointments'])} rendez-vous.")
