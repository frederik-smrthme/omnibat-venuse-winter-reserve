# Venus Winterreserve

**Version: 0.1.0**

Adaptive untere Entladegrenze für eine Marstek Venus E mit Omnibattery in Home Assistant. Gedacht für den Winter: Die Batterie soll bei langer Dunkelflaute nicht dauerhaft leer herumstehen, ab und zu voll werden und trotzdem möglichst weit genutzt werden.

Die Idee stammt von Studers „Adaptive SOC for backup“ und Victrons „BatteryLife“. Beide schauen nur zurück. Diese Integration nimmt zusätzlich die Wetterprognose dazu.

## Logik

1. **Tagesauswertung** (erster Durchlauf nach Sonnenuntergang, einmal pro Tag):
   - Batterie war heute voll → dynamische Grenze sinkt um *Stufe runter* (Vorgabe 10 %) oder springt auf 12 %, wenn *Nach Vollladung auf 12 % zurücksetzen* an ist.
   - Batterie war nicht voll → dynamische Grenze steigt um *Stufe hoch* (Vorgabe 5 %), höchstens bis *Dynamische Grenze maximal* (Vorgabe 60 %).
2. **Prognose-Bonus** für die kommende Nacht: Sonne morgen → 2 × *Stufe hoch* tiefer entladen erlaubt; Sonne erst übermorgen → 1 × *Stufe hoch*.
3. **Geschrieben** wird `max(12, min(dynamische Grenze − Bonus, aktueller SOC))`. Die Grenze wird nie über den aktuellen SOC gesetzt (manche Systeme laden sonst aus dem Netz nach) und nie unter 12 %. Steigt der SOC, zieht die Grenze bis zum Ziel mit.

Sonnentag = Bewölkung der Tagesprognose unter *Sonnentag bei Bewölkung unter* (Vorgabe 60 %). Liefert der Wetterdienst keine Bewölkung, zählen `sunny` und `partlycloudy`. Ohne Prognose gibt es keinen Bonus (konservativ).

Die Integration fasst nur die Entladegrenze an, keinen Modus und keine Ladeleistung.

## Installation

1. HACS → Drei Punkte → Benutzerdefinierte Repositories → `https://github.com/frederik-smrthme/omnibat-venuse-winter-reserve` → Typ **Integration**.
2. Installieren, Home Assistant neu starten.
3. Einstellungen → Geräte & Dienste → Integration hinzufügen → **Venus Winterreserve**.
4. Zuordnen:
   - Ladezustand (SOC) der Batterie
   - Untere Entladegrenze (Number von Omnibattery)
   - Wetter-Entität mit Tagesprognose
   - optional: *Battery Manual Mode* von Omnibattery. Solange der an ist (z. B. für Venus Cell Taper), schreibt die Integration nichts.

Die Zuordnung lässt sich später unter **Konfigurieren** ändern. Die gelernte dynamische Grenze bleibt dabei erhalten.

## Entitäten

| Entität | Zweck |
|---|---|
| Automatik (Schalter) | Aus = nichts wird geschrieben |
| Nach Vollladung auf 12 % zurücksetzen (Schalter) | Studer-Verhalten statt Stufe runter |
| Dynamische Grenze (Number) | gelernter Wert, von Hand änderbar |
| Stufe hoch pro Tag, Stufe runter nach Vollladung, Dynamische Grenze maximal, Gilt als voll ab, Sonnentag bei Bewölkung unter | Einstellungen |
| Ziel-Entladegrenze (Sensor) | Ziel inkl. Prognose-Bonus; Attribut `geschrieben` = tatsächlich gesetzter Wert |
| Sonne morgen, Sonne übermorgen, Heute voll | Zwischenergebnisse |
| Zuletzt voll | Zeitpunkt der letzten Vollladung |
| Status | `OK`, `Automatik aus`, `Pausiert: manueller Modus aktiv`, Schreib- oder Verfügbarkeitsfehler |

Prüfung alle 5 Minuten, Wetterprognose alle 30 Minuten.

## Tests

```bash
python -m unittest tests.test_logic          # reine Logik, ohne HA
pip install pytest-homeassistant-custom-component
pytest                                       # inkl. Integrationstests in einem HA-Kern
```

Noch nicht an einer realen Venus E getestet. In den ersten Tagen bitte `Ziel-Entladegrenze` → Attribut `geschrieben` mit der Omnibattery-Entität vergleichen.
