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

## Nouveau fonctionnement avec secrétariat

1. L'administrateur se connecte et ouvre **Secrétaires** dans le menu. Il crée un compte (identifiant et mot de passe d'au moins 8 caractères). Aucun compte secrétaire n'est créé automatiquement.
2. Le patient se connecte, ouvre **Demander un rendez-vous**, choisit une spécialité et indique une disponibilité de début à fin (30 minutes à 31 jours). Sa demande reste en attente.
3. La secrétaire se connecte avec le compte créé. Elle voit **Gestion des rendez-vous**, les demandes et des suggestions calculées selon les horaires, la disponibilité et les rendez-vous confirmés. Elle choisit le médecin et le créneau, confirme, refuse, modifie ou annule. La priorité est administrative, pas un triage médical.
4. Le patient suit les statuts : en_attente, confirme, refuse, annule. Le médecin voit uniquement ses consultations confirmées.
5. L'administrateur, le médecin et le patient ne peuvent pas confirmer via les routes du secrétariat. L'assistant secrétaire liste les demandes sans identité patient et propose des créneaux ; il ne dispose d'aucun outil d'écriture.

## Migration et sécurité

Arrêter toute ancienne instance avant le démarrage. Au premier lancement, la migration sauvegarde la base SQLite existante dans un fichier `.db.avant-secretariat-*.bak` à côté de la base, vérifie la sauvegarde, puis préserve les identifiants et données des rendez-vous et des comptes. Les anciens statuts sont normalisés. Les conflits historiques éventuels ne sont pas effacés ; examiner ceux-ci manuellement. Les nouvelles confirmations utilisent `BEGIN IMMEDIATE`, la détection d'intervalles du médecin ET du patient et des triggers SQLite. Les créneaux adjacents sont autorisés. Toute proposition est vérifiée de nouveau lors de la confirmation. Tous les formulaires POST sont protégés par CSRF, y compris la déconnexion. Les comptes de démonstration ne sont pas adaptés à la production.

Le fichier historique app.py, sur une autre base, n'est pas l'entrée de cette version ; utiliser exclusivement hospital_portal.py.

## Tests

```powershell
python -m unittest discover -s tests -v
```

Les six scénarios historiques sont conservés ; la déconnexion passe de GET à POST pour la protection CSRF. Trois scénarios supplémentaires couvrent le secrétariat, les conflits simultanés et la migration. Les appels réels Groq ne sont pas testés automatiquement.

L'application reste un prototype universitaire local, sans vérification professionnelle externe ni gestion complète de sécurité de production. Les images de démonstration ont été générées pour le projet. L'ancienne application app.py est conservée pour compatibilité et utilise le port 5000.
