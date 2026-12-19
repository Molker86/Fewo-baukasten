/* FeWo-Baukasten: kleine Helfer im Vermieterbereich.
   Alles funktioniert auch ohne JavaScript; das hier macht es nur bequemer. */
(() => {
  "use strict";

  const alle = (sel, wurzel = document) => Array.from(wurzel.querySelectorAll(sel));

  /* Auswahlfelder, die sofort neu laden (zum Beispiel die Wohnung im Kalender) */
  alle("[data-auto-absenden]").forEach((feld) => {
    feld.addEventListener("change", () => {
      const form = feld.form;
      if (!form) return;
      if (form.requestSubmit) form.requestSubmit(); else form.submit();
    });
  });

  /* Kalender: zwei Tage antippen, dann stehen sie im Sperr-Formular */
  const kalender = document.querySelector("[data-vw-kalender]");
  const feldVon = document.getElementById("id_erster_tag");
  const feldBis = document.getElementById("id_letzter_tag");
  if (kalender && feldVon && feldBis) {
    const hinweis = document.querySelector("[data-sperr-hinweis]");
    const hinweisStart = hinweis ? hinweis.textContent : "";
    const tage = alle("button[data-tag]", kalender);
    let erster = null;

    const lesbar = (iso) => {
      const [j, m, t] = iso.split("-").map(Number);
      return new Date(j, m - 1, t).toLocaleDateString("de-DE", { weekday: "short", day: "numeric", month: "long" });
    };
    const markieren = (von, bis) => {
      tage.forEach((t) => {
        const an = von && t.dataset.tag >= von && t.dataset.tag <= (bis || von);
        t.classList.toggle("vw-tag--auswahl", Boolean(an));
        t.setAttribute("aria-pressed", an ? "true" : "false");
      });
    };

    tage.forEach((knopf) => {
      knopf.setAttribute("aria-pressed", "false");
      knopf.addEventListener("click", () => {
        const tag = knopf.dataset.tag;
        if (!erster) {
          erster = tag;
          feldVon.value = tag;
          feldBis.value = tag;
          markieren(tag, tag);
          if (hinweis) hinweis.textContent = `Erster Tag: ${lesbar(tag)}. Tippen Sie jetzt auf den letzten Tag, oder gleich auf „Sperren“ für nur diesen Tag.`;
          return;
        }
        let von = erster;
        let bis = tag;
        if (bis < von) [von, bis] = [bis, von];
        feldVon.value = von;
        feldBis.value = bis;
        markieren(von, bis);
        erster = null;
        if (hinweis) hinweis.textContent = von === bis
          ? `Ausgewählt: ${lesbar(von)}. Jetzt auf „Sperren“ tippen.`
          : `Ausgewählt: ${lesbar(von)} bis ${lesbar(bis)}. Jetzt auf „Sperren“ tippen.`;
        const ziel = document.getElementById("sperren");
        if (ziel) ziel.scrollIntoView({ behavior: "smooth", block: "nearest" });
      });
    });

    // Wer die Felder von Hand ändert, sieht die Auswahl trotzdem im Kalender.
    [feldVon, feldBis].forEach((f) => f.addEventListener("change", () => {
      erster = null;
      if (feldVon.value && feldBis.value) markieren(feldVon.value, feldBis.value);
      else if (feldVon.value) markieren(feldVon.value, feldVon.value);
      else { markieren(null); if (hinweis) hinweis.textContent = hinweisStart; }
    }));
  }

  /* Bildausschnitt: Punkt auf das Wichtigste im Bild setzen */
  const fokus = document.querySelector("[data-fokus]");
  if (fokus) {
    const bild = fokus.querySelector("[data-fokus-bild]");
    const flaeche = bild ? bild.parentElement : null;
    const punkt = fokus.querySelector("[data-fokus-punkt]");
    const vorschauen = alle("[data-fokus-vorschau]", fokus);
    const eingabeX = document.querySelector("[data-fokus-x]");
    const eingabeY = document.querySelector("[data-fokus-y]");
    let x = Number(eingabeX ? eingabeX.value : 50) || 50;
    let y = Number(eingabeY ? eingabeY.value : 50) || 50;

    const setzen = (nx, ny) => {
      x = Math.round(Math.min(100, Math.max(0, nx)));
      y = Math.round(Math.min(100, Math.max(0, ny)));
      if (punkt) { punkt.style.left = `${x}%`; punkt.style.top = `${y}%`; }
      vorschauen.forEach((v) => { v.style.objectPosition = `${x}% ${y}%`; });
      if (eingabeX) eingabeX.value = x;
      if (eingabeY) eingabeY.value = y;
      if (ansage) ansage.textContent = `Punkt bei ${x} Prozent von links und ${y} Prozent von oben.`;
    };
    let ansage = null;

    if (flaeche) {
      flaeche.tabIndex = 0;
      flaeche.setAttribute("role", "group");
      flaeche.setAttribute("aria-label", "Wichtigster Punkt im Bild. Antippen oder mit den Pfeiltasten verschieben.");
      ansage = document.createElement("span");
      ansage.className = "vw-unsichtbar";
      ansage.setAttribute("aria-live", "polite");
      flaeche.appendChild(ansage);
      setzen(x, y);
      flaeche.addEventListener("click", (e) => {
        const r = bild.getBoundingClientRect();
        setzen(((e.clientX - r.left) / r.width) * 100, ((e.clientY - r.top) / r.height) * 100);
      });
      flaeche.addEventListener("keydown", (e) => {
        const schritt = e.shiftKey ? 10 : 2;
        const wege = { ArrowLeft: [-schritt, 0], ArrowRight: [schritt, 0], ArrowUp: [0, -schritt], ArrowDown: [0, schritt] };
        const weg = wege[e.key];
        if (!weg) return;
        e.preventDefault();
        setzen(x + weg[0], y + weg[1]);
      });
    }
  }

  /* Kopieren-Knöpfe für Kalender-Links */
  alle("[data-kopierfeld]").forEach((f) => f.addEventListener("focus", () => f.select()));
  alle("[data-kopieren]").forEach((knopf) => {
    const text = knopf.textContent;
    knopf.addEventListener("click", async () => {
      const feld = document.getElementById(knopf.dataset.kopieren);
      if (!feld) return;
      let geklappt = false;
      try {
        await navigator.clipboard.writeText(feld.value);
        geklappt = true;
      } catch (_) {
        feld.focus();
        feld.select();
        try { geklappt = document.execCommand("copy"); } catch (_) { geklappt = false; }
      }
      knopf.textContent = geklappt ? "Kopiert" : "Bitte markieren und kopieren";
      setTimeout(() => { knopf.textContent = text; }, 2500);
    });
  });

  /* Datei-Auswahl: Namen und Größe zeigen, zu große Dateien gleich melden */
  alle("[data-datei]").forEach((eingabe) => {
    const anzeige = eingabe.closest("label")?.querySelector("[data-dateiname]");
    const grenze = 30 * 1024 * 1024;
    eingabe.addEventListener("change", () => {
      const datei = eingabe.files && eingabe.files[0];
      if (!anzeige) return;
      if (!datei) return;
      const mb = (datei.size / 1024 / 1024).toLocaleString("de-DE", { maximumFractionDigits: 1 });
      if (datei.size > grenze) {
        eingabe.setCustomValidity("Diese Datei ist größer als 30 MB.");
        anzeige.textContent = `${datei.name} ist ${mb} MB groß. Bitte ein Bild bis 30 MB wählen.`;
      } else {
        eingabe.setCustomValidity("");
        anzeige.textContent = `${datei.name}, ${mb} MB`;
      }
      eingabe.reportValidity();
    });
  });

  /* Layouts nach Grundaufbau filtern */
  const filter = document.querySelector("[data-filter]");
  const layouts = document.querySelector("[data-layouts]");
  if (filter && layouts) {
    filter.hidden = false;
    const knoepfe = alle("[data-filter-wert]", filter);
    knoepfe.forEach((knopf) => knopf.addEventListener("click", () => {
      const wert = knopf.dataset.filterWert;
      knoepfe.forEach((k) => k.setAttribute("aria-pressed", k === knopf ? "true" : "false"));
      alle("[data-aufbau]", layouts).forEach((karte) => { karte.hidden = Boolean(wert) && karte.dataset.aufbau !== wert; });
    }));
  }
})();
