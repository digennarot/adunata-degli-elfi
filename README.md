# Adunata degli Elfi

Avventura amatoriale per D&D 5e (regole 2024) ambientata ad Azeroth: 4 personaggi dal 5º al 7º livello, circa 6 sessioni. Tre popoli elfici che non si perdonano devono difendere la stessa città.

## Che cosa c'è

- `adunata-degli-elfi.html`: la guida per il master, da aprire nel browser. Contiene scene, scontri, statistiche, il contatore della Fiducia e le immagini.
- `Adunata degli Elfi.md`: la stessa guida in formato Obsidian.
- `personaggi-pronti.html`: quattro personaggi di 5º livello, senza spoiler, pronti da stampare.
- `mappe/`: mappe per i giocatori (PNG), versioni per il master (`master/`), mappe della trama (`trame/`) e screenshot della storia (`storia/`).

Tieni i file nella stessa cartella: la guida usa percorsi relativi.

## Crediti

Materiale amatoriale non ufficiale, senza legami con Blizzard Entertainment o Wizards of the Coast. World of Warcraft e le immagini di gioco sono di Blizzard Entertainment. Gli screenshot in `mappe/storia` sono di utenti di Wowhead (Rantsi, sacreddevil, Delict) e sono qui solo per uso personale al tavolo: non vanno ripubblicati. L'impostazione narrativa si ispira a *Curse of Strahd: Reloaded* di DragnaCarta; i testi sono originali.

## Modulo per Foundry VTT

La cartella `foundry` contiene lo script che trasforma la guida nel modulo «L'Eclissi di Lunargenta» per Foundry VTT 14 con il sistema dnd5e: diario del master, cinque mostri, diciotto personaggi non giocanti, quattro tesori e nove scene.

Con Foundry chiuso:

```
python foundry/build.py
```

Il modulo finisce nella cartella `Data/modules/eclissi-di-lunargenta` di Foundry. Nel mondo di gioco attiva il modulo, apri il compendio «L'Eclissi di Lunargenta» e importa l'avventura. Dopo una modifica alla guida, rilancia lo script e importa di nuovo: le voci vengono aggiornate, non duplicate.

I ritratti in `mappe/ritratti` sono illustrazioni ufficiali dalla wiki di Warcraft e screenshot del gioco da Wowhead (immagini © Blizzard), come quelli in `mappe/storia`: solo per uso personale, da non ripubblicare. I personaggi senza screenshot usano le illustrazioni incluse nel sistema dnd5e.

### Installare il modulo da Foundry

Il repository deve essere pubblico. In Foundry: Moduli → Installa modulo → incolla questo indirizzo nel campo «URL manifesto» e premi Installa.

```
https://raw.githubusercontent.com/digennarot/adunata-degli-elfi/main/foundry/module.json
```

Per pubblicare una versione nuova: cambia `version` e il numero nell'indirizzo `download` di `foundry/module.json`, rilancia `python foundry/build.py` e carica `foundry/eclissi-di-lunargenta.zip` in una release con lo stesso numero.
