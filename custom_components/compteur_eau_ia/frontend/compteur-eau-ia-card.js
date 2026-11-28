/*
 * Compteur d'eau IA — carte Lovelace livrée avec l'intégration compteur_eau_ia.
 * Aucune configuration requise : la carte trouve seule les entités du compteur.
 *
 *   type: custom:compteur-eau-ia-card
 *   device: …           # facultatif, s'il y a plusieurs compteurs
 *   show_photo: false   # dernière photo envoyée à l'IA
 *   show_setup: false   # mode réglage : aperçu, flash, cadre de lecture, qualité de l'image
 */
const CE_VERSION = "1.1.0";
const CE_DOMAIN = "compteur_eau_ia";
const HELP_KEYS = ["index", "status", "photo", "setup", "frame", "quality"];
const BLOCKS = ["show_photo", "show_setup"];

const CE_I18N = {
  fr: {
    title: "Compteur d'eau",
    index: "Index", today: "Aujourd'hui", flow: "Débit moyen", validated: "Validé", never: "jamais",
    readNow: "Lire maintenant", reading: "Lecture…",
    status: "État", rejected: "lectures rejetées",
    noIndex: "Pas encore d'index : deux lectures concordantes le valideront, ou saisissez-le avec l'action « Corriger l'index ».",
    states: {
      waiting: "En attente", reading: "Lecture en cours", checking: "Vérification (2ᵉ photo)", ok: "OK",
      unreadable: "Illisible", dark: "Rejetée : photo trop sombre", decrease: "Rejetée : index en baisse", too_high: "Rejetée : hausse trop forte", error: "Erreur",
    },
    reasons: {
      waiting: "La prochaine photo sera prise à l'heure prévue.",
      reading: "Photo prise : l'IA lit l'index.",
      checking: "La lecture était douteuse : une seconde photo va la vérifier.",
      ok: "La dernière lecture a été acceptée.",
      unreadable: "L'IA n'a pas pu lire l'index. Vérifiez le cadrage et le flash avec le mode réglage.",
      dark: "La photo était presque noire, elle n'a pas été envoyée à l'IA. Vérifiez que le flash s'allume, et augmentez son intensité ou son délai dans le mode réglage.",
      decrease: "L'index lu était plus bas que le précédent, la lecture a été rejetée. Si l'index enregistré est faux, corrigez-le avec l'action « Corriger l'index ».",
      too_high: "La hausse dépassait le débit maximal plausible, la lecture a été rejetée. Si le débit était réel, augmentez « Débit maximal plausible » dans Configurer.",
      error: "La photo ou l'IA n'a pas répondu. Vérifiez la caméra et l'IA dans Configurer.",
    },
    photo: "Dernière photo envoyée à l'IA", noPhoto: "Pas encore de photo.",
    setup: "Mode réglage", setupOn: "Actif encore {s}", setupOff: "Arrêté", start: "Démarrer", stop: "Arrêter",
    preview: "Aperçu", flashBrightness: "Intensité du flash", flashDelay: "Délai du flash",
    frame: "Cadre de lecture", left: "Gauche", top: "Haut", width: "Largeur", height: "Hauteur",
    quality: "Qualité de l'image", sharpness: "Netteté", brightness: "Luminosité", glare: "Reflets",
    notFound: "Compteur d'eau IA introuvable. Vérifiez que l'intégration est configurée.",
    ed: { name: "Titre", device: "Compteur (s'il y en a plusieurs)", show_photo: "Dernière photo", show_setup: "Mode réglage" },
    help: {
      index: "L'index est lu par l'IA de Home Assistant sur une photo du compteur, puis vérifié avant d'être accepté. C'est lui qu'il faut choisir dans le tableau de bord Énergie, rubrique Eau. « Aujourd'hui » compte les litres depuis minuit ; le débit moyen est calculé entre les deux dernières lectures acceptées.",
      status: "Chaque lecture est contrôlée : un index plus bas, une hausse plus rapide que le débit maximal plausible ou une photo illisible déclenchent une seconde photo, puis le rejet si le doute se confirme. Les photos rejetées sont gardées dans Médias pour comprendre l'erreur.",
      photo: "C'est exactement ce que l'IA a reçu : la photo recadrée selon le cadre de lecture. Si les chiffres y sont flous, coupés ou cachés par un reflet, corrigez le réglage avec le mode réglage.",
      setup: "Le mode réglage allume le flash et met l'aperçu à jour chaque seconde, pendant 10 minutes au plus. Réglez l'intensité du flash pour éviter les reflets sur la vitre, et le délai pour laisser la caméra ajuster son exposition.",
      frame: "Seule la zone du cadre est envoyée à l'IA : entourez les rouleaux de chiffres, avec un peu de marge. Les valeurs sont en pourcentage de la photo, à partir du coin en haut à gauche. Le cadre est dessiné sur l'aperçu.",
      quality: "Mesures de la zone du cadre, pour comparer deux réglages. Netteté : plus c'est haut, plus c'est net. Luminosité : visez le milieu, ni trop sombre ni brûlé. Reflets : la part de pixels presque blancs, à garder la plus basse possible.",
    },
  },
  en: {
    title: "Water meter",
    index: "Index", today: "Today", flow: "Average flow", validated: "Validated", never: "never",
    readNow: "Read now", reading: "Reading…",
    status: "Status", rejected: "readings rejected",
    noIndex: "No index yet: two matching readings will validate it, or enter it with the \"Correct the index\" action.",
    states: {
      waiting: "Waiting", reading: "Reading", checking: "Checking (2nd photo)", ok: "OK",
      unreadable: "Unreadable", dark: "Rejected: photo too dark", decrease: "Rejected: index lower", too_high: "Rejected: rise too high", error: "Error",
    },
    reasons: {
      waiting: "The next photo will be taken at the scheduled time.",
      reading: "Photo taken: the AI is reading the index.",
      checking: "The reading was doubtful: a second photo will check it.",
      ok: "The last reading was accepted.",
      unreadable: "The AI could not read the index. Check the framing and the flash with the setup mode.",
      dark: "The photo was almost black, so it was not sent to the AI. Check that the flash turns on, and raise its brightness or delay in the setup mode.",
      decrease: "The index read was lower than the previous one, so the reading was rejected. If the stored index is wrong, correct it with the \"Correct the index\" action.",
      too_high: "The rise exceeded the maximum plausible flow, so the reading was rejected. If the flow was real, raise \"Maximum plausible flow\" in Configure.",
      error: "The photo or the AI did not answer. Check the camera and the AI in Configure.",
    },
    photo: "Last photo sent to the AI", noPhoto: "No photo yet.",
    setup: "Setup mode", setupOn: "Active for {s} more", setupOff: "Off", start: "Start", stop: "Stop",
    preview: "Preview", flashBrightness: "Flash brightness", flashDelay: "Flash delay",
    frame: "Reading frame", left: "Left", top: "Top", width: "Width", height: "Height",
    quality: "Image quality", sharpness: "Sharpness", brightness: "Brightness", glare: "Glare",
    notFound: "AI water meter not found. Make sure the integration is set up.",
    ed: { name: "Title", device: "Meter (if there are several)", show_photo: "Last photo", show_setup: "Setup mode" },
    help: {
      index: "The index is read by the Home Assistant AI on a photo of the meter, then checked before being accepted. This is the one to pick in the Energy dashboard, Water section. \"Today\" counts the litres since midnight; the average flow is computed between the last two accepted readings.",
      status: "Every reading is checked: a lower index, a rise faster than the maximum plausible flow or an unreadable photo trigger a second photo, then a rejection if the doubt is confirmed. Rejected photos are kept in Media to understand the error.",
      photo: "This is exactly what the AI received: the photo cropped to the reading frame. If the digits are blurry, cut or hidden by glare, fix the settings with the setup mode.",
      setup: "The setup mode turns the flash on and refreshes the preview every second, for 10 minutes at most. Adjust the flash brightness to avoid glare on the glass, and the delay to let the camera adjust its exposure.",
      frame: "Only the area inside the frame is sent to the AI: surround the digit wheels with a small margin. Values are a percentage of the photo, from the top left corner. The frame is drawn on the preview.",
      quality: "Measurements of the frame area, to compare two settings. Sharpness: the higher, the sharper. Brightness: aim for the middle, neither dark nor burnt. Glare: the share of almost white pixels, keep it as low as possible.",
    },
  },
};

const ceNum = (v) => {
  const n = parseFloat(v);
  return isNaN(n) ? null : n;
};
const ceEsc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

const FRAME = [["crop_left", "left"], ["crop_top", "top"], ["crop_width", "width"], ["crop_height", "height"]];
const SIG_KEYS = ["index", "today", "average_flow", "status", "last_valid", "last_photo", "setup_mode",
  "flash_brightness", "flash_delay", "crop_left", "crop_top", "crop_width", "crop_height", "sharpness", "brightness", "glare"];

class CompteurEauIACard extends HTMLElement {
  static getConfigElement() {
    return document.createElement("compteur-eau-ia-card-editor");
  }
  static getStubConfig() {
    return {};
  }
  setConfig(config) {
    this._config = { ...(config || {}) };
    this._sig = null;
    if (this._hass) this._render();
  }
  set hass(hass) {
    this._hass = hass;
    this._render();
  }
  getCardSize() {
    return 4;
  }
  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: "auto" };
  }
  disconnectedCallback() {
    clearInterval(this._timer);
    this._timer = null;
  }
  connectedCallback() {
    if (this._hass) {
      this._sig = null;
      this._render();
    }
  }
  get _lang() {
    return (this._hass?.locale?.language || this._hass?.language || "en").slice(0, 2);
  }
  get _t() {
    return CE_I18N[this._lang] || CE_I18N.en;
  }
  _nf(v, d = 0) {
    return new Intl.NumberFormat(this._hass.locale?.language || this._lang, { minimumFractionDigits: d, maximumFractionDigits: d }).format(v);
  }

  /* entités de l'intégration, par appareil et translation_key (jamais par entity_id) */
  _resolve() {
    const all = Object.values(this._hass.entities || {}).filter((e) => e.platform === CE_DOMAIN);
    if (!all.length) return null;
    const dev = this._config.device && all.some((e) => e.device_id === this._config.device)
      ? this._config.device
      : (all.find((e) => e.translation_key === "index") || all[0]).device_id;
    const byKey = {};
    for (const e of all) if (e.device_id === dev && e.translation_key) byKey[e.translation_key] = e.entity_id;
    return { dev, byKey };
  }
  _st(key) {
    const id = this._e.byKey[key];
    return id ? this._hass.states[id] : undefined;
  }
  _val(key) {
    const s = this._st(key);
    return s ? ceNum(s.state) : null;
  }
  _pic(key) {
    const s = this._st(key);
    const url = s?.attributes?.entity_picture;
    if (!url || s.state === "unavailable") return null;
    return `${url}${url.includes("?") ? "&" : "?"}t=${Date.now()}`;
  }

  _render() {
    if (!this._hass || !this._config || this._dragging) return;
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    this._e = this._resolve();
    if (!this._e) {
      this.shadowRoot.innerHTML = `<style>${CE_STYLE}</style><ha-card class="empty">${ceEsc(this._t.notFound)}</ha-card>`;
      return;
    }
    const parts = SIG_KEYS.map((k) => {
      const s = this._st(k);
      return s ? `${s.state}|${s.last_updated}` : "";
    });
    const sig = `${parts.join(";")}|${this._lang}|${this._busy ? 1 : 0}`;
    if (sig === this._sig) return;
    this._sig = sig;
    const t = this._t;
    const c = this._config;
    const devName = this._hass.devices?.[this._e.dev]?.name_by_user || this._hass.devices?.[this._e.dev]?.name;
    const ib = (k) => `<button class="ib" data-help="${k}" aria-label="${ceEsc(t.help[k].split(".")[0])}" aria-expanded="${this._open === k}">i</button>`;
    const hp = (k) => `<div class="help ${this._open === k ? "show" : ""}" data-for="${k}" role="note">${ceEsc(t.help[k])}</div>`;
    const setupOn = this._st("setup_mode")?.state === "on";
    this.shadowRoot.innerHTML = `
      <style>${CE_STYLE}</style>
      <ha-card>
        <div class="head"><span class="title">${ceEsc(c.name || devName || t.title)}</span></div>
        ${this._index(ib, hp)}
        ${this._status(ib, hp)}
        ${c.show_photo ? this._photo(ib, hp) : ""}
        ${c.show_setup ? this._setup(ib, hp, setupOn) : ""}
      </ha-card>`;
    this._wire(c.show_setup && setupOn);
  }

  /* ---- Index */
  _index(ib, hp) {
    const t = this._t;
    const idx = this._val("index");
    const prec = this._hass.entities?.[this._e.byKey.index]?.display_precision ?? 3;
    const today = this._val("today");
    const flow = this._val("average_flow");
    const lv = this._st("last_valid")?.state;
    const when = lv && !["unknown", "unavailable"].includes(lv)
      ? new Intl.DateTimeFormat(this._hass.locale?.language || this._lang, { dateStyle: "short", timeStyle: "short" }).format(new Date(lv))
      : t.never;
    return `<div class="block">
      <div class="bt">${ceEsc(t.index)}${ib("index")}<span class="grow"></span>
        <button class="chip" data-act="read" ${this._busy ? "disabled" : ""}>${ceEsc(this._busy ? t.reading : t.readNow)}</button></div>
      ${hp("index")}
      <div class="big" data-more="index">${idx === null ? "—" : `${this._nf(idx, prec)} <small>m³</small>`}</div>
      ${idx === null ? `<div class="reason">${ceEsc(t.noIndex)}</div>` : ""}
      <div class="tiles">
        <div data-more="today"><span>${ceEsc(t.today)}</span><b>${today === null ? "—" : `${this._nf(today)} L`}</b></div>
        <div data-more="average_flow"><span>${ceEsc(t.flow)}</span><b>${flow === null ? "—" : `${this._nf(flow)} L/h`}</b></div>
        <div data-more="last_valid"><span>${ceEsc(t.validated)}</span><b>${ceEsc(when)}</b></div>
      </div>
    </div>`;
  }

  /* ---- État, toujours avec sa raison */
  _status(ib, hp) {
    const t = this._t;
    const s = this._st("status");
    const state = s?.state;
    const label = t.states[state] || state || "—";
    const reason = t.reasons[state] || "";
    const err = state === "error" && s?.attributes?.last_error ? ` (${s.attributes.last_error})` : "";
    const rej = s?.attributes?.rejected_count || 0;
    const bad = ["unreadable", "dark", "decrease", "too_high", "error"].includes(state);
    return `<div class="block">
      <div class="bt">${ceEsc(t.status)}${ib("status")}</div>
      ${hp("status")}
      <div class="row" data-more="status"><b class="${bad ? "warn" : ""}">${ceEsc(label)}</b>${rej ? `<span>${this._nf(rej)} ${ceEsc(t.rejected)}</span>` : ""}</div>
      ${reason ? `<div class="reason">${ceEsc(reason + err)}</div>` : ""}
    </div>`;
  }

  /* ---- Dernière photo */
  _photo(ib, hp) {
    const t = this._t;
    const src = this._pic("last_photo");
    return `<div class="block">
      <div class="bt">${ceEsc(t.photo)}${ib("photo")}</div>
      ${hp("photo")}
      ${src ? `<img class="pic" alt="${ceEsc(t.photo)}" src="${ceEsc(src)}" data-more="last_photo">` : `<div class="reason">${ceEsc(t.noPhoto)}</div>`}
    </div>`;
  }

  /* ---- Mode réglage */
  _slider(key, label) {
    const s = this._st(key);
    if (!s) return "";
    const a = s.attributes || {};
    const v = ceNum(s.state) ?? a.min ?? 0;
    return `<label class="sl"><span>${ceEsc(label)}</span>
      <input type="range" data-key="${key}" min="${a.min ?? 0}" max="${a.max ?? 100}" step="${a.step ?? 1}" value="${v}">
      <b data-out="${key}">${this._nf(v, (a.step ?? 1) < 1 ? 1 : 0)} ${ceEsc(a.unit_of_measurement || "")}</b></label>`;
  }
  _setup(ib, hp, on) {
    const t = this._t;
    const rem = this._st("setup_mode")?.attributes?.remaining_seconds;
    const remTxt = rem ? `${Math.floor(rem / 60)}:${String(Math.round(rem % 60)).padStart(2, "0")}` : "";
    const src = this._pic("preview");
    const q = (k, unit) => {
      const v = this._val(k);
      return `<div data-more="${k}"><span>${ceEsc(t[k])}</span><b>${v === null ? "—" : `${this._nf(v, k === "glare" ? 1 : 0)}${unit}`}</b></div>`;
    };
    return `<div class="block">
      <div class="bt">${ceEsc(t.setup)}${ib("setup")}<span class="grow"></span>
        <span class="muted small">${ceEsc(on ? t.setupOn.replace("{s}", remTxt) : t.setupOff)}</span>
        <button class="chip ${on ? "sel" : ""}" data-act="setup">${ceEsc(on ? t.stop : t.start)}</button></div>
      ${hp("setup")}
      ${src ? `<img class="pic" alt="${ceEsc(t.preview)}" src="${ceEsc(src)}" data-live="preview">` : ""}
      ${this._slider("flash_brightness", t.flashBrightness)}
      ${this._slider("flash_delay", t.flashDelay)}
    </div>
    <div class="block">
      <div class="bt">${ceEsc(t.frame)}${ib("frame")}</div>
      ${hp("frame")}
      ${FRAME.map(([k, l]) => this._slider(k, t[l])).join("")}
    </div>
    <div class="block">
      <div class="bt">${ceEsc(t.quality)}${ib("quality")}</div>
      ${hp("quality")}
      <div class="tiles">${q("sharpness", "")}${q("brightness", " %")}${q("glare", " %")}</div>
    </div>`;
  }

  _more(key) {
    const entityId = this._e.byKey[key];
    if (entityId) this.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId }, bubbles: true, composed: true }));
  }

  _wire(live) {
    const root = this.shadowRoot;
    root.querySelectorAll(".ib").forEach((b) =>
      b.addEventListener("click", (ev) => {
        ev.stopPropagation();
        const k = b.dataset.help;
        this._open = this._open === k ? null : k;
        root.querySelectorAll(".help").forEach((h) => h.classList.toggle("show", h.dataset.for === this._open));
        root.querySelectorAll(".ib").forEach((x) => x.setAttribute("aria-expanded", String(x.dataset.help === this._open)));
      })
    );
    root.querySelector("ha-card").addEventListener("click", () => {
      if (!this._open) return;
      this._open = null;
      root.querySelectorAll(".help").forEach((h) => h.classList.remove("show"));
      root.querySelectorAll(".ib").forEach((x) => x.setAttribute("aria-expanded", "false"));
    });
    root.querySelectorAll("[data-more]").forEach((el) => el.addEventListener("click", () => this._more(el.dataset.more)));
    root.querySelector('[data-act="read"]')?.addEventListener("click", async (ev) => {
      ev.stopPropagation();
      const entity_id = this._e.byKey.read_now;
      if (!entity_id) return;
      this._busy = true;
      this._render();
      try {
        await this._hass.callService("button", "press", { entity_id });
      } finally {
        setTimeout(() => {
          this._busy = false;
          this._sig = null;
          this._render();
        }, 3000);
      }
    });
    root.querySelector('[data-act="setup"]')?.addEventListener("click", (ev) => {
      ev.stopPropagation();
      const on = this._st("setup_mode")?.state === "on";
      this._hass.callService("switch", on ? "turn_off" : "turn_on", { entity_id: this._e.byKey.setup_mode });
    });
    root.querySelectorAll('input[type="range"]').forEach((inp) => {
      const out = root.querySelector(`[data-out="${inp.dataset.key}"]`);
      const unit = this._st(inp.dataset.key)?.attributes?.unit_of_measurement || "";
      const dec = parseFloat(inp.step) < 1 ? 1 : 0;
      inp.addEventListener("pointerdown", () => (this._dragging = true));
      inp.addEventListener("input", () => {
        if (out) out.textContent = `${this._nf(parseFloat(inp.value), dec)} ${unit}`;
      });
      inp.addEventListener("change", () => {
        this._dragging = false;
        this._hass.callService("number", "set_value", { entity_id: this._e.byKey[inp.dataset.key], value: parseFloat(inp.value) });
      });
    });
    clearInterval(this._timer);
    this._timer = null;
    if (live) {
      this._timer = setInterval(() => {
        const img = root.querySelector('[data-live="preview"]');
        const src = this._pic("preview");
        if (img && src) img.src = src;
      }, 1000);
    }
  }
}

class CompteurEauIACardEditor extends HTMLElement {
  setConfig(config) {
    this._config = { ...(config || {}) };
    this._render();
  }
  set hass(hass) {
    this._hass = hass;
    this._render();
  }
  _render() {
    if (!this._hass || !this._config) return;
    const lang = (this._hass.locale?.language || "en").slice(0, 2);
    const t = (CE_I18N[lang] || CE_I18N.en).ed;
    if (!this._form) {
      this._form = document.createElement("ha-form");
      this._form.schema = [
        { name: "name", selector: { text: {} } },
        { name: "device", selector: { device: { integration: CE_DOMAIN } } },
        ...BLOCKS.map((name) => ({ name, selector: { boolean: {} } })),
      ];
      this._form.computeLabel = (s) => t[s.name] || s.name;
      this._form.addEventListener("value-changed", (ev) => {
        const cfg = { ...this._config, ...ev.detail.value };
        for (const k of Object.keys(cfg)) if (cfg[k] === "" || cfg[k] == null || cfg[k] === false) delete cfg[k];
        this._config = cfg;
        this.dispatchEvent(new CustomEvent("config-changed", { detail: { config: cfg }, bubbles: true, composed: true }));
      });
      this.appendChild(this._form);
    }
    this._form.hass = this._hass;
    this._form.data = { ...this._config };
  }
}

const CE_STYLE = `
  :host { display: block; --m: var(--secondary-text-color); --panel: rgba(127,127,127,.12); --line: rgba(127,127,127,.22); --water: #1e88e5; }
  ha-card { padding: 16px; display: flex; flex-direction: column; gap: 14px; container-type: inline-size; }
  ha-card.empty { color: var(--m); text-align: center; padding: 24px; }
  button { font: inherit; color: inherit; cursor: pointer; }
  .head .title { font-size: 1.15em; font-weight: 700; }
  .block { display: flex; flex-direction: column; gap: 8px; }
  .bt { display: flex; align-items: center; gap: 6px; font-size: .8em; text-transform: uppercase; letter-spacing: .06em; color: var(--m); font-weight: 600; }
  .grow { flex: 1; }
  .big { font-size: 2em; font-weight: 700; cursor: pointer; color: var(--water); }
  .big small { font-size: .5em; color: var(--m); font-weight: 500; }
  .tiles { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
  .tiles div { background: var(--panel); border-radius: 10px; padding: 8px; display: flex; flex-direction: column; gap: 2px; text-align: center; cursor: pointer; }
  .tiles span { font-size: .72em; color: var(--m); }
  .row { display: flex; justify-content: space-between; align-items: baseline; gap: 10px; font-size: .95em; cursor: pointer; }
  .row span { color: var(--m); font-size: .85em; }
  .warn { color: var(--warning-color, #ff9800); }
  .reason { font-size: .85em; color: var(--m); line-height: 1.4; }
  .pic { width: 100%; border-radius: 10px; background: var(--panel); display: block; }
  .sl { display: grid; grid-template-columns: 9em 1fr 5em; align-items: center; gap: 8px; font-size: .85em; }
  .sl span { color: var(--m); }
  .sl b { text-align: right; font-weight: 600; }
  .sl input { width: 100%; accent-color: var(--water); }
  .muted { color: var(--m); } .small { font-size: .85em; text-transform: none; letter-spacing: 0; font-weight: 500; }
  .chip { border: 1px solid var(--line); background: none; border-radius: 999px; padding: 2px 10px; font-size: .95em; text-transform: none; letter-spacing: 0; }
  .chip.sel { background: var(--water); border-color: var(--water); color: #fff; }
  .chip[disabled] { opacity: .6; cursor: default; }
  .ib { width: 17px; height: 17px; margin-left: 4px; border-radius: 50%; border: 1px solid currentColor; background: none; font-size: 11px;
        line-height: 15px; padding: 0; text-align: center; opacity: .6; font-style: italic; text-transform: none; letter-spacing: 0; font-weight: 600; flex: none; }
  .ib:hover, .ib:focus-visible { opacity: 1; }
  .help { display: none; font-size: .82em; line-height: 1.45; color: var(--m); }
  .help.show { display: block; }
  @container (max-width: 380px) {
    .sl { grid-template-columns: 1fr 4.5em; }
    .sl span { grid-column: 1 / -1; }
  }
`;

if (!customElements.get("compteur-eau-ia-card")) {
  customElements.define("compteur-eau-ia-card", CompteurEauIACard);
  customElements.define("compteur-eau-ia-card-editor", CompteurEauIACardEditor);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "compteur-eau-ia-card",
    name: "Compteur d'eau IA",
    description: "Index, consommation, état des lectures et mode réglage du compteur d'eau lu par IA",
    preview: true,
    documentationURL: "https://github.com/JVmaisGpeur/ha-compteur-eau-ia",
  });
  console.info(`%c COMPTEUR-EAU-IA-CARD %c v${CE_VERSION} `, "background:#1e88e5;color:#fff", "");
}
