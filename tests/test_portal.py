import os
import tempfile
import unittest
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
        self.assertEqual(self.client.get("/media/hero").mimetype,"image/png")

    def test_2_patient_registration_and_roles(self):
        response=self.post("/register",dict(role="patient",name="Patient Test",username="patient_test",phone="0600000000",password="password123",confirm="password123"))
        self.assertIn("Mes rendez-vous",response.get_data(as_text=True))
        response=self.client.get("/admin/requests",follow_redirects=True)
        self.assertNotIn("Demandes professionnelles",response.get_data(as_text=True))
        self.client.get("/logout")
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
        self.client.get("/logout")
        self.assertIn("Mon agenda",self.login("nouveau_doc","password123").get_data(as_text=True))
        self.client.get("/logout")
        self.assertIn("déjà",self.post("/register",form).get_data(as_text=True))

    def test_4_rejection_and_legacy_doctor(self):
        legacy=self.doctor_form("other","other@example.test","NEW123","Sara Amrani","Cardiologie")
        self.assertIn("existe déjà",self.post("/register",legacy).get_data(as_text=True))
        self.post("/register",self.doctor_form("refus","refus@example.test","REF123","Dr Refus","Neurologie"))
        with portal.app.app_context():
            req=portal.db().execute("SELECT id FROM doctor_requests WHERE username='refus'").fetchone()[0]
        self.login("admin","admin123")
        self.assertIn("Demande refusée",self.post(f"/admin/requests/{req}/reject",{}).get_data(as_text=True))
        self.client.get("/logout")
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
        self.client.get("/logout")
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


if __name__=="__main__":
    unittest.main()
