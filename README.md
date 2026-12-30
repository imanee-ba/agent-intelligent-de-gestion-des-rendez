# Hospitâl - Gestion intelligente des rendez-vous

## Version complète

Depuis ce dossier, lancez :

```powershell
python -m pip install -r requirements.txt
python hospital_portal.py
```

Adresse : http://127.0.0.1:5001

Les comptes de démonstration (si la base a été initialisée avec ces comptes) :
- Administrateur : admin / admin123
- Médecin : medecin / medecin123
- Patient : patient / patient123

## Inscription et validation

- Patient : inscription et connexion immédiate.
- Médecin : formulaire professionnel (identifiant, numéro professionnel, e-mail, spécialité, horaires). Le compte reste inactif tant que la demande est en attente. L'administrateur ouvre « Demandes médecins », puis accepte ou refuse.
- Les doublons d'identifiant, de numéro professionnel, d'e-mail et les médecins existants de même nom et spécialité sont bloqués. Les demandes refusées restent dans l'historique et un nouveau dépôt identique est bloqué.

Les données sont conservées dans la base SQLite hospital-portal-v2.db du dossier temporaire Windows ; le nouveau tableau s'ajoute sans supprimer les données existantes. Ne lancez pas l'ancienne version et la version mise à jour en parallèle sur cette même base. Il est possible de choisir une autre base avec HOSPITAL_DATABASE.

Pour le conseiller Groq, configurez GROQ_API_KEY et GROQ_MODEL dans le terminal, sans inscrire la clé dans le code.

## Tests

```powershell
python -m unittest discover -s tests -v
```

L'application reste un prototype universitaire local, sans vérification professionnelle externe ni gestion complète de sécurité de production. Les images de démonstration ont été générées pour le projet. L'ancienne application app.py est conservée pour compatibilité et utilise le port 5000.
