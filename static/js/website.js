/* FeWo-Baukasten: Belegungskalender, Preisrechner, Bildergalerie, Buchungsleiste.
   Ohne Bibliotheken. Ohne JavaScript bleibt das Formular voll nutzbar. */
(() => {
  "use strict";

  const MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"];
  const TAGE_KURZ = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
  const TAGE_LANG = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"];
  const TAGE_ADVERB = ["montags", "dienstags", "mittwochs", "donnerstags", "freitags", "samstags", "sonntags"];

  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const ausIso = (text) => {
    const teile = String(text || "").split("-").map(Number);
    if (teile.length !== 3 || teile.some(Number.isNaN)) return null;
    return new Date(teile[0], teile[1] - 1, teile[2]);
  };
  const plus = (d, tage) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + tage);
  const wochentag = (d) => (d.getDay() + 6) % 7;
  const nachteZwischen = (a, b) => Math.round((b - a) / 864e5);
  const kurz = (d) => `${d.getDate()}. ${MONATE[d.getMonth()]}`;
  const lang = (d) => `${TAGE_LANG[wochentag(d)]}, ${d.getDate()}. ${MONATE[d.getMonth()]} ${d.getFullYear()}`;
  const element = (tag, klasse, text) => {
    const el = document.createElement(tag);
    if (klasse) el.className = klasse;
    if (text !== undefined) el.textContent = text;
    return el;
  };

  class Belegungskalender {
    constructor(wurzel) {
      this.wurzel = wurzel;
      this.formular = document.querySelector(wurzel.dataset.formular);
      this.felder = {
        anreise: this.formular.querySelector('[name="anreise"]'),
        abreise: this.formular.querySelector('[name="abreise"]'),
      };
      this.preisbox = this.formular.querySelector("[data-preisbox]");
      this.hinweis = wurzel.querySelector("[data-hinweis]");
      this.monate = wurzel.querySelector("[data-monate]");
      this.zurueck = wurzel.querySelector("[data-zurueck]");
      this.vor = wurzel.querySelector("[data-vor]");
      this.zuruecksetzen = wurzel.querySelector("[data-zuruecksetzen]");
      this.anreise = null;
      this.abreise = null;
      this.fokus = null;
      this.breit = window.matchMedia("(min-width: 40rem)");
      this.laden();
    }

    async laden() {
      try {
        const antwort = await fetch(this.wurzel.dataset.quelle, { headers: { Accept: "application/json" } });
        if (!antwort.ok) throw new Error(String(antwort.status));
        this.daten = await antwort.json();
      } catch (fehler) {
        this.hinweis.textContent = "Der Kalender konnte nicht geladen werden. Tragen Sie Ihre Tage einfach ins Formular ein.";
        return;
      }
      this.belegt = new Set(this.daten.belegt);
      this.heute = ausIso(this.daten.heute);
      this.ende = ausIso(this.daten.bis);
      this.felderLesen();
      const start = this.anreise || this.heute;
      this.ansicht = new Date(start.getFullYear(), start.getMonth(), 1);
      this.fokus = this.anreise || this.heute;
      this.ereignisse();
      this.zeichnen();
      this.preisHolen();
    }

    felderLesen() {
      const a = ausIso(this.felder.anreise.value);
      const b = ausIso(this.felder.abreise.value);
      this.anreise = a && a >= this.heute ? a : null;
      this.abreise = this.anreise && b && b > this.anreise ? b : null;
    }

    felderSchreiben() {
      this.felder.anreise.value = this.anreise ? iso(this.anreise) : "";
      this.felder.abreise.value = this.abreise ? iso(this.abreise) : "";
    }

    ereignisse() {
      this.zurueck.addEventListener("click", () => this.blaettern(-1));
      this.vor.addEventListener("click", () => this.blaettern(1));
      this.zuruecksetzen.addEventListener("click", () => {
        this.anreise = null;
        this.abreise = null;
        this.felderSchreiben();
        this.zeichnen();
        this.preisHolen();
      });
      this.breit.addEventListener("change", () => this.zeichnen());
      Object.values(this.felder).forEach((feld) => feld.addEventListener("change", () => {
        this.felderLesen();
        if (this.anreise) this.ansicht = new Date(this.anreise.getFullYear(), this.anreise.getMonth(), 1);
        this.zeichnen();
        this.preisHolen();
      }));
      this.formular.querySelectorAll('[name="erwachsene"], [name="kinder"], [name="haustier"]').forEach((feld) => {
        feld.addEventListener("change", () => this.preisHolen());
      });
      this.monate.addEventListener("click", (ereignis) => {
        const knopf = ereignis.target.closest(".tag");
        if (knopf && knopf.getAttribute("aria-disabled") !== "true") this.waehlen(ausIso(knopf.dataset.tag));
      });
      this.monate.addEventListener("keydown", (ereignis) => this.tastatur(ereignis));
    }

    anzahlMonate() { return this.breit.matches ? 2 : 1; }

    blaettern(richtung) {
      const neu = new Date(this.ansicht.getFullYear(), this.ansicht.getMonth() + richtung, 1);
      if (richtung < 0 && neu < new Date(this.heute.getFullYear(), this.heute.getMonth(), 1)) return;
      if (richtung > 0 && neu > this.ende) return;
      this.ansicht = neu;
      this.fokus = neu < this.heute ? this.heute : neu;
      this.zeichnen();
    }

    saison(tag) {
      const t = iso(tag);
      let treffer = null;
      for (const s of this.daten.saisons) {
        if (s.von <= t && t <= s.bis && (!treffer || s.dauer < treffer.dauer)) treffer = s;
      }
      return treffer;
    }

    regeln(tag) {
      const s = this.saison(tag);
      return { min: (s && s.min) || this.daten.min, tage: s ? s.anreisetage : [] };
    }

    nachtFrei(tag) { return tag >= this.heute && tag <= this.ende && !this.belegt.has(iso(tag)); }

    alsAnreise(tag) {
      if (!this.nachtFrei(tag)) return false;
      const r = this.regeln(tag);
      if (r.tage.length && !r.tage.includes(wochentag(tag))) return false;
      for (let i = 1; i < r.min; i += 1) if (!this.nachtFrei(plus(tag, i))) return false;
      return true;
    }

    alsAbreise(tag) {
      if (!this.anreise || tag <= this.anreise) return false;
      if (nachteZwischen(this.anreise, tag) < this.regeln(this.anreise).min) return false;
      for (let d = this.anreise; d < tag; d = plus(d, 1)) if (!this.nachtFrei(d)) return false;
      return true;
    }

    waehlbar(tag) {
      if (this.anreise && !this.abreise && this.alsAbreise(tag)) return true;
      return this.alsAnreise(tag);
    }

    waehlen(tag) {
      if (this.anreise && !this.abreise && this.alsAbreise(tag)) {
        this.abreise = tag;
      } else if (this.alsAnreise(tag)) {
        this.anreise = tag;
        this.abreise = null;
      } else {
        return;
      }
      this.fokus = tag;
      this.felderSchreiben();
      this.zeichnen();
      this.preisHolen();
      const knopf = this.monate.querySelector(`[data-tag="${iso(tag)}"]`);
      if (knopf) knopf.focus();
    }

    tastatur(ereignis) {
      const schritte = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 };
      if (!(ereignis.key in schritte) && ereignis.key !== "PageUp" && ereignis.key !== "PageDown") return;
      ereignis.preventDefault();
      let ziel = this.fokus || this.heute;
      if (ereignis.key === "PageUp") ziel = new Date(ziel.getFullYear(), ziel.getMonth() - 1, ziel.getDate());
      else if (ereignis.key === "PageDown") ziel = new Date(ziel.getFullYear(), ziel.getMonth() + 1, ziel.getDate());
      else ziel = plus(ziel, schritte[ereignis.key]);
      if (ziel < this.heute || ziel > this.ende) return;
      this.fokus = ziel;
      const erster = this.ansicht;
      const letzter = new Date(erster.getFullYear(), erster.getMonth() + this.anzahlMonate(), 0);
      if (ziel < erster || ziel > letzter) this.ansicht = new Date(ziel.getFullYear(), ziel.getMonth(), 1);
      this.zeichnen();
      const knopf = this.monate.querySelector(`[data-tag="${iso(ziel)}"]`);
      if (knopf) knopf.focus();
    }

    zeichnen() {
      this.monate.replaceChildren();
      for (let m = 0; m < this.anzahlMonate(); m += 1) {
        this.monate.append(this.monat(new Date(this.ansicht.getFullYear(), this.ansicht.getMonth() + m, 1)));
      }
      const ersterMonat = new Date(this.heute.getFullYear(), this.heute.getMonth(), 1);
      this.zurueck.disabled = this.ansicht <= ersterMonat;
      this.vor.disabled = new Date(this.ansicht.getFullYear(), this.ansicht.getMonth() + this.anzahlMonate(), 1) > this.ende;
      this.zuruecksetzen.hidden = !this.anreise;
      this.hinweisSetzen();
    }

    monat(erster) {
      const wrapper = element("div", "monat");
      const titel = element("h3", "monat__titel", `${MONATE[erster.getMonth()]} ${erster.getFullYear()}`);
      titel.id = `monat-${iso(erster)}`;
      const tabelle = element("table", "monat__tabelle");
      tabelle.setAttribute("role", "grid");
      tabelle.setAttribute("aria-labelledby", titel.id);
      const kopf = element("tr");
      TAGE_KURZ.forEach((t, i) => {
        const th = element("th", "", t);
        th.scope = "col";
        th.abbr = TAGE_LANG[i];
        kopf.append(th);
      });
      const thead = element("thead");
      thead.append(kopf);
      const tbody = element("tbody");
      let zeile = element("tr");
      for (let i = 0; i < wochentag(erster); i += 1) zeile.append(element("td"));
      const tageImMonat = new Date(erster.getFullYear(), erster.getMonth() + 1, 0).getDate();
      for (let t = 1; t <= tageImMonat; t += 1) {
        const tag = new Date(erster.getFullYear(), erster.getMonth(), t);
        if (wochentag(tag) === 0 && zeile.children.length) { tbody.append(zeile); zeile = element("tr"); }
        const zelle = element("td");
        zelle.append(this.tagKnopf(tag));
        zeile.append(zelle);
      }
      while (zeile.children.length < 7) zeile.append(element("td"));
      tbody.append(zeile);
      tabelle.append(thead, tbody);
      wrapper.append(titel, tabelle);
      return wrapper;
    }

    tagKnopf(tag) {
      const knopf = element("button", "tag", String(tag.getDate()));
      knopf.type = "button";
      knopf.dataset.tag = iso(tag);
      const vergangen = tag < this.heute || tag > this.ende;
      const belegt = this.belegt.has(iso(tag));
      const istAnreise = this.anreise && iso(tag) === iso(this.anreise);
      const istAbreise = this.abreise && iso(tag) === iso(this.abreise);
      const imZeitraum = this.anreise && this.abreise && tag > this.anreise && tag < this.abreise;
      if (vergangen) knopf.classList.add("tag--vergangen");
      if (belegt && !vergangen) knopf.classList.add("tag--belegt");
      if (iso(tag) === iso(this.heute)) knopf.classList.add("tag--heute");
      if (istAnreise) knopf.classList.add("tag--anreise");
      if (istAbreise) knopf.classList.add("tag--abreise");
      if (imZeitraum) knopf.classList.add("tag--zeitraum");
      const waehlbar = !vergangen && this.waehlbar(tag);
      if (!waehlbar && !istAnreise) knopf.setAttribute("aria-disabled", "true");
      const nurAbreise = belegt && waehlbar && !istAnreise;
      if (nurAbreise) knopf.classList.add("tag--nur-abreise");
      let zustand = belegt ? "belegt" : "frei";
      if (nurAbreise) zustand = "belegt, als Abreisetag möglich";
      if (istAnreise) zustand = "Ihre Anreise";
      else if (istAbreise) zustand = "Ihre Abreise";
      else if (imZeitraum) zustand = "in Ihrem Zeitraum";
      else if (!vergangen && !waehlbar && !belegt) zustand = "an diesem Tag keine Anreise möglich";
      knopf.setAttribute("aria-label", `${lang(tag)}, ${zustand}`);
      if (istAnreise || istAbreise) knopf.setAttribute("aria-pressed", "true");
      knopf.tabIndex = this.fokus && iso(tag) === iso(this.fokus) ? 0 : -1;
      return knopf;
    }

    hinweisSetzen() {
      if (!this.anreise) {
        this.hinweis.textContent = "Wählen Sie Ihren Anreisetag.";
        return;
      }
      if (!this.abreise) {
        const r = this.regeln(this.anreise);
        this.hinweis.textContent = `Anreise ${kurz(this.anreise)}. Jetzt den Abreisetag wählen, mindestens ${r.min} Nächte.`;
        return;
      }
      const n = nachteZwischen(this.anreise, this.abreise);
      this.hinweis.textContent = `${kurz(this.anreise)} bis ${kurz(this.abreise)}, ${n} ${n === 1 ? "Nacht" : "Nächte"}`;
    }

    async preisHolen() {
      if (!this.preisbox) return;
      if (!this.anreise || !this.abreise) {
        const leer = element("p", "preisbox__leer");
        const tage = this.anreise ? this.regeln(this.anreise).tage : [];
        leer.textContent = tage.length
          ? `In dieser Zeit ist die Anreise ${tage.map((t) => TAGE_ADVERB[t]).join(" oder ")} möglich. Wählen Sie den Abreisetag, dann sehen Sie hier den Gesamtpreis.`
          : "Wählen Sie An- und Abreise, dann sehen Sie hier den Gesamtpreis.";
        this.preisbox.replaceChildren(leer);
        return;
      }
      const parameter = new URLSearchParams({ anreise: iso(this.anreise), abreise: iso(this.abreise) });
      ["erwachsene", "kinder"].forEach((name) => {
        const feld = this.formular.querySelector(`[name="${name}"]`);
        if (feld) parameter.set(name, feld.value);
      });
      const hund = this.formular.querySelector('[name="haustier"]');
      if (hund && hund.checked) parameter.set("haustier", "1");
      const nummer = (this.anfrage = (this.anfrage || 0) + 1);
      try {
        const antwort = await fetch(`${this.wurzel.dataset.preis}?${parameter}`, { headers: { Accept: "application/json" } });
        const angebot = await antwort.json();
        if (nummer !== this.anfrage) return;
        this.preisZeigen(angebot);
      } catch (fehler) {
        this.preisbox.replaceChildren(element("p", "preisbox__leer", "Der Preis lässt sich gerade nicht berechnen. Sie können trotzdem anfragen."));
      }
    }

    preisZeigen(angebot) {
      const teile = [];
      if (!angebot.ok) {
        angebot.fehler.forEach((text) => teile.push(element("p", "preisbox__fehler", text)));
        this.preisbox.replaceChildren(...teile);
        return;
      }
      const zeile = (links, rechts, klasse = "") => {
        const p = element("p", `preisbox__zeile ${klasse}`.trim());
        p.append(element("span", "", links), element("span", "", rechts));
        return p;
      };
      angebot.posten.forEach((posten) => teile.push(zeile(posten.text, posten.betrag)));
      teile.push(zeile("Gesamtpreis", angebot.gesamtpreis, "preisbox__zeile--summe"));
      if (angebot.kurbeitrag) {
        teile.push(zeile(angebot.kurbeitrag_text || "Kurbeitrag", angebot.kurbeitrag, "preisbox__zeile--leise"));
        teile.push(zeile("Zusammen", angebot.zu_zahlen, "preisbox__zeile--leise"));
      }
      this.preisbox.replaceChildren(...teile);
    }
  }

  class Galerie {
    constructor(liste) {
      this.knoepfe = [...liste.querySelectorAll("[data-gross]")];
      this.dialog = liste.closest("section").querySelector("[data-lightbox]");
      if (!this.dialog || typeof this.dialog.showModal !== "function") return;
      this.bild = this.dialog.querySelector("[data-bild]");
      this.text = this.dialog.querySelector("[data-text]");
      this.index = 0;
      this.knoepfe.forEach((knopf, i) => knopf.addEventListener("click", () => this.oeffnen(i)));
      this.dialog.querySelector("[data-zu]").addEventListener("click", () => this.dialog.close());
      this.dialog.querySelector("[data-zurueck]").addEventListener("click", () => this.zeigen(this.index - 1));
      this.dialog.querySelector("[data-vor]").addEventListener("click", () => this.zeigen(this.index + 1));
      this.dialog.addEventListener("click", (ereignis) => { if (ereignis.target === this.dialog) this.dialog.close(); });
      this.dialog.addEventListener("keydown", (ereignis) => {
        if (ereignis.key === "ArrowLeft") this.zeigen(this.index - 1);
        if (ereignis.key === "ArrowRight") this.zeigen(this.index + 1);
      });
      this.dialog.addEventListener("close", () => this.knoepfe[this.index].focus());
    }

    oeffnen(i) {
      this.zeigen(i);
      this.dialog.showModal();
    }

    zeigen(i) {
      this.index = (i + this.knoepfe.length) % this.knoepfe.length;
      const knopf = this.knoepfe[this.index];
      this.bild.src = knopf.dataset.gross;
      this.bild.alt = knopf.dataset.text || "";
      this.text.textContent = knopf.dataset.text || "";
    }
  }

  document.querySelectorAll("[data-kalender]").forEach((wurzel) => new Belegungskalender(wurzel));
  document.querySelectorAll("[data-galerie]").forEach((liste) => new Galerie(liste));

  // Die Leiste unten erscheint erst, wenn weder das große Bild oben noch der Kalender zu sehen ist.
  const leiste = document.querySelector("[data-leiste]");
  const ziele = [document.querySelector(".hero"), document.querySelector("#buchen")].filter(Boolean);
  if (leiste && ziele.length && "IntersectionObserver" in window) {
    const sichtbar = new Set();
    leiste.classList.add("leiste--weg");
    const beobachter = new IntersectionObserver((eintraege) => {
      eintraege.forEach((e) => (e.isIntersecting ? sichtbar.add(e.target) : sichtbar.delete(e.target)));
      leiste.classList.toggle("leiste--weg", sichtbar.size > 0);
    }, { threshold: 0.05 });
    ziele.forEach((z) => beobachter.observe(z));
  }
})();
