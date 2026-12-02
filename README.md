# SmartHealth 2026 - Demonstrateur Gestion des Consultations

Ce depot contient un demonstrateur Python du sous-systeme **Gestion des Consultations**. Il illustre les limites hexagonales, les evenements metier et une separation CQRS en memoire. Il ne constitue pas une plateforme medicale de production.

## Prerequis et commandes

Python 3.11 ou plus est declare dans `pyproject.toml`. Le demonstrateur n'a aucune dependance externe et ne necessite pas d'installation de paquet.

Depuis le dossier `smarthealth_code` :

```bash
PYTHONPATH=src python3.11 -m unittest discover -s tests -v
PYTHONPATH=src python3.11 -m smarthealth.consultations.demo
```

La demonstration affiche une consultation dans l'historique, avec le statut `confirmed`, et deux evenements emis (demande puis decision).

## Organisation et responsabilites

```text
src/smarthealth/consultations/
  domain.py                 Entite, statuts et transitions metier
  events.py                 Evenements metier immuables et identifies
  ports.py                  Interfaces de repository, lecture, disponibilite et consommation
  application/commands.py   Demande, decision et annulation
  application/queries.py    Lecture de l'historique via son port
  adapters/in_memory.py     Repository, publisher, consommateur et projection memoire
  demo.py                   Cablage et scenario executable de bout en bout
tests/test_consultations.py Tests des regles, commandes, evenements et projection
docs/architecture.md        Decisions et perimetre de l'architecture cible
docs/*.png                 Diagrammes de l'architecture cible, pas de composants livres
```

## Architecture hexagonale

Le domaine (`Consultation`) ne depend ni des cas d'utilisation ni d'une technologie. Il controle les transitions `PENDING -> CONFIRMED`, `PENDING -> REJECTED` et l'annulation depuis `PENDING` ou `CONFIRMED`. Les violations sont exprimees par des erreurs metier.

Les handlers de commandes orchestrent disponibilite, chargement, transition, sauvegarde et publication. Ils utilisent les ports definis dans `ports.py`. Les adaptateurs en memoire implementent ces ports ; le domaine ne les importe pas. Le query handler depend uniquement du port de lecture, pas du repository d'ecriture.

## Evenements et CQRS

Le flux effectif du demonstrateur est synchrone et en memoire :

```text
RequestConsultation -> repository memoire -> ConsultationRequested
  -> publisher -> consommateur -> projection d'historique
ValidateConsultation -> repository memoire -> ConsultationDecisionRecorded
  -> publisher -> consommateur -> projection d'historique
GetConsultationHistory -> projection d'historique
```

`ConsultationRequested`, `ConsultationDecisionRecorded` et `ConsultationCancelled` decrivent des faits deja acceptes. Ils sont emis apres la transition metier et la sauvegarde en memoire. Chaque evenement porte un identifiant ; la projection memorise les identifiants deja traites et stocke une seule ligne par consultation. Une livraison repetee du meme evenement est donc sans effet.

Le write model est l'agregat conserve par le repository. Le read model est une projection dediee, alimentee uniquement par les evenements recus. Ce CQRS est logique : les deux modeles vivent dans le meme processus, sans base ni broker distribue.

## Scenarios couverts

- Demande valide cree une consultation `pending`, emet `ConsultationRequested` et ajoute une ligne a l'historique.
- Le praticien assigne accepte ou refuse ; l'etat, l'evenement et la projection suivent la decision.
- Un praticien non assigne ne peut pas decider. Une consultation refusee ne peut pas etre annulee.
- Le patient ou le praticien assigne peut annuler une consultation en attente ou confirmee.
- Les entrees invalides ne sont ni sauvegardees ni publiees ; les evenements rejoues ne dupliquent pas l'historique.

## Limites du demonstrateur

Le repository et le publisher perdent leurs donnees a l'arret du processus. La distribution d'evenements est immediate et sans reprise, livraison durable, transaction partagee ou garantie en cas de panne. L'idempotence de la projection est en memoire et ne survit pas a un redemarrage. Aucun controle d'identite, consentement, audit, stockage medical, appel IoT ou IA n'est implemente.

Les diagrammes dans `docs/` decrivent une **architecture cible**, notamment PostgreSQL, bus d'evenements, composants d'identite, observabilite, RAG/MCP et service d'analyse d'images. Ils ne representent pas les composants disponibles dans ce depot.

## Evolutions de production envisageables

- Demarrer par un monolithe modulaire et extraire l'analyse lourde d'images medicales en composant independant si sa charge GPU et ses besoins de mise a l'echelle le justifient.
- Choisir REST pour les API publiques et l'interoperabilite ; evaluer gRPC pour les appels internes a contrat strict et a faible latence. Utiliser l'asynchrone pour les traitements differes et les notifications, sans en faire un substitut aux appels synchrones de commande/reponse.
- Avec une base transactionnelle, enregistrer l'agregat et l'evenement dans une meme transaction via un **Transactional Outbox**, puis publier l'Outbox vers un broker. L'Outbox n'est pas implemente ici. Les consommateurs persistants doivent dedupliquer durablement et tolerer les reprises.
- Completer la cible par des controles Zero-Trust (identite, consentement, relation de soin, finalite, region), des traces/metriques/journaux, ainsi que des objectifs FinOps et Green IT.
- Concevoir RAG/MCP comme un acces limite a des sources et outils autorises, avec validation clinique humaine ; ces elements restent documentaires.

Les donnees de la demonstration sont fictives. Ne jamais utiliser de vraies donnees de sante dans ce projet.