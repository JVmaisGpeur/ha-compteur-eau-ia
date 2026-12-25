# Changelog

## 1.2.0
- **Chiffres des m³ mal lus** : les m³ ne changent que tous les 1 000 litres. Quand l'IA lit des m³ trop bas (« 0122 » ou « 0113 » au lieu de « 0123 ») mais les mêmes décimales, la lecture confirme l'index au lieu d'être rejetée comme une baisse. Le passage au m³ suivant (0123,998 → 0124,004) est reconnu même si l'IA lit encore 0123 : hausse de 100 L au plus, retenue seulement après une seconde photo concordante. Une hausse lue avec des m³ trop bas reste rejetée : l'IA qui se trompe sur les m³ se trompe souvent aussi sur les décimales. Une vraie baisse et une hausse trop forte restent rejetées comme avant. / Misread whole cubic metres are rebuilt from the decimals and the last validated index, including the rollover to the next m³.
- **Dernier rouleau** : avec 4 décimales, une baisse de moins d'1 litre est ignorée (avant : 0,3 L), car le dernier rouleau compte des dixièmes de litre et tourne sans arrêt. / With 4 decimals, a drop below 1 L is ignored.
- **Consigne de l'IA** : elle rappelle les m³ du dernier index validé (identiques, ou un de plus après le passage par zéro des décimales) ; les décimales sont toujours lues librement. / The AI is told the whole m³ of the last validated index.
- **Nettoyage à la suppression** : quand vous supprimez un compteur de Home Assistant, ses photos rejetées dans Médias et sa notification sont effacées avec ses données et ses entités, même si une lecture était en cours. Une mise à jour ou un redémarrage garde tout. / Deleting a meter also erases its rejected photos and notification; updates and restarts keep everything.
- Conseil : pour lire des chiffres, réglez la tâche IA sur un modèle « Flash » (pas « Lite ») avec une température de 0. / Tip: use a Flash model with temperature 0 for the AI task.

## 1.1.1
- **Compatibilité Home Assistant 2026.12** : la fiche de l'appareil est créée d'un seul tenant. Avec une adresse web JPEG comme source, Home Assistant 2026.12 aurait affiché un avertissement, et l'intégration aurait cessé de fonctionner en 2027.12. Aucun changement de comportement. / Home Assistant 2026.12 compatibility (device info built at once); no behaviour change.
- Un test vérifie qu'aucun usage obsolète ne revient. / A test guards against deprecated uses.

## 1.1.0
- **Plus de photo noire** : avec une caméra de Home Assistant, la première image (souvent gardée en mémoire par la caméra et prise avant le flash) est jetée, puis une nouvelle photo est prise avec le flash allumé. / The first camera image, often taken before the flash, is discarded.
- **Photo trop sombre** : une photo presque noire n'est plus envoyée à l'IA (aucune requête dépensée) ; nouvel état « Rejetée : photo trop sombre », avec sa raison dans la carte. / An almost black photo is no longer sent to the AI; new "Rejected: photo too dark" status.
- **Consigne de l'IA** : un rouleau entre deux chiffres, surtout le dernier qui tourne sans arrêt, n'est plus une raison de déclarer la lecture douteuse. / The AI no longer flags a reading as doubtful because a wheel is between two digits.

## 1.0.0 – première version / first release
- Lecture de l'index par une tâche IA de Home Assistant (`ai_task.generate_data`) à partir d'une photo, toutes les 15 min par défaut. / Index read by a Home Assistant AI task from a photo, every 15 min by default.
- Source : caméra de Home Assistant (firmware ESPHome « caméra simple » fourni pour ESP32-CAM, flash réglable) ou adresse web JPEG (module AI-on-the-edge). / Source: Home Assistant camera (bundled ESPHome firmware) or JPEG web address.
- Contrôles : baisse, hausse au-delà du débit maximal, illisible → photo de confirmation puis rejet ; premier index par deux lectures concordantes ; photos rejetées conservées dans Médias. / Plausibility checks with a confirmation photo; rejected photos kept in Media.
- Capteurs Index (tableau de bord Énergie), Consommation aujourd'hui, Débit moyen, État ; action `set_index` ; évènements `compteur_eau_ia_accepted` / `compteur_eau_ia_rejected`. / Sensors, `set_index` action, events.
- **Mode réglage** : flash allumé et caméra **Aperçu** en direct (10 min max), intensité et délai du flash réglables en direct, **cadre de lecture** (seule cette zone est envoyée à l'IA), capteurs **Netteté**, **Luminosité**, **Reflets**. / Setup mode with live preview, live flash settings, reading frame, sharpness/brightness/glare sensors.
- **Carte fournie** `custom:compteur-eau-ia-card`, sans installation séparée : index, consommation, état avec sa raison, bouton Lire maintenant ; blocs facultatifs Dernière photo et Mode réglage ; un bouton « i » par bloc, en français et en anglais. / Bundled card with an "i" button on every block.
- Assistant court : les réglages non indispensables sont dans **Réglages avancés**, replié. / Short wizard, advanced settings collapsed.
- Lecture à la demande **`read`** (renvoie l'index) et mesures nommées **`measure_start`** / **`measure_stop`** (litres consommés par un lave-linge, lave-vaisselle…), évènement `compteur_eau_ia_measure`. / On-demand reading and named measurements.
