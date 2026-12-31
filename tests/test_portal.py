import os
import tempfile
import unittest
import sqlite3
from datetime import datetime, timedelta
from threading import Barrier
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from pathlib import Path

TEMP=tempfile.TemporaryDirectory()
os.environ["HOSPITAL_DATABASE"]=str(Path(TEMP.name)/"test.db")
import hospital_portal as portal


class PortalTest(unittest.TestCase):
    def setUp(self):
        self.client=portal.app.test_client()

    def post(self,path,data):
        with self.client.session_transaction() as session:
            session["_csrf"]="test-csrf-token"
        return self.client.post(path,data={**data,"_csrf":"test-csrf-token"},follow_redirects=True)

    def login(self,username,password):
        return self.post("/login",{"username":username,"password":password})

    def doctor_form(self,username="nouveau_doc",email="doc@example.test",license="PRO-1122",name="Dr Lina Test",specialty="Dermatologie"):
        return dict(role="doctor",name=name,username=username,password="password123",confirm="password123",email=email,license=license,specialty=specialty,starts="09:00",ends="17:00")

    def test_1_public_pages_and_assets(self):
        for path in ("/","/login","/register","/register?role=doctor","/static/public.css","/media/hero","/media/auth"):
            response=self.client.get(path)
            self.assertEqual(response.status_code,200,path)
            response.close()
        self.assertEqual(self.client.get("/media/hero").mimetype,"image/png")

    def test_2_patient_registration_and_roles(self):
        response=self.post("/register",dict(role="patient",name="Patient Test",username="patient_test",phone="0600000000",password="password123",confirm="password123"))
        self.assertIn("Mes rendez-vous",response.get_data(as_text=True))
        response=self.client.get("/admin/requests",follow_redirects=True)
        self.assertNotIn("Demandes professionnelles",response.get_data(as_text=True))
        self.post("/logout",{})
        self.assertIn("Mes rendez-vous",self.login("patient_test","password123").get_data(as_text=True))

    def test_3_doctor_approval_and_duplicate(self):
        form=self.doctor_form()
        self.assertIn("demande a été envoyée",self.post("/register",form).get_data(as_text=True))
        self.assertIn("en attente de validation",self.login("nouveau_doc","password123").get_data(as_text=True))
        self.assertIn("déjà",self.post("/register",form).get_data(as_text=True))
        self.assertIn("déjà",self.post("/register",self.doctor_form("autre","autre@example.test","PRO-1122","Dr Autre Test")).get_data(as_text=True))
        with portal.app.app_context():
            req=portal.db().execute("SELECT id FROM doctor_requests WHERE username='nouveau_doc'").fetchone()[0]
            self.assertFalse(portal.db().execute("SELECT 1 FROM users WHERE username='nouveau_doc'").fetchone())
        self.assertNotIn("Demande acceptée",self.post(f"/admin/requests/{req}/approve",{}).get_data(as_text=True))
        self.login("admin","admin123")
        self.assertIn("Dr Lina Test",self.client.get("/admin/requests").get_data(as_text=True))
        self.assertIn("Demande acceptée",self.post(f"/admin/requests/{req}/approve",{}).get_data(as_text=True))
        self.assertIn("plus en attente",self.post(f"/admin/requests/{req}/approve",{}).get_data(as_text=True))
        self.post("/logout",{})
        self.assertIn("Mon agenda",self.login("nouveau_doc","password123").get_data(as_text=True))
        self.post("/logout",{})
        self.assertIn("déjà",self.post("/register",form).get_data(as_text=True))

    def test_4_rejection_and_legacy_doctor(self):
        legacy=self.doctor_form("other","other@example.test","NEW123","Sara Amrani","Cardiologie")
        self.assertIn("existe déjà",self.post("/register",legacy).get_data(as_text=True))
        self.post("/register",self.doctor_form("refus","refus@example.test","REF123","Dr Refus","Neurologie"))
        with portal.app.app_context():
            req=portal.db().execute("SELECT id FROM doctor_requests WHERE username='refus'").fetchone()[0]
        self.login("admin","admin123")
        self.assertIn("Demande refusée",self.post(f"/admin/requests/{req}/reject",{}).get_data(as_text=True))
        self.post("/logout",{})
        self.assertIn("demande a été refusée",self.login("refus","password123").get_data(as_text=True))

    def test_5_role_assistants_and_private_history(self):
        self.assertNotIn("Assistant patient", self.client.get("/assistant", follow_redirects=True).get_data(as_text=True))
        self.login("patient", "patient123")
        self.assertIn("Assistant IA", self.client.get("/patient").get_data(as_text=True))
        self.assertIn("Assistant patient", self.client.get("/assistant").get_data(as_text=True))
        self.assertEqual(self.client.post("/assistant", data={"question":"Bonjour"}).status_code, 400)
        self.assertIn("Bonjour ! Comment", self.post("/assistant", {"question":"Bonjour"}).get_data(as_text=True))
        with patch.object(portal, "ask_role_agent", return_value=("Réponse privée du patient", None)) as agent:
            self.assertIn("Réponse privée du patient", self.post("/assistant", {"question":"Mes rendez-vous ?"}).get_data(as_text=True))
            self.assertEqual(agent.call_args.args[1], "patient")
        self.post("/logout",{})
        self.login("medecin", "medecin123")
        body = self.client.get("/assistant").get_data(as_text=True)
        self.assertIn("Assistant médecin", body)
        self.assertNotIn("Réponse privée du patient", body)
        with patch.object(portal, "ask_role_agent", return_value=("Votre agenda", None)) as agent:
            self.assertIn("Votre agenda", self.post("/assistant", {"question":"Mon planning ?"}).get_data(as_text=True))
            self.assertEqual(agent.call_args.args[1], "doctor")

    def test_6_tools_are_scoped(self):
        from role_assistant import role_tools
        with portal.app.app_context():
            conn = portal.db()
            patient_id = conn.execute("SELECT id FROM users WHERE username='patient'").fetchone()[0]
            other_id = conn.execute("SELECT id FROM users WHERE username='patient_test'").fetchone()[0]
            doc_id = conn.execute("SELECT id FROM users WHERE username='medecin'").fetchone()[0]
            new_doc_id = conn.execute("SELECT id FROM users WHERE username='nouveau_doc'").fetchone()[0]
            _, patient = role_tools(conn, "patient", patient_id)
            _, other = role_tools(conn, "patient", other_id)
            _, doctor = role_tools(conn, "doctor", doc_id)
            _, new_doctor = role_tools(conn, "doctor", new_doc_id)
            self.assertTrue(patient("my_appointments"))
            self.assertFalse(other("my_appointments"))
            self.assertTrue(doctor("my_agenda"))
            self.assertFalse(new_doctor("my_agenda"))
            self.assertNotIn("patient", doctor("my_agenda")[0])
            self.assertIn("erreur", patient("my_agenda"))
            self.assertIn("erreur", doctor("my_appointments"))
            self.assertIn("erreur", doctor("planning_summary"))

    def secretary(self,username):
        self.post("/logout",{})
        self.login("admin","admin123")
        result=self.post("/admin/secretaries",{"name":"Secrétaire fictive","username":username,"password":"secret123"})
        self.assertIn("Compte secrétaire créé",result.get_data(as_text=True))
        self.post("/logout",{})

    def submit_request(self,username,password,day,reason):
        self.post("/logout",{})
        self.login(username,password)
        result=self.post("/patient/book",{"specialty":"Cardiologie","available_from":day+"T09:00","available_until":day+"T17:00","reason":reason,"doctor_id":"1","status":"confirme","priority":"Urgente"})
        self.assertIn("transmise au secrétariat",result.get_data(as_text=True))
        with portal.app.app_context():
            a=portal.db().execute("SELECT * FROM appointments WHERE reason=?",(reason,)).fetchone()
            self.assertEqual(a["status"],"en_attente")
            self.assertIsNone(a["doctor_id"]); self.assertIsNone(a["starts_at"])
            self.assertEqual(a["priority"],"Normale")
            return a["id"]

    def test_7_secretary_workflow_permissions_isolation(self):
        self.secretary("secret_test")
        day=(datetime.now()+timedelta(days=8)).date().isoformat()
        a=self.submit_request("patient","patient123",day,"DEMANDE_PRIVEE_7")
        b=self.submit_request("patient","patient123",day,"REFUS_7")
        c=self.submit_request("patient","patient123",day,"ANNUL_7")
        with portal.app.app_context():
            doctor_id=portal.db().execute("SELECT id FROM doctors WHERE specialty='Cardiologie'").fetchone()[0]
        payload={"doctor_id":str(doctor_id),"starts_at":day+"T10:00","priority":"Haute","note":"Validation administrative"}
        path=f"/secretary/appointments/{a}/confirm"
        self.assertNotIn("Rendez-vous confirmé.",self.post(path,payload).get_data(as_text=True))
        self.post("/logout",{}); self.login("patient_test","password123")
        self.assertNotIn(f"Demande #{a}</strong>",self.client.get("/patient").get_data(as_text=True))
        self.post("/logout",{}); self.login("admin","admin123")
        self.assertNotIn("Rendez-vous confirmé.",self.post(path,payload).get_data(as_text=True))
        self.post("/logout",{}); self.login("medecin","medecin123")
        self.assertNotIn("DEMANDE_PRIVEE_7",self.client.get("/doctor").get_data(as_text=True))
        self.assertNotIn("Rendez-vous confirmé.",self.post(path,payload).get_data(as_text=True))
        self.post("/logout",{}); self.login("secret_test","secret123")
        self.assertIn("Secrétariat",self.client.get("/secretary").get_data(as_text=True))
        self.assertEqual(self.client.post(path,data=payload).status_code,400)
        # Suggestions only, not confirmation.
        from role_assistant import role_tools
        with portal.app.app_context():
            conn=portal.db(); uid=conn.execute("SELECT id FROM users WHERE username='secret_test'").fetchone()[0]
            _,tools=role_tools(conn,"secretaire",uid)
            self.assertTrue(tools("pending_requests"))
            proposals=tools("suggest_free_slots")
            self.assertTrue(any(x["demande"]==a and x["propositions"] for x in proposals))
            self.assertIn("erreur",tools("confirm"))
            self.assertEqual(conn.execute("SELECT status FROM appointments WHERE id=?",(a,)).fetchone()[0],"en_attente")
            self.assertNotIn("DEMANDE_PRIVEE_7",str(proposals))
        self.assertIn("Assistant secrétaire",self.client.get("/assistant").get_data(as_text=True))
        self.assertIn("Rendez-vous confirmé.",self.post(path,payload).get_data(as_text=True))
        # Duplicate confirmation cannot silently overwrite.
        self.assertIn("Action impossible",self.post(path,payload).get_data(as_text=True))
        self.assertIn("Rendez-vous modifié.",self.post(f"/secretary/appointments/{a}/modify",{**payload,"starts_at":day+"T11:00"}).get_data(as_text=True))
        self.assertIn("Demande refusée.",self.post(f"/secretary/appointments/{b}/reject",{"note":"Indisponible"}).get_data(as_text=True))
        self.assertIn("Rendez-vous annulé.",self.post(f"/secretary/appointments/{c}/cancel",{"note":"Annulation"}).get_data(as_text=True))
        self.assertIn("Priorité administrative enregistrée.",self.post(f"/secretary/appointments/{a}/priority",{"priority":"Urgente"}).get_data(as_text=True))
        self.post("/logout",{}); self.login("medecin","medecin123")
        self.assertIn("DEMANDE_PRIVEE_7",self.client.get("/doctor").get_data(as_text=True))
        self.assertNotIn("REFUS_7",self.client.get("/doctor").get_data(as_text=True))
        self.post("/logout",{}); self.login("patient","patient123")
        body=self.client.get("/patient").get_data(as_text=True)
        self.assertIn(f"Demande #{a}</strong>",body)
        for label in ("Confirmé","Refusé","Annulé"): self.assertIn(label,body)
        self.assertIn("Validation administrative",body)
        # Patient cannot see another account's request, even through read-only tools.
        with portal.app.app_context():
            conn=portal.db(); uid=conn.execute("SELECT id FROM users WHERE username='patient_test'").fetchone()[0]
            _,tool=role_tools(conn,"patient",uid)
            self.assertFalse(tool("my_appointments"))

    def test_8_concurrent_overlaps_and_adjacent_slots(self):
        self.secretary("sec_race")
        day=(datetime.now()+timedelta(days=9)).date().isoformat()
        a=self.submit_request("patient","patient123",day,"RACE_A")
        b=self.submit_request("patient_test","password123",day,"RACE_B")
        with portal.app.app_context():
            conn=portal.db(); doctor_id=conn.execute("SELECT id FROM doctors WHERE specialty='Cardiologie'").fetchone()[0]
            second=conn.execute("INSERT INTO doctors(name,specialty,starts,ends) VALUES('Dr Test concurrent','Cardiologie','08:00','17:00')").lastrowid
            conn.commit()
        barrier=Barrier(2)
        def confirm(aid,clock):
            with portal.app.test_client() as client:
                with client.session_transaction() as sess: sess["_csrf"]="race-token"
                client.post("/login",data={"username":"sec_race","password":"secret123","_csrf":"race-token"})
                with client.session_transaction() as sess: sess["_csrf"]="race-token"
                barrier.wait(timeout=10)
                res=client.post(f"/secretary/appointments/{aid}/confirm",data={"_csrf":"race-token","doctor_id":doctor_id,"starts_at":day+"T"+clock,"priority":"Normale"},follow_redirects=True)
                return res.get_data(as_text=True)
        with ThreadPoolExecutor(max_workers=2) as executor:
            f1=executor.submit(confirm,a,"10:00"); f2=executor.submit(confirm,b,"10:15")
            answers=[f1.result(timeout=30),f2.result(timeout=30)]
        self.assertEqual(sum("Rendez-vous confirmé." in x for x in answers),1)
        self.assertEqual(sum("chevauche" in x for x in answers),1)
        with portal.app.app_context():
            conn=portal.db()
            winner=conn.execute("SELECT * FROM appointments WHERE id IN (?,?) AND status='confirme'",(a,b)).fetchone()
            self.assertEqual(conn.execute("SELECT count(*) FROM appointments WHERE id IN (?,?) AND status='confirme'",(a,b)).fetchone()[0],1)
            loser=b if winner["id"]==a else a
            patient_id=winner["patient_id"]
            from appointment_service import create_request,decide
            extra=create_request(conn,patient_id,"Cardiologie",day+"T09:00",day+"T17:00","PATIENT_CONFLICT")
            conn.commit()
            actor=conn.execute("SELECT id FROM users WHERE username='sec_race'").fetchone()[0]
            with self.assertRaisesRegex(ValueError,"chevauche"):
                decide(conn,extra,actor,"confirm",second,winner["starts_at"])
            # Exactly adjacent interval is allowed by the service and trigger.
            edge=(datetime.fromisoformat(winner["starts_at"])+timedelta(minutes=30)).isoformat(timespec="minutes")
            decide(conn,loser,actor,"confirm",doctor_id,edge)
            self.assertEqual(conn.execute("SELECT status FROM appointments WHERE id=?",(loser,)).fetchone()[0],"confirme")
            # Database-level guard protects against bypassing the service.
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("UPDATE appointments SET status='confirme',doctor_id=?,starts_at=? WHERE id=?",(second,winner["starts_at"],extra))
            conn.rollback()

    def test_9_migration_backup_and_preservation(self):
        from appointment_service import migrate
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"legacy.db"; conn=sqlite3.connect(path); conn.row_factory=sqlite3.Row
            conn.executescript("""CREATE TABLE users(id INTEGER PRIMARY KEY,username TEXT UNIQUE NOT NULL,full_name TEXT NOT NULL,password_hash TEXT NOT NULL,role TEXT NOT NULL CHECK(role IN ('admin','doctor','patient')));
            CREATE TABLE doctors(id INTEGER PRIMARY KEY,user_id INTEGER REFERENCES users(id),specialty TEXT);
            CREATE TABLE patients(id INTEGER PRIMARY KEY,user_id INTEGER REFERENCES users(id));
            CREATE TABLE appointments(id INTEGER PRIMARY KEY,doctor_id INTEGER NOT NULL REFERENCES doctors(id),patient_id INTEGER NOT NULL REFERENCES patients(id),starts_at TEXT NOT NULL,duration INTEGER,priority TEXT,reason TEXT,status TEXT);
            INSERT INTO users VALUES(1,'ancien','Patient fictif','hash-test','patient');
            INSERT INTO doctors VALUES(2,NULL,'Cardiologie'); INSERT INTO patients VALUES(3,1);
            INSERT INTO appointments VALUES(17,2,3,'2030-01-01T10:00',30,'Normale','historique','Confirmé');""")
            migrate(conn,str(path),True)
            row=conn.execute("SELECT * FROM appointments WHERE id=17").fetchone()
            self.assertEqual((row["status"],row["patient_id"],row["doctor_id"],row["reason"]),("confirme",3,2,"historique"))
            self.assertEqual(conn.execute("SELECT password_hash FROM users WHERE id=1").fetchone()[0],"hash-test")
            self.assertFalse(conn.execute("PRAGMA foreign_key_check").fetchall())
            conn.execute("INSERT INTO users VALUES(4,'s','Secrétaire','hash-test','secretaire')");conn.commit()
            backups=list(Path(tmp).glob("*.bak"));self.assertEqual(len(backups),1)
            old=sqlite3.connect(backups[0]); self.assertEqual(old.execute("SELECT status FROM appointments").fetchone()[0],"Confirmé");old.close()
            migrate(conn,str(path),True); self.assertEqual(len(list(Path(tmp).glob("*.bak"))),1);conn.close()


if __name__=="__main__":
    unittest.main()
