# Hospitâl — Gestion intelligente des rendez-vous

Application Flask de démonstration pour la gestion des rendez-vous hospitaliers.

Fonctions : médecins et spécialités, patients et contraintes, priorités, contrôle des disponibilités, prévention des doubles réservations, suggestions de créneaux et annulation non destructive.

## Lancement

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Puis ouvrir `http://127.0.0.1:5000`. La base SQLite est créée automatiquement dans le dossier temporaire de Windows.

Au premier lancement, l’application charge `demo_data.json`, un jeu de données entièrement fictif, afin que le tableau de bord et le module d’agents ne soient pas vides. Les données ne sont ajoutées que si la base ne contient aucun médecin, patient ou rendez-vous.

## Conseiller LLM (optionnel)

Le module **Agents & automatisation** peut interroger l’API OpenAI pour obtenir un avis de planification. Il ne transmet que les créneaux, durées, spécialités et priorités ; aucun nom, téléphone ou motif médical n’est envoyé.

```powershell
pip install -r requirements.txt
setx OPENAI_API_KEY "votre-cle-api"
```

Fermez et rouvrez le terminal après `setx`, puis relancez l’application. Le modèle par défaut peut être changé en définissant la variable `OPENAI_MODEL`.

### Utiliser Groq à la place d’OpenAI

L’application accepte aussi l’API Groq, via son endpoint compatible OpenAI. Dans **cmd**, configurez une nouvelle clé Groq puis lancez l’application :

```bat
set /p GROQ_API_KEY=Collez votre nouvelle cle Groq :
set LLM_PROVIDER=groq
set GROQ_MODEL=openai/gpt-oss-20b
python app.py
```

Ne placez jamais une clé dans le code source. La clé saisie ainsi reste limitée à la fenêtre de terminal en cours.
