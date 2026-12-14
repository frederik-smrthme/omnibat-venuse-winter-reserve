# Venus Winterreserve

**Version: 0.1.0**

Adaptive untere Entladegrenze für eine Marstek Venus E mit Omnibattery in Home Assistant. Gedacht für den Winter: Die Batterie soll bei langer Dunkelflaute nicht dauerhaft leer herumstehen, ab und zu voll werden und trotzdem möglichst weit genutzt werden.

Die Idee stammt von Studers „Adaptive SOC for backup“ und Victrons „BatteryLife“. Beide schauen nur zurück. Diese Integration nimmt zusätzlich die Wetterprognose dazu.

---

## Was die Integration macht

Sie verstellt genau **eine** Einstellung in Omnibattery: die **untere Entladegrenze**. Das ist der Ladestand, bis zu dem die Batterie das Haus versorgen darf. Darunter hört sie auf zu entladen und wartet auf PV-Überschuss.

Alles andere (Lademodus, Ladeleistung, manueller Modus) bleibt unberührt.

## Wie die Grenze entsteht

Die Integration merkt sich einen Wert, die **dynamische Grenze**. Der passt sich jeden Tag an das an, was war, und wird für die kommende Nacht an das angepasst, was kommt.

### 1. Rückblick: einmal am Tag, nach Sonnenuntergang

Nach Sonnenuntergang ist klar, ob die Batterie heute voll geworden ist (Vorgabe: ab 98 %).

- **Sie war voll:** Es gibt genug Sonne, die Batterie darf wieder tiefer entladen. Die dynamische Grenze **sinkt um 10 %**. Ist der Schalter *Nach Vollladung auf 12 % zurücksetzen* an, springt sie stattdessen direkt auf 12 %.
- **Sie war nicht voll:** Die Sonne reicht gerade nicht. Damit die Batterie nicht tagelang leer bleibt, **steigt die dynamische Grenze um 5 %**. Mehr als 60 % werden es aber nie.

Nach einer trüben Woche hält die Batterie also immer mehr zurück. Dadurch genügt ein bisschen Sonne, um sie wieder voll zu bekommen.

### 2. Vorausschau: Wetterprognose für die nächsten zwei Tage

Ist Sonne angesagt, darf die Batterie heute Nacht tiefer entladen, weil sie ja bald wieder geladen wird:

| Prognose | Die Batterie darf tiefer entladen um |
|---|---|
| Sonne **morgen** | 10 % (zwei Stufen) |
| Sonne erst **übermorgen** | 5 % (eine Stufe) |
| keine Sonne in Sicht | 0 % |

Als Sonnentag zählt ein Tag mit weniger als 60 % Bewölkung. Liefert dein Wetterdienst keine Bewölkung, zählen „sonnig“ und „teilweise bewölkt“. Ist die Prognose nicht abrufbar, gibt es keinen Bonus. Die Integration bleibt dann lieber vorsichtig.

### 3. Was am Ende in Omnibattery eingetragen wird

**Dynamische Grenze minus Prognose-Bonus**, mit zwei Sicherheitsregeln:

- **Nie unter 12 %.** Tiefer kann die Venus E nicht.
- **Nie über dem aktuellen Ladestand.** Steht die Batterie bei 30 % und das Ziel bei 50 %, wird 30 % eingetragen. Manche Systeme würden sonst Strom aus dem Netz nachladen, um die Grenze zu erreichen. Lädt die Sonne die Batterie weiter auf, zieht die Grenze bis zum Ziel mit.

### Beispiel

| Tag | Wetter | Batterie voll? | Dynamische Grenze am Abend | Prognose für morgen | Eingetragen für die Nacht |
|---|---|---|---|---|---|
| Mo | trüb | nein | 12 → 17 % | trüb | 17 % |
| Di | trüb | nein | 17 → 22 % | trüb | 22 % |
| Mi | trüb | nein | 22 → 27 % | Sonne morgen | 27 − 10 = 17 % |
| Do | Sonne | ja | 27 → 17 % | trüb | 17 % |

Ist am Donnerstag *Nach Vollladung auf 12 % zurücksetzen* eingeschaltet, steht die Grenze danach auf 12 %.

---

## Installation

1. **HACS** → Drei Punkte oben rechts → *Benutzerdefinierte Repositories*
   URL: `https://github.com/frederik-smrthme/omnibat-venuse-winter-reserve`, Typ: **Integration**
2. *Venus Winterreserve* installieren und Home Assistant **neu starten**.
3. *Einstellungen → Geräte & Dienste → Integration hinzufügen →* **Venus Winterreserve**

### Einrichtung: Was du auswählen musst

Beim Hinzufügen fragt die Integration nach vier Entitäten. Du wählst sie aus Listen aus und musst nichts von Hand in Dateien eintragen.

| Feld | Was hier hingehört |
|---|---|
| **Ladezustand (SOC)** | Der SOC-Sensor deiner Venus aus Omnibattery |
| **Untere Entladegrenze** | Die Number-Entität von Omnibattery für die Entladegrenze |
| **Wetter-Entität** | Deine Wetter-Integration, z. B. Met.no (`weather.forecast_home`) |
| **Manueller Modus** *(optional)* | Der Schalter *Battery Manual Mode* von Omnibattery. Solange er an ist, schreibt die Integration nichts. Wichtig, wenn du z. B. *Venus Cell Taper* nutzt. |

Ändern kannst du das später unter *Venus Winterreserve → Konfigurieren*. Die gelernte Grenze bleibt dabei erhalten.

---

## Bedienung im Dashboard

Nach der Einrichtung gibt es ein Gerät **Venus Winterreserve** mit folgenden Entitäten.

### Schalter

| Name | Bedeutung |
|---|---|
| **Automatik** | Aus = die Integration rechnet weiter, schreibt aber nichts in Omnibattery |
| **Nach Vollladung auf 12 % zurücksetzen** | An = nach einem vollen Tag sofort volle Nutzung. Aus = nur um *Stufe runter* senken |

### Einstellungen

| Name | Vorgabe | Bedeutung |
|---|---|---|
| **Stufe hoch pro Tag** | 5 % | So viel steigt die Grenze nach einem Tag ohne Vollladung. Gleichzeitig die Größe des Prognose-Bonus. |
| **Stufe runter nach Vollladung** | 10 % | So viel sinkt die Grenze nach einem vollen Tag |
| **Dynamische Grenze maximal** | 60 % | Höher steigt die Grenze nie |
| **Gilt als voll ab** | 98 % | Ab diesem Ladestand zählt der Tag als „voll“ |
| **Sonnentag bei Bewölkung unter** | 60 % | Ab wann ein Prognosetag als sonnig zählt |
| **Dynamische Grenze** | – | Der gelernte Wert. Du kannst ihn von Hand setzen, z. B. um neu anzufangen. |

### Anzeigen

| Name | Bedeutung |
|---|---|
| **Ziel-Entladegrenze** | Dynamische Grenze minus Prognose-Bonus. Das Attribut `geschrieben` zeigt, was wirklich in Omnibattery steht (wegen der SOC-Regel oft weniger). |
| **Sonne morgen / Sonne übermorgen** | Ergebnis der Wetterprognose |
| **Heute voll** | Ob die Batterie heute schon voll war |
| **Zuletzt voll** | Zeitpunkt der letzten Vollladung |
| **Status** | `OK`, `Automatik aus`, `Pausiert: manueller Modus aktiv` oder eine Fehlermeldung, z. B. wenn Omnibattery einen Wert nicht annimmt |

Die Integration prüft alle 5 Minuten und holt die Wetterprognose alle 30 Minuten.

---

## Hinweise

- **Noch nicht an einer echten Venus E getestet.** Vergleiche in den ersten Tagen das Attribut `geschrieben` mit dem Wert in Omnibattery.
- Zwischen Winterreserve und *Venus Cell Taper* gibt es keinen Konflikt, wenn du den manuellen Modus bei der Einrichtung angibst.
- Im Sommer schadet die Integration nicht. Die Batterie wird fast täglich voll, also bleibt die Grenze bei 12 %.

## Tests

```bash
python -m unittest tests.test_logic          # reine Logik, ohne Home Assistant
pip install pytest-homeassistant-custom-component
pytest                                       # inkl. Integrationstests in einem HA-Kern
```
