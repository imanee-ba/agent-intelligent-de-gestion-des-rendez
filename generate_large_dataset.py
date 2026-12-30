"""Generate a large, completely fictitious dataset compatible with Hospitâl."""

import json
import random
import tempfile
from pathlib import Path

random.seed(20261205)

SPECIALTIES = ["Cardiologie", "Neurologie", "Pédiatrie", "Dermatologie", "Orthopédie", "Ophtalmologie", "Gynécologie", "Médecine générale"]
FIRST_NAMES = ["Amine", "Salma", "Yasmine", "Omar", "Hana", "Rayan", "Nadia", "Mehdi", "Imane", "Sofiane", "Mariam", "Anas"]
LAST_NAMES = ["Fictif", "Démo", "Atlas", "Rif", "Médina", "Zénith", "Nour", "Horizon"]

doctors = [
    {
        "name": f"Dr. {FIRST_NAMES[index % len(FIRST_NAMES)]} {LAST_NAMES[index % len(LAST_NAMES)]} {index + 1:02d}",
        "specialty": SPECIALTIES[index % len(SPECIALTIES)],
        "starts": "08:00",
        "ends": "17:00",
    }
    for index in range(24)
]

patients = [
    {
        "name": f"Patient fictif {index + 1:04d}",
        "phone": f"0600{index + 1:06d}",
        "note": random.choice(["Aucune contrainte signalée.", "Disponible après 10h.", "Privilégier l'après-midi.", "Transport médical à confirmer."]),
    }
    for index in range(400)
]

appointments = []
doctor_slots = set()
patient_slots = set()
times = [f"{hour:02d}:{minute:02d}" for hour in range(8, 17) for minute in (0, 30) if not (hour == 16 and minute == 30)]
while len(appointments) < 900:
    doctor = random.randrange(len(doctors))
    patient = random.randrange(len(patients))
    day = random.randrange(21)
    time = random.choice(times)
    duration = random.choice([15, 30, 30, 45])
    start_minutes = int(time[:2]) * 60 + int(time[3:])
    occupied_units = range(start_minutes, start_minutes + duration, 15)
    if any((doctor, day, unit) in doctor_slots or (patient, day, unit) in patient_slots for unit in occupied_units):
        continue
    for unit in occupied_units:
        doctor_slots.add((doctor, day, unit))
        patient_slots.add((patient, day, unit))
    priority = random.choices(["Normale", "Haute", "Urgente"], weights=[78, 17, 5], k=1)[0]
    appointments.append({
        "doctor": doctor,
        "patient": patient,
        "days_from_today": day,
        "time": time,
        "duration": duration,
        "priority": priority,
        "reason": random.choice(["Consultation de suivi", "Contrôle programmé", "Consultation spécialisée", "Bilan administratif"]),
    })

dataset = {
    "dataset_id": "hospital-demo-large-v1",
    "description": "Jeu de données entièrement fictif pour démonstration et tests.",
    "doctors": doctors,
    "patients": patients,
    "appointments": appointments,
}

output = Path(tempfile.gettempdir()) / "dataset_hospitalier_grand.json"
output.write_text(json.dumps(dataset, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"Dataset created: {output} ({len(doctors)} doctors, {len(patients)} patients, {len(appointments)} appointments)")
