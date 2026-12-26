# Compteur d'eau IA pour Home Assistant

🇬🇧 [English version](README.en.md)

L'**IA de Home Assistant lit l'index de votre compteur d'eau** sur une photo, toutes les 15 minutes (réglable). Plus de modèle à entraîner ni de zones à régler au pixel près : une caméra pointée sur le compteur, un flash réglable, et l'IA que vous utilisez déjà (Google Gemini, OpenAI, Ollama…).

- Index en m³ prêt pour le **tableau de bord Énergie** (rubrique Eau).
- **Contrôles de vraisemblance** : index en baisse, hausse impossible, chiffre illisible → seconde photo de confirmation, puis rejet si l'erreur se confirme.
- **Flash réglable** (intensité et délai) allumé juste avant chaque photo.
- **Mode réglage** : aperçu en direct avec le flash allumé, intensité réglable en temps réel, cadre de lecture autour des chiffres, mesures de netteté, de luminosité et de reflets.
- **Photos rejetées conservées** dans Médias pour comprendre les erreurs.
- **Firmware ESPHome fourni** pour un ESP32-CAM « caméra simple », ou utilisation d'un module AI-on-the-edge existant.
- Bilingue français / anglais.

## Prérequis

- Home Assistant **2025.8** ou plus récent (tâches IA avec pièces jointes).
- Une intégration d'IA qui fournit une **tâche IA** capable de lire une image, par exemple **Google Generative AI** (Gemini, gratuit dans la limite de ses quotas). Choisissez-la dans l'intégration ou comme IA par défaut : **Paramètres → Système → Général → Tâches IA**.
- Une photo du compteur : une caméra de Home Assistant **ou** une adresse web qui renvoie une image JPEG.

## Option 1 : firmware ESPHome « caméra simple » (recommandé)

Le fichier [`esphome/compteur-eau-esp32cam.yaml`](esphome/compteur-eau-esp32cam.yaml) transforme un **ESP32-CAM AI-Thinker** en caméra simple avec :

- une caméra (1024×768, image à la demande, pas de flux continu) ;
- une lumière **Flash** réglable de 0 à 100 % (LED GPIO4) ;
- signal Wi-Fi, temps de fonctionnement, bouton Redémarrer.

1. Dans le module complémentaire ESPHome : **Nouvel appareil**, puis collez le contenu du fichier (adaptez `name`, et `flip` / `mirror` si la caméra est montée à l'envers).
2. Renseignez `wifi_ssid`, `wifi_password` et `api_key` dans vos secrets (voir [`secrets.example.yaml`](esphome/secrets.example.yaml)).
3. Flashez l'ESP32-CAM (la première fois par câble USB-série, ensuite par Wi-Fi), puis ajoutez-le dans Home Assistant.

## Option 2 : module AI-on-the-edge existant

Gardez votre firmware : l'intégration récupère la photo à l'adresse `http://IP_DU_MODULE/capture_with_flashlight` (photo avec le flash intégré du module). Pensez à espacer les analyses propres au module, ou à les désactiver, pour qu'il réponde vite.

## Installation

1. HACS → menu ⋮ → **Dépôts personnalisés** → `https://github.com/JVmaisGpeur/ha-compteur-eau-ia`, catégorie **Intégration**.
2. Installez **Compteur d'eau IA**, puis redémarrez Home Assistant.
3. **Paramètres → Appareils et services → Ajouter une intégration → Compteur d'eau IA**, puis :
   - **Source de la photo** : une caméra de Home Assistant, ou une adresse web ;
   - **Flash** : avec le firmware ESPHome, choisissez la lumière « Flash » ;
   - **Lecture** : nombre de chiffres noirs (m³) et rouges (décimales), et si possible l'**index actuel** lu sur le compteur.

Le reste a une valeur par défaut, dans **Réglages avancés** (replié) : intensité (40 %) et délai (1,5 s) du flash, intervalle (15 min), débit maximal plausible (3 m³/h pour une maison), délai de confirmation, photos conservées, précisions pour l'IA. Tout se modifie ensuite dans **Configurer**.

**Suppression** : quand vous supprimez un compteur de Home Assistant, ses entités, ses données, ses photos rejetées dans Médias et sa notification sont effacées aussi. Retirez ensuite la carte de vos tableaux de bord.

## Carte

La carte est fournie avec l'intégration, sans installation séparée : **Modifier le tableau de bord → Ajouter une carte → Compteur d'eau IA**. Elle trouve seule le compteur (choisissez-le dans l'éditeur s'il y en a plusieurs).

- Toujours affichés : l'**index**, la consommation d'aujourd'hui, le débit moyen, l'heure de la dernière lecture validée, un bouton **Lire maintenant**, et l'**état** de la lecture avec sa raison et ce qu'il faut faire.
- Blocs à activer dans l'éditeur : **Dernière photo** (ce que l'IA a reçu) et **Mode réglage** (aperçu en direct, flash, cadre de lecture, qualité de l'image).
- Chaque bloc a son bouton « i » qui explique d'où viennent les chiffres. Français ou anglais selon la langue de Home Assistant, thèmes clair et sombre.

```yaml
type: custom:compteur-eau-ia-card
show_photo: true
show_setup: true
```

## Mode réglage (position, flash, netteté)

Dans la carte (bloc **Mode réglage** activé), ou sur la page de l'appareil (rubrique **Configuration**) :

1. Activez **Mode réglage** : le flash reste allumé et la caméra **Aperçu** se rafraîchit chaque seconde. Les lectures programmées attendent, et le mode s'arrête seul au bout de 10 min.
2. **Position** : orientez la caméra avec l'aperçu sous les yeux, puis ajustez le **cadre de lecture** (gauche, haut, largeur, hauteur en %) pour entourer uniquement les chiffres. Le cadre rouge apparaît sur l'aperçu, et seule cette zone est envoyée à l'IA : la lecture est plus fiable.
3. **Flash** : réglez l'**intensité du flash** en direct. Visez des **reflets** proches de 0 % et une **luminosité** entre 35 et 65 %.
4. **Netteté** : tournez doucement l'objectif de l'ESP32-CAM et arrêtez-vous quand la valeur **Netteté** est au plus haut. C'est une valeur relative : seule sa variation compte.
5. Désactivez le mode réglage, puis **Lire maintenant** pour vérifier : la caméra **Dernière photo** montre ce que l'IA a reçu.

| Réglage | Entité |
| --- | --- |
| Mode réglage | interrupteur |
| Intensité du flash (%), délai du flash (s) | nombres |
| Cadre de lecture : gauche, haut, largeur, hauteur (%) | nombres |
| Netteté, Luminosité (%), Reflets (%) | capteurs (diagnostic) |
| Aperçu | caméra : image complète avec le cadre et les mesures |

## Lecture à la demande et mesure d'un appareil (lave-linge, lave-vaisselle…)

**Lire maintenant avec le résultat** : l'action `compteur_eau_ia.read` prend une photo, fait lire l'index et renvoie le résultat. Si une lecture est déjà en cours, elle attend sa fin et renvoie son résultat.

```yaml
action: compteur_eau_ia.read
target:
  entity_id: sensor.compteur_d_eau_index
response_variable: lecture
# lecture["sensor.compteur_d_eau_index"] → index, fresh, status, ai_reading, validated_at
```

`fresh` vaut `true` si une lecture faite après la demande a confirmé l'index. Sinon, `index` est le dernier index validé avant la demande, par exemple si la photo a été rejetée.

**Mesurer un cycle** : `measure_start` mémorise l'index au début, `measure_stop` renvoie les litres consommés depuis.

```yaml
# Début de cycle
action: compteur_eau_ia.measure_start
target:
  entity_id: sensor.compteur_d_eau_index
data:
  name: lave_linge

# Fin de cycle
action: compteur_eau_ia.measure_stop
target:
  entity_id: sensor.compteur_d_eau_index
data:
  name: lave_linge
response_variable: mesure
# mesure["sensor.compteur_d_eau_index"] → liters, duration_minutes, start_index, end_index, reliable
```

- `reliable` vaut `true` si les deux index viennent de lectures faites au début et à la fin du cycle.
- Le résultat compte **toute l'eau** passée par le compteur pendant le cycle (chasse d'eau, robinet…). C'est une approximation de la consommation de l'appareil.
- La précision dépend des chiffres rouges : avec 3 décimales, à 1 L près.
- L'évènement `compteur_eau_ia_measure` est aussi émis, avec les mêmes données, pour une carte ou un SMS.
- Les mesures en cours survivent à un redémarrage de Home Assistant.

## Tableau de bord Énergie

**Paramètres → Tableaux de bord → Énergie → Consommation d'eau → Ajouter une source d'eau**, puis choisissez **« Compteur d'eau – Index »**. Vous pouvez y indiquer le prix du m³ pour suivre le coût.

N'ajoutez pas « Consommation aujourd'hui » au tableau Énergie : elle sert aux tableaux de bord classiques, le tableau Énergie calcule déjà la consommation à partir de l'index.

## Entités créées

| Entité | Rôle |
| --- | --- |
| **Index** (m³) | Dernier index validé. Type eau, cumulatif : pour le tableau de bord Énergie. |
| **Consommation aujourd'hui** (L) | Depuis minuit. |
| **Débit moyen** (L/h) | Entre les deux dernières lectures validées. 0 si l'index n'a pas bougé. |
| **État** | En attente, Lecture en cours, Vérification (2ᵉ photo), OK, Illisible, Rejetée : photo trop sombre, Rejetée : index en baisse, Rejetée : hausse trop forte, Erreur. |
| **Dernière photo** (caméra) | La photo envoyée à l'IA (recadrée). |
| **Aperçu** (caméra) | Image complète avec le cadre de lecture et les mesures. |
| Mode réglage, intensité et délai du flash, cadre de lecture | Réglages en direct (voir plus haut). |
| Netteté, Luminosité, Reflets | Mesures de la zone de lecture. |
| **Lire maintenant** (bouton) | Lance une lecture tout de suite. |
| Dernière lecture de l'IA, Dernière lecture validée | Diagnostic. |

## Comment une lecture est validée

1. Photo (flash allumé à l'intensité choisie ; avec une caméra de Home Assistant, la première image, souvent prise avant le flash, est jetée), puis demande à l'IA : l'index en texte et « lisible oui / non ». Une photo presque noire n'est pas envoyée à l'IA : elle compte comme une lecture douteuse (état « Rejetée : photo trop sombre » si la seconde photo l'est aussi).
2. Les m³ ne changent que tous les 1 000 litres : si l'IA lit des m³ plus bas que le dernier index validé (« 0122 » au lieu de « 0123 ») avec les mêmes décimales, la lecture **confirme l'index** au lieu d'être rejetée. Le **passage au m³ suivant** est reconnu même si l'IA lit encore les anciens m³ (0123,004 après 0123,998) : hausse de 100 L au plus, retenue après une seconde photo concordante. La consigne de l'IA rappelle aussi les m³ du dernier index validé. Pour lire des chiffres, préférez un modèle « Flash » (pas « Lite ») avec une température de 0 dans la tâche IA.
3. L'index est **accepté** s'il est supérieur ou égal au précédent et si la hausse correspond à un débit plausible. Une baisse de 3 unités du dernier chiffre au plus (et d'au moins 1 litre) est ignorée : c'est l'incertitude d'un rouleau entre deux chiffres.
4. Sinon, **seconde photo** après le délai de confirmation (2 min par défaut). Si elle est correcte, elle est retenue ; si l'erreur se confirme, la lecture est **rejetée** : l'index ne bouge pas, les deux photos sont enregistrées dans **Médias → compteur_eau_ia** avec la réponse de l'IA, et l'évènement `compteur_eau_ia_rejected` est émis.
5. Sans index connu, le premier index est validé par **deux lectures concordantes**.
6. Si l'IA lit le même index plus bas trois fois de suite, une notification propose de **corriger l'index** : l'index enregistré était peut-être faux.

## Corriger l'index

Action **Compteur d'eau IA : Corriger l'index** (`compteur_eau_ia.set_index`) :

```yaml
action: compteur_eau_ia.set_index
target:
  entity_id: sensor.compteur_d_eau_index
data:
  value: 1234.567
```

La correction ne crée pas de pic dans le tableau de bord Énergie : l'index est de type « total », une baisse n'est pas prise pour une remise à zéro.

## Être prévenu d'un rejet

```yaml
triggers:
  - trigger: event
    event_type: compteur_eau_ia_rejected
actions:
  - action: notify.notify
    data:
      message: "Compteur d'eau : lecture rejetée ({{ trigger.event.data.reason }}), IA : {{ trigger.event.data.readings }}"
```

L'évènement `compteur_eau_ia_accepted` (index, previous) est émis à chaque index validé.

## Conseils pour une bonne lecture

- Caméra **fixe et perpendiculaire** au compteur, à 8–12 cm ; mise au point de l'objectif de l'ESP32-CAM si l'image est floue.
- **Reflets** : baissez l'intensité du flash en mode réglage, ou ajoutez un diffuseur (papier calque, scotch blanc) devant la LED.
- Précisez la disposition dans **Précisions pour l'IA** si votre compteur est particulier, par exemple « The index is on the upper line ».
- **Quota gratuit** : une lecture toutes les 15 min fait 96 requêtes par jour, et une lecture douteuse en coûte deux. L'offre gratuite de Gemini peut être bien plus basse : fin 2026, nous avons constaté 20 requêtes par jour avec un modèle « Flash ». Une fois le quota épuisé, les lectures échouent jusqu'à sa remise à zéro. Pour rester dans cette limite, réglez l'**intervalle** sur 90 min ou plus (16 lectures par jour), ou passez à l'offre payante. Les quotas dépendent du modèle et changent : vérifiez le vôtre dans Google AI Studio. Il est partagé avec les autres intégrations qui utilisent la même clé et le même modèle.

## Licence

MIT – © 2026 JVmaisGpeur
