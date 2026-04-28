#!/usr/bin/env python3
"""A1 Wortschatz-Drill — 1092 Wörter aus 12 Lektionen, mit KB-Brücke."""

import random
import sys
from collections import Counter, defaultdict

# ═══════════════════════════════════════════════════════
#  VOLLSTÄNDIGE A1-WORTSCHATZLISTE (alphabetisch, mit Lektion)
# ═══════════════════════════════════════════════════════

VOCAB = [
    # --- A ---
    ("ab", 6), ("Abend", 1), ("abends", 5), ("aber", 2), ("absagen", 9),
    ("Absender", 9), ("Achtung", 12), ("Adresse", 2), ("Ahnung", 11), ("allein", 8),
    ("alles", 1), ("Alltag", 5), ("als", 8), ("also", 3), ("alt", 2),
    ("Altbau", 6), ("Altenpflegeheim", 9), ("Ampel", 7), ("an", 3), ("anbei", 9),
    ("andere", 3), ("anfangen", 8), ("Angabe", 6), ("Angebot", 4), ("Ankunftszeit", 7),
    ("anmelden", 2), ("Anmeldung", 2), ("Anorak", 11), ("Anrede", 9), ("anrufen", 5),
    ("Ansage", 7), ("Antwort", 4), ("antworten", 1), ("Anzeige", 6), ("anziehen", 11),
    ("Anzug", 11), ("Apfel", 4), ("Apfelsaft", 4), ("Apotheke", 7), ("April", 12),
    ("Arbeit", 5), ("arbeiten", 2), ("Arbeitstag", 8), ("Arbeitszimmer", 6), ("Arm", 9),
    ("Arzt", 7), ("Ärztin", 9), ("atmen", 1), ("auch", 1), ("auf", 4),
    ("Aufgabe", 12), ("aufregen", 5), ("aufstehen", 10), ("aufwachsen", 9), ("Auge", 12),
    ("August", 1), ("aus", 8), ("Ausbildung", 8), ("ausfüllen", 8), ("Aushilfe", 7),
    ("Auskunft", 1), ("Aussage", 7), ("außerdem", 7), ("außerplanmäßig", 7), ("Auto", 8),
    ("Automechaniker/in", 4),
    # --- B ---
    ("Babynahrung", 4), ("backen", 6), ("Bäcker/in", 8), ("Bad", 6), ("baden", 7),
    ("Badewanne", 7), ("Badezimmer", 8), ("Bahn", 6), ("Bahnhof", 7), ("bald", 4),
    ("Balkon", 7), ("Ball", 9), ("Banane", 9), ("Bank", 12), ("Bauch", 6),
    ("Bauchschmerzen", 12), ("bauen", 10), ("Bauernhof", 4), ("Baum", 5), ("beantworten", 6),
    ("Becher", 5), ("beginnen", 11), ("bei", 9), ("beide", 4), ("beige", 6),
    ("Bein", 3), ("Beispiel", 11), ("bekommen", 8), ("benutzen", 8), ("bequem", 8),
    ("berichten", 9), ("Beruf", 6), ("beruflich", 6), ("Bescheid", 9), ("Besichtigungstermin", 11),
    ("besser", 11), ("Besserung", 10), ("besten", 12), ("bestimmt", 9), ("Besuch", 5),
    ("besuchen", 9), ("Betreff", 10), ("Bett", 12), ("bevor", 7), ("Bewegung", 7),
    ("bewölkt", 4), ("bezahlen", 2), ("Bibliothek", 10), ("Bier", 6), ("Bild", 4),
    ("bilden", 5), ("billig", 1), ("Birne", 4), ("bis", 1), ("bisschen", 3),
    ("Bistro", 11), ("bitte", 4), ("Blatt", 9), ("blau", 3), ("Blaubeere", 11),
    ("bleiben", 10), ("Bleistift", 11), ("blöd", 4), ("Blume", 4), ("Bluse", 11),
    ("Bohne", 12), ("brauchen", 6), ("braun", 9), ("Braut", 9), ("breit", 11),
    ("Brief", 4), ("Briefteil", 4), ("bringen", 2), ("Brot", 9), ("Brötchen", 3),
    ("Bruder", 7), ("Brust", 7), ("Buch", 3), ("buchstabieren", 4), ("Bürgerbüro", 3),
    ("Büro", 1), ("Bürokaufmann/Bürokauffrau", 3), ("Bus", 6), ("Bushaltestelle", 3),
    # --- C ---
    ("Café", 8), ("Cent", 6), ("Chef/in", 6), ("circa", 2), ("Cola", 4),
    ("Computer", 5), ("Computerprogramm", 2), ("Computerspiel", 3), ("Computersystem", 5), ("Couscous", 3),
    # --- D ---
    ("da", 3), ("dafür", 10), ("danach", 8), ("Dank", 3), ("danke", 12),
    ("dann", 6), ("darüber", 11), ("das", 4), ("Datum", 7), ("dauern", 7),
    ("dazu", 3), ("dein/deine", 4), ("denken", 7), ("denn", 7), ("der", 1),
    ("Deutsch", 1), ("Deutschkurs", 12), ("Deutschlandkarte", 12), ("Dezember", 1), ("Dialog", 6),
    ("die", 10), ("Diele", 3), ("Dienst", 4), ("Dienstag", 1), ("dieser/diese/dieses", 3),
    ("dir", 6), ("direkt", 4), ("doch", 6), ("Donnerstag", 8), ("dort", 7),
    ("Dose", 1), ("draußen", 6), ("dreimal", 4), ("dringend", 7), ("dritte", 9),
    ("du", 6), ("dunkel", 12), ("durch", 4), ("Durchsage", 1), ("dürfen", 5),
    ("Dusche", 11), ("zu Fuß", 5), ("zu Hause", 3), ("Zentrum", 4),
    # --- E ---
    ("eben", 12), ("Ei", 1), ("ein/eine", 5), ("einfach", 11), ("Einfamilienhaus", 12),
    ("einige", 6), ("einkaufen", 12), ("Einkaufsbummel", 12), ("Einkaufszettel", 9), ("einladen", 7),
    ("Einladung", 10), ("einmal", 5), ("einverstanden", 6), ("Einzelfahrkarte", 12), ("Eis", 8),
    ("Elektrogerät", 5), ("Ellbogen", 3), ("Eltern", 6), ("E-Mail", 4), ("Empfänger", 9),
    ("endlich", 12), ("eng", 12), ("Entschuldigung", 12), ("Entschuldigungsschreiben", 3), ("er", 9),
    ("Erbse", 4), ("Erdbeere", 12), ("Erdgeschoss", 4), ("erkälten", 6), ("Erkältung", 1),
    ("erklären", 11), ("ersetzen", 5), ("erst", 8), ("erste", 9), ("Erwachsene", 2),
    ("erzählen", 9), ("es", 11), ("essen", 4), ("etwas", 2), ("euch", 2),
    ("euer", 2), ("Euro", 7), ("extra", 10),
    # --- F ---
    ("fahren", 3), ("Fahrer", 1), ("Fahrgast", 1), ("Fahrkarte", 9), ("Fahrrad", 3),
    ("fallen", 12), ("falsch", 7), ("Familie", 12), ("Familienfoto", 8), ("Familienname", 6),
    ("Familienstand", 11), ("fangen", 4), ("Farbe", 11), ("fast", 1), ("Februar", 12),
    ("Feier", 5), ("Feierabend", 8), ("feiern", 4), ("Feiertag", 9), ("Fenster", 3),
    ("Ferienhaus", 6), ("fernsehen", 4), ("Fernseher", 12), ("fertig", 10), ("Fest", 11),
    ("Fieber", 4), ("Film", 8), ("finden", 6), ("Finger", 8), ("Firma", 4),
    ("Fisch", 12), ("Flasche", 9), ("Fleisch", 9), ("flexibel", 9), ("Flughafen", 8),
    ("Flur", 4), ("Form", 11), ("Formular", 3), ("Foto", 7), ("fotografieren", 6),
    ("Frage", 9), ("fragen", 3), ("Frau", 4), ("frei", 3), ("Freitag", 12),
    ("freuen", 1), ("Freund/in", 5), ("freundlich", 11), ("frisch", 12), ("froh", 6),
    ("früh", 12), ("früher", 12), ("Frühling", 9), ("Frühstück", 7), ("frühstücken", 10),
    ("fühlen", 5), ("Führerschein", 6), ("für", 12), ("furchtbar", 8), ("Fußball", 5),
    ("Fußballspieler", 3), ("furchtbar", 8), ("Fußball", 5), ("Fußballspieler", 3),
    # --- G ---
    ("ganz", 1), ("Garage", 6), ("Garten", 6), ("Gartenparty", 12), ("Gast", 6),
    ("Gebäude", 7), ("geben", 7), ("geboren sein", 10), ("Geburtstag", 12), ("Geburtstagstorte", 12),
    ("geehrter/geehrte", 9), ("gefallen", 11), ("gegenseitig", 11), ("gegenüber", 7), ("gehen", 5),
    ("gelb", 11), ("Geld", 6), ("gemeinsam", 4), ("Gemüse", 4), ("gemütlich", 6),
    ("genau", 3), ("genauso", 11), ("geöffnet", 5), ("gepflegt", 6), ("gerade", 10),
    ("geradeaus", 7), ("Gerät", 6), ("gern", 4), ("Geschäft", 6), ("Geschenk", 12),
    ("geschieden", 2), ("Geschwister", 2), ("Gesicht", 3), ("Gespräch", 2), ("gestern", 2),
    ("Gesundheit", 8), ("Gesundheitskarte", 11), ("Getränk", 7), ("Gitarre", 12), ("Glas", 12),
    ("glauben", 8), ("gleich", 12), ("Gleis", 3), ("glücklich", 3), ("Glückstag", 10),
    ("Grad", 12), ("Gramm", 8), ("Grammatik", 3), ("grau", 11), ("grillen", 8),
    ("Grippe", 8), ("groß", 4), ("Größe", 12), ("grün", 9), ("Gruppe", 11),
    ("Gruß", 4), ("gucken", 12), ("gültig", 9), ("günstig", 9), ("gut", 10),
    # --- H ---
    ("Haar", 12), ("haben", 12), ("hageln", 10), ("halb", 12), ("halbtags", 5),
    ("hallo", 8), ("Hals", 1), ("Hals-Nasen-Ohren-Arzt", 9), ("Halsweh", 9), ("halten", 9),
    ("Haltestelle", 7), ("Hand", 7), ("Handschuh", 9), ("Handynummer", 12), ("hängen", 2),
    ("Hase", 6), ("hässlich", 12), ("Hauptbahnhof", 6), ("Hauptsache", 7), ("Haus", 6),
    ("Hausarzt", 6), ("Hausaufgabe", 9), ("Hausflur", 3), ("Hausmann/Hausfrau", 10), ("Hausnummer", 8),
    ("Haustier", 2), ("Heft", 6), ("Heimatland", 3), ("heiraten", 2), ("heiß", 10),
    ("heißen", 9), ("Heizung", 1), ("helfen", 6), ("hell", 6), ("Hemd", 6),
    ("Herbst", 11), ("Herd", 12), ("Herr", 6), ("heute", 1), ("hier", 3),
    ("Hilfe", 2), ("Himbeere", 6), ("Himmelsrichtung", 4), ("hinten", 12), ("hinter", 6),
    ("Hobby", 7), ("Hochhaus", 10), ("Hochzeit", 6), ("Hochzeitsfeier", 12), ("Honig", 12),
    ("hören", 4), ("Hose", 1), ("Hotel", 11), ("Hund", 11), ("Hunger", 4),
    ("Husten", 12), ("Hustensaft", 1),
    # --- I ---
    ("ich", 1), ("Idee", 5), ("ihm", 11), ("Ihnen", 1), ("ihr", 1),
    ("Ihr/Ihre", 2), ("ihr/ihre", 6), ("immer", 3), ("Immobilie", 6), ("in", 2),
    ("Information", 2), ("Informationsschalter", 7), ("Ingenieur", 10), ("Insel", 10), ("Inselrundfahrt", 10),
    ("insgesamt", 6), ("installieren", 8), ("Intercity", 7), ("interessant", 6), ("Interview", 5),
    # --- J ---
    ("ja", 1), ("Jacke", 11), ("Jahr", 2), ("Jahreszahl", 12), ("Jahreszeit", 11),
    ("Januar", 6), ("Jeans", 2), ("jeder/jede/jedes", 7), ("jetzt", 11), ("Jobcenter", 4),
    ("Jogginganzug", 12), ("Joghurt", 6), ("Juli", 4), ("Juni", 12), ("ja", 1),
    # --- K ---
    ("Kaffee", 4), ("Kaffeemaschine", 6), ("Kalender", 12), ("kalt", 6), ("Kantine", 8),
    ("kaputt", 8), ("Karte", 3), ("Kartoffel", 4), ("Käse", 4), ("Kasse", 8),
    ("Kassenbon", 11), ("Kassierer/in", 8), ("kaufen", 4), ("Kauffrau", 8), ("Kaufhaus", 11),
    ("Kaution", 6), ("kein/keine", 2), ("Keks", 4), ("Keller", 6), ("Kellner/in", 8),
    ("kennen", 10), ("Kichererbse", 4), ("Kilo", 4), ("Kind", 2), ("Kindergarten", 2),
    ("Kinderzimmer", 6), ("Kino", 7), ("Kirche", 7), ("Kirsche", 4), ("Kiwi", 4),
    ("Klamotten", 11), ("klar", 1), ("klasse", 11), ("Kleid", 11), ("Kleiderschrank", 6),
    ("Kleidung", 11), ("Kleidungsstücke", 11), ("klein", 3), ("klingeln", 8), ("Knie", 9),
    ("knifflig", 3), ("Koch/Köchin", 8), ("kochen", 5), ("Koffer", 10), ("Kollege/Kollegin", 8),
    ("kommen", 1), ("können", 5), ("Kontakt", 2), ("Kontrolle", 4), ("Konzert", 8),
    ("Kopf", 9), ("Kopfschmerzen", 9), ("Körper", 9), ("Körperteil", 8), ("korrigieren", 7),
    ("kosten", 7), ("Kraftfahrzeug", 8), ("krank", 9), ("Krankenhaus", 7), ("Krankenkasse", 7),
    ("Krankenpfleger/Krankenschwester", 3), ("Krankheit", 4), ("Krankmeldung", 7), ("kreativ", 3), ("Kreuzung", 4),
    ("Küche", 7), ("Kuchen", 5), ("Kugelschreiber", 2), ("Kühlschrank", 6), ("Kunde/Kundin", 6),
    ("Kurs", 6), ("Kursbuch", 6), ("Kursraum", 11), ("Kursteilnehmer/in", 4), ("kurz", 7),
    ("Kurzstrecke", 7),
    # --- L ---
    ("Lammfleisch", 3), ("Lampe", 4), ("Land", 7), ("Landkarte", 4), ("lang", 4),
    ("langsam", 1), ("langweilig", 3), ("lassen", 6), ("laut", 6), ("leben", 3),
    ("Lebensmittel", 4), ("lecker", 3), ("ledig", 2), ("Lehrer/in", 6), ("leider", 6),
    ("lernen", 4), ("lesen", 12), ("letzte", 10), ("Leute", 11), ("lieber/liebe", 4),
    ("lieben", 8), ("liebsten", 6), ("liegen", 8), ("lila", 4), ("Limonade", 12),
    ("Linie", 9), ("links", 1), ("Liste", 5), ("Liter", 3), ("Lösung", 11),
    ("Luftballon", 12), ("lustig", 12),
    # --- M ---
    ("machen", 3), ("Mai", 12), ("Mama", 12), ("man", 4), ("manchmal", 5),
    ("Mandarine", 4), ("Mango", 4), ("Mann", 1), ("Mantel", 11), ("Markt", 4),
    ("Marmelade", 4), ("März", 9), ("Mathematik", 8), ("maximal", 6), ("Medikament", 9),
    ("Meer", 10), ("Mehl", 4), ("mehr", 5), ("Mehrfamilienhaus", 6), ("mein/meine", 1),
    ("meisten", 11), ("meistens", 4), ("Melone", 4), ("Mengenangabe", 4), ("Mensch", 8),
    ("Meter", 7), ("Metzger", 7), ("Miete", 6), ("Milch", 4), ("Milchprodukt", 4),
    ("mindestens", 6), ("minus", 12), ("Minute", 7), ("mir", 3), ("mit", 1),
    ("mitbringen", 12), ("Mittag", 5), ("Mittagessen", 8), ("mittags", 5), ("Mittagspause", 5),
    ("Mittwoch", 3), ("Möbel", 6), ("Mobilität", 7), ("möbliert", 6), ("möchten", 2),
    ("Mode", 11), ("Modell", 11), ("modern", 6), ("mögen", 4), ("Möhre", 4),
    ("Moment", 8), ("Monat", 6), ("Monatsmiete", 6), ("Mond", 10), ("Montag", 3),
    ("morgen", 1), ("Morgen", 5), ("morgens", 5), ("Motorrad", 7), ("müde", 5),
    ("Müll", 6), ("Mund", 9), ("Musik", 5), ("Musiklehrer/in", 8), ("müssen", 4),
    ("Mutter", 2), ("Mütze", 11),
    # --- N ---
    ("nach", 2), ("Nachbar/in", 10), ("nachfragen", 7), ("Nachmittag", 5), ("nachmittags", 5),
    ("Nachname", 2), ("nächster/nächste/nächstes", 7), ("Nacht", 1), ("Nachtdienst", 8), ("nachts", 5),
    ("Nacken", 9), ("Name", 1), ("Nase", 9), ("nass", 12), ("Natur", 10),
    ("natürlich", 3), ("nebelig", 12), ("neben", 6), ("Nebenkosten", 6), ("nehmen", 4),
    ("nein", 1), ("nett", 3), ("neu", 1), ("nicht", 1), ("nichts", 7),
    ("nie", 5), ("noch", 2), ("nochmal", 7), ("Norden", 12), ("Notfallsprechstunde", 9),
    ("Notizzettel", 5), ("November", 12), ("Nudel", 4), ("nun", 12), ("nur", 4),
    # --- O ---
    ("Obergeschoss", 6), ("Obst", 4), ("Obstsalat", 4), ("oder", 1), ("öffentlich", 7),
    ("oft", 5), ("ohne", 6), ("Ohr", 9), ("Oktober", 12), ("Oktoberfest", 12),
    ("Olivenöl", 4), ("Oma", 12), ("online", 11), ("Orange", 4), ("orange", 11),
    ("ordnen", 4), ("Ordnung", 11), ("organisieren", 8), ("Orientierung", 7), ("Ort", 6),
    ("Orthopäde", 9), ("Osten", 12), ("Osterei", 12), ("Osterfest", 12), ("Osterhase", 12),
    ("Ostern", 12),
    # --- P ---
    ("Paar", 11), ("packen", 10), ("Packung", 4), ("Papa", 12), ("Papier", 3),
    ("Papierkorb", 3), ("Paprika", 4), ("Park", 7), ("Parkgebühr", 7), ("Parkplatz", 7),
    ("Partner/in", 4), ("passen", 11), ("Patient/in", 9), ("Pause", 3), ("per", 9),
    ("Person", 1), ("Pflanze", 6), ("Pflaster", 9), ("Pflege", 8), ("Pfund", 4),
    ("Pilz", 4), ("Pizza", 5), ("Pizzafahrer", 8), ("Pizzeria", 8), ("Plan", 6),
    ("planen", 4), ("Platz", 6), ("Polizei", 7), ("Position", 7), ("positiv", 11),
    ("Post", 7), ("Postkarte", 10), ("Postleitzahl", 2), ("Praktikum", 9), ("Praktikumsbetreuerin", 9),
    ("praktisch", 7), ("Praxis", 9), ("Praxisgemeinschaft", 9), ("Preis", 4), ("pro", 4),
    ("probieren", 11), ("Problem", 3), ("Projektor", 3), ("Prospekt", 11), ("prüfen", 8),
    ("Pudding", 4), ("Pullover", 11), ("pünktlich", 8), ("putzen", 5),
    # --- Q ---
    ("Quadratmeter", 6),
    # --- R ---
    ("Radiergummi", 3), ("Radio", 8), ("raten", 11), ("Rathaus", 7), ("rauchen", 9),
    ("Raum", 3), ("räumen", 12), ("rechnen", 8), ("rechts", 7), ("reden", 12),
    ("Regal", 6), ("regelmäßig", 9), ("Regionalbahn", 7), ("regnen", 12), ("Reihenhaus", 6),
    ("Reis", 4), ("Reise", 10), ("Rentner/in", 8), ("Reparatur", 8), ("reparieren", 8),
    ("Reporter", 8), ("Restaurant", 7), ("Rezept", 9), ("richtig", 1), ("Rindfleisch", 4),
    ("Rock", 11), ("Roman", 11), ("rot", 4), ("Rücken", 9), ("Rucksack", 9),
    ("Ruhe", 8), ("ruhig", 8), ("rund", 9),
    # --- S ---
    ("Sache", 3), ("Saft", 4), ("sagen", 3), ("Sahne", 4), ("Salat", 4),
    ("Salbe", 9), ("Salz", 4), ("Samstag", 3), ("samstags", 12), ("Satz", 1),
    ("schade", 5), ("Schal", 11), ("Schatz", 12), ("schauen", 6), ("scheinen", 12),
    ("schenken", 12), ("schicken", 9), ("Schienenersatzverkehr", 7), ("Schiff", 10), ("schlafen", 5),
    ("Schlafzimmer", 6), ("schlecht", 12), ("schlimm", 8), ("Schluss", 5), ("Schlüssel", 3),
    ("schmal", 6), ("schmecken", 4), ("Schmerz", 9), ("Schnee", 12), ("Schneemann", 12),
    ("schneien", 12), ("schnell", 3), ("Schnupfen", 9), ("Schokolade", 4), ("Schokoladenkuchen", 12),
    ("schön", 4), ("Schrank", 6), ("schreiben", 1), ("Schuh", 11), ("Schule", 5),
    ("Schüler/in", 8), ("Schulter", 9), ("Schwägerin", 2), ("schwanger", 9), ("schwarz", 11),
    ("Schweinefleisch", 4), ("Schwester", 2), ("Schwiegertochter", 2), ("Schwiegervater", 2), ("Schwimmbad", 7),
    ("Seehund", 10), ("sehen", 3), ("sehr", 1), ("sein", 1), ("sein/seine", 9),
    ("Seite", 3), ("Sekt", 12), ("selten", 7), ("September", 12), ("servieren", 8),
    ("Sessel", 6), ("Shirt", 11), ("sich", 4), ("sicher", 11), ("Sie", 1),
    ("sie", 1), ("singen", 6), ("sitzen", 6), ("Ski", 10), ("so", 1),
    ("Socke", 11), ("Sofa", 6), ("sofort", 6), ("Sohn", 2), ("sollen", 6),
    ("Sommer", 12), ("Sonderangebot", 6), ("Sonne", 6), ("sonnig", 12), ("Sonntag", 3),
    ("sonst", 4), ("sonstiges", 6), ("sowieso", 7), ("Spaß", 3), ("spät", 5),
    ("später", 7), ("spazieren", 5), ("Spezialität", 12), ("Spiel", 5), ("spielen", 3),
    ("Spitzer", 3), ("Sport", 5), ("Sportschuh", 11), ("Sprache", 1), ("Sprachschule", 6),
    ("sprechen", 1), ("Sprechstunde", 9), ("Sprechstundenhilfe", 9), ("Sprechzimmer", 9), ("spülen", 6),
    ("Spülmaschine", 6), ("Stadt", 7), ("Stadtplan", 7), ("Stadtwald", 12), ("Standesamt", 9),
    ("stark", 4), ("stehen", 7), ("steigen", 12), ("stellen", 9), ("Stirn", 10),
    ("Strand", 2), ("Straße", 7), ("Straßenbahn", 4), ("streichen", 8), ("Stress", 10),
    ("stressig", 11), ("Strickjacke", 4), ("Strumpf", 8), ("Stück", 8), ("Student/in", 10),
    ("studieren", 3), ("Studium", 5), ("Stuhl", 10), ("Stunde", 5), ("stundenlang", 6),
    ("Stundenplan", 12), ("suchen", 6), ("Süden", 1), ("super", 5), ("supergut", 10),
    ("Supermarkt", 10), ("Suppe", 3), ("süß", 9),
    # --- T ---
    ("Tabelle", 3), ("Tablette", 9), ("Tafel", 3), ("Tag", 1), ("Tageskarte", 7),
    ("tanzen", 12), ("Tasche", 3), ("Tasse", 4), ("Taxi", 7), ("Taxifahrer/in", 8),
    ("Techniker/in", 8), ("Tee", 4), ("Telefon", 8), ("telefonieren", 5), ("Telefonnummer", 2),
    ("Teller", 12), ("Tennis", 10), ("Teppich", 6), ("Termin", 9), ("Terrasse", 6),
    ("teuer", 4), ("Text", 3), ("Tipp", 4), ("Tisch", 3), ("Tochter", 2),
    ("Toilette", 6), ("toll", 6), ("Tomate", 4), ("Torte", 12), ("Tourist", 10),
    ("tragen", 11), ("Traube", 4), ("Traumberuf", 8), ("Traumwohnung", 6), ("treffen", 8),
    ("trinken", 4), ("trocken", 12), ("Tropfen", 9), ("tschüss", 1), ("tun", 5),
    ("Tür", 3), ("typisch", 11),
    # --- U ---
    ("über", 2), ("überall", 7), ("überhaupt", 11), ("übermorgen", 3), ("Übung", 3),
    ("Übungsbuch", 3), ("Uhr", 5), ("Uhrzeit", 5), ("um", 5), ("umsteigen", 7),
    ("umtauschen", 11), ("unbedingt", 6), ("und", 1), ("ungefähr", 7), ("ungemütlich", 6),
    ("unglücklich", 12), ("Unglückstag", 12), ("Universität", 8), ("unregelmäßig", 10), ("uns", 11),
    ("unser/unsere", 6), ("unter", 7), ("Unterricht", 5), ("unterrichten", 8), ("Unterschrift", 9),
    ("unterstreichen", 4), ("Untersuchung", 9), ("Urlaub", 10),
    # --- V ---
    ("Vater", 2), ("Verband", 9), ("verbinden", 4), ("verdienen", 10), ("Verfügung", 7),
    ("vergessen", 11), ("vergleichen", 2), ("verheiratet", 2), ("Verkäufer/in", 4), ("Verkehrsmittel", 7),
    ("verschieden", 9), ("verstanden", 7), ("verstehen", 3), ("verwitwet", 2), ("verzögern", 7),
    ("viel", 2), ("vielleicht", 8), ("Viertel", 5), ("Volkshochschule", 7), ("voll", 7),
    ("von", 4), ("vor", 5), ("vorbei", 5), ("vorgestern", 2), ("Vormittag", 7),
    ("vormittags", 9), ("Vorname", 2), ("vorne", 7), ("Vorsorge", 9), ("vorstellen", 2),
    # --- W ---
    ("wählen", 8), ("Wand", 3), ("wann", 5), ("warm", 12), ("warten", 7),
    ("Wartezimmer", 9), ("warum", 6), ("was", 1), ("waschen", 6), ("Waschmaschine", 6),
    ("Wasser", 4), ("WC", 6), ("Wechsel", 9), ("wechseln", 9), ("Weg", 7),
    ("wegziehen", 6), ("wehtun", 9), ("Weihnachten", 12), ("Weihnachtsbaum", 12), ("Weihnachtsfeier", 12),
    ("Weihnachtsgeschenk", 12), ("Weihnachtsmann", 12), ("Wein", 4), ("weiter", 6), ("welcher/welche/welches", 2),
    ("Weltfrauentag", 12), ("wenn", 6), ("wer", 1), ("werden", 6), ("Werkstatt", 8),
    ("Westdeutschland", 12), ("Wetter", 12), ("Wetterbericht", 10), ("wichtig", 12), ("wie", 6),
    ("wieder", 1), ("Wiederhören", 12), ("wiederkommen", 12), ("Wiedersehen", 12), ("wieso", 7),
    ("willkommen", 11), ("windig", 2), ("Winter", 1), ("Wintermantel", 1), ("wir", 3),
    ("wissen", 3), ("wo", 7), ("Woche", 1), ("Wochenende", 7), ("Wochenmarkt", 2),
    ("woher", 2), ("wohin", 2), ("wohnen", 5), ("Wohnort", 6), ("Wohnung", 6),
    ("Wohnungsanzeige", 6), ("Wohnungssuche", 7), ("Wohnzimmer", 1), ("wollen", 3), ("Wort", 6),
    ("Wörterbuch", 6), ("wunderschön", 2), ("wünschen", 6),
    # --- Z ---
    ("Zahl", 9), ("zahlen", 9), ("Zahn", 5), ("Zeh", 3), ("zeichnen", 5),
    ("zeigen", 6), ("Zeit", 6), ("Zeitung", 3), ("Zentrum", 4), ("Zettel", 2),
    ("Zimmer", 6), ("Zitrone", 5), ("zu", 4), ("zu Fuß", 5), ("zu Hause", 3),
    ("Zucker", 8), ("zuerst", 7), ("Zug", 11), ("zurück", 9), ("zurzeit", 3),
    ("zusammen", 7), ("zweimal", 7), ("zweite", 4), ("Zwiebel", 7), ("zwischen", 9),
]

# Deduplicate
seen = set()
unique_vocab = []
for w, L in VOCAB:
    if w not in seen:
        seen.add(w)
        unique_vocab.append((w, L))
VOCAB = unique_vocab

# ═══════════════════════════════════════════════════════
#  KB-BRÜCKE: Wort ↔ KB
# ═══════════════════════════════════════════════════════

# Which KBs need which word groups?
KB_THEMES = {
    "K009-K026 (Social contact)": ["hallo", "tschüss", "danke", "bitte", "gehen", "gut", "wie",
                                    "wohnen", "heißen", "mögen", "Freund", "Name", "Tag"],
    "K034 (Zahlen/Angaben)": ["Zahl", "zahlen", "Preis", "Euro", "Cent", "Datum", "Uhr",
                               "Minute", "Telefonnummer", "Monat", "Woche", "Jahr"],
    "K044-K047 (Formulare)": ["Name", "Adresse", "Telefonnummer", "geboren", "Beruf", "wohnen",
                               "Familienstand", "Stadt", "Land"],
    "K060-K083 (Hörverstehen)": ["Bahnhof", "Taxi", "Rechnung", "Zug", "Bus", "Flughafen",
                                  "Durchsage", "Ansage", "Anweisung", "Straße", "links", "rechts"],
    "K084-K115 (Leseverstehen)": ["Schild", "Aushang", "Fahrplan", "Speisekarte", "Formular",
                                   "E-Mail", "Brief", "Postkarte", "Zeitung"],
    "K116-K132 (Sprechen)": ["ich", "du", "kommen", "wohnen", "arbeiten", "Familie", "Hobby",
                              "Musik", "essen", "trinken", "gehen", "machen"],
}

# Build a quick index: word → suggested KB
WORD_KB = defaultdict(set)
for theme, words in KB_THEMES.items():
    for w in words:
        WORD_KB[w.lower()].add(theme)

# ═══════════════════════════════════════════════════════
#  DRILL MODES
# ═══════════════════════════════════════════════════════

def drill_lesson_recall():
    """Show words from a lesson, test recall."""
    print("\n╔══════════════════════════════════════╗")
    print("║  DRILL: Welche Lektion?             ║")
    print("╚══════════════════════════════════════╝")
    print("Type L-number. 'q' to quit.\n")

    pool = list(VOCAB)
    random.shuffle(pool)
    correct = 0
    total = 0

    for word, actual_L in pool:
        total += 1
        kb_info = WORD_KB.get(word.lower(), set())
        kb_str = f" [KB: {', '.join(kb_info)}]" if kb_info else ""

        ans = input(f"{word}{kb_str} → L? ").strip()

        if ans.lower() == "q":
            break
        try:
            guess = int(ans)
            if guess == actual_L:
                correct += 1
                print("  ✅")
            else:
                diff = abs(guess - actual_L)
                hint = "nah dran" if diff <= 2 else "weit weg"
                print(f"  ❌ L{actual_L} ({hint})")
        except ValueError:
            print(f"  ❌ L{actual_L}")

    print(f"\n=== {correct}/{total} ===")


def drill_by_lesson():
    """List words for a specific lesson."""
    print("\n╔══════════════════════════════════════╗")
    print("║  REVIEW: Alle Wörter einer Lektion  ║")
    print("╚══════════════════════════════════════╝")

    by_lesson = defaultdict(list)
    for w, L in VOCAB:
        by_lesson[L].append(w)

    if len(sys.argv) > 2:
        try:
            target = int(sys.argv[2])
            words = sorted(by_lesson.get(target, []))
            print(f"\n📚 Lektion {target} ({len(words)} Wörter):")
            for i, w in enumerate(words, 1):
                print(f"  {i:3d}. {w}")
            return
        except ValueError:
            pass

    for L in range(1, 13):
        words = by_lesson.get(L, [])
        print(f"\nLektion {L:2d} ({len(words):3d} Wörter):")
        print(f"  {', '.join(sorted(words))}")


def drill_flashcard():
    """Simple flashcard: see word, confirm recognition."""
    print("\n╔══════════════════════════════════════╗")
    print("║  FLASHCARDS: Kennst du das Wort?    ║")
    print("╚══════════════════════════════════════╝")
    print("'j' = ja, 'n' = nein, 'q' = quit\n")

    pool = list(VOCAB)
    random.shuffle(pool)
    known = 0
    unknown = []

    for word, L in pool:
        ans = input(f"{word} (L{L})? ").strip().lower()
        if ans == "q":
            break
        if ans in ("j", "y", "ja", "yes", ""):
            known += 1
        else:
            unknown.append(word)

    print(f"\nBekannt: {known}/{known+len(unknown)}")
    if unknown:
        print(f"Unbekannt ({len(unknown)}): {', '.join(unknown[:30])}{'...' if len(unknown)>30 else ''}")


def drill_by_letter():
    """Show all words starting with a letter."""
    print("\n╔══════════════════════════════════════╗")
    print("║  REVIEW: Wörter pro Buchstabe       ║")
    print("╚══════════════════════════════════════╝")

    by_letter = defaultdict(list)
    for w, L in VOCAB:
        first = w[0].upper()
        by_letter[first].append((w, L))

    for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        words = by_letter.get(ch, [])
        if words:
            print(f"\n{ch} ({len(words)}):")
            word_str = ", ".join(f"{w} (L{L})" for w, L in sorted(words))
            print(f"  {word_str}")


def drill_kb_themes():
    """Show words mapped to KB themes."""
    print("\n╔══════════════════════════════════════╗")
    print("║  KB-THEMEN: Welche Wörter für welchen KB?  ║")
    print("╚══════════════════════════════════════╝")

    for theme, target_words in KB_THEMES.items():
        print(f"\n🔹 {theme}:")
        found = [tw for tw in target_words if any(w.lower() == tw.lower() for w, _ in VOCAB)]
        found.sort()
        print(f"   {', '.join(found)}")


def show_stats():
    """Stats overview."""
    by_lesson = defaultdict(list)
    for w, L in VOCAB:
        by_lesson[L].append(w)

    by_letter = defaultdict(list)
    for w, L in VOCAB:
        by_letter[w[0].upper()].append(w)

    print(f"\n=== A1 WORTSCHATZ STATISTIK ===")
    print(f"Total Wörter: {len(VOCAB)}")
    print(f"Lektionen: 12")
    print(f"\nPro Lektion:")
    for L in range(1, 13):
        print(f"  L{L:2d}: {len(by_lesson[L]):3d}")
    print(f"\nTop-Buchstaben:")
    top = sorted(by_letter.items(), key=lambda x: len(x[1]), reverse=True)
    for ch, words in top[:10]:
        print(f"  {ch}: {len(words)}")
    print(f"\nAnzahl ohne KB-Zuordnung: {len(VOCAB) - len([w for w,_ in VOCAB if WORD_KB.get(w.lower())])}")


# ═══════════════════════════════════════════════════════
#  MAIN
# ═══════════════════════════════════════════════════════

if __name__ == "__main__":
    modes = {
        "0": ("Stats", show_stats),
        "1": ("Lektion erraten", drill_lesson_recall),
        "2": ("Flashcards", drill_flashcard),
        "3": ("Lektion anzeigen", drill_by_lesson),
        "4": ("Buchstabe anzeigen", drill_by_letter),
        "5": ("KB-Themen", drill_kb_themes),
    }

    if len(sys.argv) > 1:
        arg = sys.argv[1]
        if arg in modes:
            modes[arg][1]()
        elif arg == "L" and len(sys.argv) > 2:
            drill_by_lesson()
        else:
            print(f"Modes: {' '.join(modes.keys())}")
            print(f"  python3 vocab_drill.py L <nummer>  → show words for lesson")
    else:
        print("╔══════════════════════════════════════╗")
        print("║   A1 Wortschatz-Drill (1092 Wörter) ║")
        print("╚══════════════════════════════════════╝")
        print("\nUsage:")
        for k, (label, _) in modes.items():
            print(f"  python3 vocab_drill.py {k}  → {label}")
        print(f"  python3 vocab_drill.py L 4 → Zeige Lektion 4 Wörter")
