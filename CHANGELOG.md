# Changelog

## 1.0.0 – première version / first release
- Lecture de l'index par une tâche IA de Home Assistant (`ai_task.generate_data`) à partir d'une photo, toutes les 15 min par défaut. / Index read by a Home Assistant AI task from a photo, every 15 min by default.
- Source : caméra de Home Assistant (firmware ESPHome « caméra simple » fourni pour ESP32-CAM, flash réglable) ou adresse web JPEG (module AI-on-the-edge). / Source: Home Assistant camera (bundled ESPHome firmware) or JPEG web address.
- Contrôles : baisse, hausse au-delà du débit maximal, illisible → photo de confirmation puis rejet ; premier index par deux lectures concordantes ; photos rejetées conservées dans Médias. / Plausibility checks with a confirmation photo; rejected photos kept in Media.
- Capteurs Index (tableau de bord Énergie), Consommation aujourd'hui, Débit moyen, État ; action `set_index` ; évènements `compteur_eau_ia_accepted` / `compteur_eau_ia_rejected`. / Sensors, `set_index` action, events.
- **Mode réglage** : flash allumé et caméra **Aperçu** en direct (10 min max), intensité et délai du flash réglables en direct, **cadre de lecture** (seule cette zone est envoyée à l'IA), capteurs **Netteté**, **Luminosité**, **Reflets**. / Setup mode with live preview, live flash settings, reading frame, sharpness/brightness/glare sensors.
- **Carte fournie** `custom:compteur-eau-ia-card`, sans installation séparée : index, consommation, état avec sa raison, bouton Lire maintenant ; blocs facultatifs Dernière photo et Mode réglage ; un bouton « i » par bloc, en français et en anglais. / Bundled card with an "i" button on every block.
- Correction : l'étape « Lecture » de l'assistant et les options ne s'affichaient pas (unité vide). / Fix: the Reading step and options could not be displayed.
- Assistant court : les réglages non indispensables sont dans **Réglages avancés**, replié. / Short wizard, advanced settings collapsed.
- Lecture à la demande **`read`** (renvoie l'index) et mesures nommées **`measure_start`** / **`measure_stop`** (litres consommés par un lave-linge, lave-vaisselle…), évènement `compteur_eau_ia_measure`. / On-demand reading and named measurements.
