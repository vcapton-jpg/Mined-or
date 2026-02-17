# Sources de données (autorisées)

## Odds

| Source | Type | Usage | Note |
|--------|------|--------|------|
| **The Odds API** | API officielle | Odds pré-match et live (selon plan), tennis ATP/WTA | Clé API requise. Pas de scraping. CGU : usage API autorisé. |
| **Alternative** : Odds-API.com, API-Sports (si contrat) | Idem | Vérifier CGU avant usage. | |

**Ne pas utiliser** : scraping des sites Betclic, Winamax, etc.

## Matchs / fixtures / historique

| Source | Type | Usage | Note |
|--------|------|--------|------|
| **Jeff Sackmann – tennis_atp / tennis_wta** (GitHub) | CSV publics | Résultats matchs, classements, stats dérivables | Licence à respecter (attribution). Téléchargement direct, pas de scraping. |
| **The Odds API** | API | Événements à venir (fixtures) + odds | Pour remplir la table `matches` des matchs à venir. |
| **Alternative** : API-Sports (Tennis), Sportradar | API sous contrat | Si budget et droits négociés. | |

## News / signaux (NLP)

- Agrégation **RSS** ou **APIs** de médias sportifs publics.
- Respect strict de **robots.txt** et CGU des sites.
- Si une source est douteuse : utiliser uniquement des flux officiels (ex. RSS ATP/WTA si disponibles) ou abandonner la source.

## Stats publiques

- **Tennis Abstract**, **Ultimate Tennis Statistics** : vérifier robots.txt avant tout crawl ; privilégier des exports ou APIs officiels si disponibles.
- Calculs **ELO / hold-break** à partir des données Sackmann (résultats + scores de sets) : pas de scraping externe.
