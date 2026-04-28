#!/usr/bin/env python3
"""K-Beschreibung Memory Drills — 176 KBs across 7 categories, A1 German CEFR."""

import random
import sys
from collections import defaultdict

# ── ALL KB DATA ──────────────────────────────────────────────
KBS = {}

# ── Interaktion mündlich (41 KBs) ──
KBS["K001"] = {
    "desc": "Kann auf einfache Art kommunizieren, wenn der Partner langsam und klar spricht, zu langsameren Wiederholungen und Umformulierungen bereit ist und jederzeit beim Formulieren hilft.",
    "cat": "Interaktion mündlich",
    "cluster": "A1 conversation support",
    "cluster_desc": "Slow partner, repetition, pauses, short utterances, intonation, and repair are the normal operating system for A1 speech.",
}
KBS["K002"] = {
    "desc": "Kann mit wenigen, einfachen und auswendig gelernten Ausdrücken und Sätzen vertraute Situationen bewältigen, die ganz alltägliche und konkrete Bedürfnisse betreffen, wobei es zu Missverständnissen kommen kann.",
    "cat": "Interaktion mündlich",
    "cluster": None,
    "cluster_desc": None,
}
KBS["K003"] = {
    "desc": "Kann in sehr vertrauten Situationen einfache Wörter, alltägliche Ausdrücke und sehr einfache Strukturen anwenden, um auf direkt an ihn/sie gerichtete Fragen zu reagieren, und kann selbst sehr einfache Fragen stellen.",
    "cat": "Interaktion mündlich",
    "cluster": "A1 conversation support",
    "cluster_desc": None,
}
KBS["K004"] = {
    "desc": "Kann einfache Äußerungen im Allgemeinen so klar aussprechen, dass sie bei genauem Zuhören verstanden werden können, auch wenn ein deutlich erkennbarer fremder Akzent hörbar und manchmal klärendes Nachfragen durch den Kommunikationspartner nötig ist.",
    "cat": "Interaktion mündlich",
    "cluster": "A1 conversation support",
    "cluster_desc": None,
}
KBS["K005"] = {
    "desc": "Kann mit kurzen, unverbundenen und meist vorgefertigten Äußerungen kommunizieren, wobei er/sie viele Pausen macht, um Begriffe zu suchen oder schwierigere Wörter zu artikulieren.",
    "cat": "Interaktion mündlich",
    "cluster": "A1 conversation support",
    "cluster_desc": None,
}
KBS["K006"] = {
    "desc": "Kann Äußerungen von Gesprächspartnern aufgrund der Intonation meist als Aussagen, Fragen oder Aufforderungen interpretieren.",
    "cat": "Interaktion mündlich",
    "cluster": "A1 conversation support",
    "cluster_desc": None,
}
KBS["K007"] = {
    "desc": "Kann in seinen/ihren Äußerungen die Intonation so einsetzen, dass diese meist als Aussagen, Fragen oder Aufforderungen erkannt werden können.",
    "cat": "Interaktion mündlich",
    "cluster": "A1 conversation support",
    "cluster_desc": None,
}
KBS["K008"] = {
    "desc": "Kann buchstabierte Wörter, im Besonderen Namen oder Adressen, verstehen.",
    "cat": "Interaktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K009"] = {
    "desc": "Kann einfache Kontakte aufbauen und erhalten, indem er/sie die einfachsten Formen von Grüßen, Verabschiedungen und Höflichkeitsformeln verstehen und anwenden kann.",
    "cat": "Interaktion mündlich",
    "cluster": "Social contact operators",
    "cluster_desc": "Greetings, introductions, well-being, likes/dislikes, small requests, and thanks are entry/exit moves inside scenes, not full replacement scenes.",
}
KBS["K010"] = {
    "desc": "Kann einfache Begrüßungen und Verabschiedungen verstehen und diese erwidern.",
    "cat": "Interaktion mündlich",
    "cluster": "Social contact operators",
    "cluster_desc": None,
}
KBS["K011"] = {
    "desc": "Kann grüßen, wenn sie zu einer Gruppe von Bekannten oder Freunden dazustößt.",
    "cat": "Interaktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K012"] = {
    "desc": "Kann bei Arbeitsschluss den Abschiedsgruß einer Kollegin verstehen und mit einer entsprechenden Verabschiedung darauf reagieren.",
    "cat": "Interaktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K013"] = {
    "desc": "Kann sich nach einem offiziellen Termin auf einem Amt verabschieden.",
    "cat": "Interaktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K014"] = {
    "desc": "Kann sich selbst und andere vorstellen und reagieren, wenn er/sie vorgestellt wird.",
    "cat": "Interaktion mündlich",
    "cluster": "Social contact operators",
    "cluster_desc": None,
}
KBS["K015"] = {
    "desc": "Kann in einer Kursgruppe bei der Vorstellungsrunde mit Name, Herkunft, Beruf über sich Auskunft geben.",
    "cat": "Interaktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K016"] = {
    "desc": "Kann verstehen, wenn ihr am Arbeitsplatz eine Kollegin vorgestellt wird, und auf die Vorstellung reagieren.",
    "cat": "Interaktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K017"] = {
    "desc": "Kann entsprechend reagieren, wenn sie neu zu einer Gruppe hinzukommt und dieser vorgestellt wird.",
    "cat": "Interaktion mündlich",
    "cluster": "Social contact operators",
    "cluster_desc": None,
}
KBS["K018"] = {
    "desc": "Kann nach dem Befinden fragen und auf Informationen dazu reagieren bzw. Fragen danach beantworten.",
    "cat": "Interaktion mündlich",
    "cluster": "Social contact operators",
    "cluster_desc": None,
}
KBS["K019"] = {
    "desc": 'Kann auf die Frage des Chefs "Wie geht\'s Ihnen?" antworten.',
    "cat": "Interaktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K020"] = {
    "desc": "Kann sich bei einer Freundin erkundigen, wie es ihr geht, und reagieren, wenn er selbst gefragt wird.",
    "cat": "Interaktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K021"] = {
    "desc": "Kann beim Zusammentreffen mit den Kolleginnen am Kursort fragen, wie es ihnen geht, und darauf antworten.",
    "cat": "Interaktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K022"] = {
    "desc": "Kann mit einfachen Ausdrücken über Vorlieben und Abneigungen kommunizieren.",
    "cat": "Interaktion mündlich",
    "cluster": "Social contact operators",
    "cluster_desc": None,
}
KBS["K023"] = {
    "desc": "Kann einer Bekannten sagen, was ihr Hobby ist, und sie auch fragen, was sie gern macht.",
    "cat": "Interaktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K024"] = {
    "desc": "Kann bei einem Treffen mit Kolleginnen mitteilen, welche Musik sie am liebsten hört und welche sie nicht mag.",
    "cat": "Interaktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K025"] = {
    "desc": "Kann seine Vorlieben beim Essen nennen, aber auch, was er nicht gern mag.",
    "cat": "Interaktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K026"] = {
    "desc": "Kann andere um alltägliche Dinge bitten, verstehen, wenn Dinge verlangt werden, und sich bedanken.",
    "cat": "Interaktion mündlich",
    "cluster": "Social contact operators",
    "cluster_desc": None,
}
KBS["K027"] = {
    "desc": "Kann eine Kollegin um einen Stift oder ein Blatt Papier bitten und sich dafür bedanken.",
    "cat": "Interaktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K028"] = {
    "desc": "Kann an der Rezeption verstehen, wenn sie um den Pass gebeten wird.",
    "cat": "Interaktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K029"] = {
    "desc": "Kann beim Essen um das Brot bitten oder das Brot weitergeben.",
    "cat": "Interaktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K030"] = {
    "desc": "Kann auf einfache, direkt an ihn/sie gerichtete Fragen mit einfachen Antworten reagieren.",
    "cat": "Interaktion mündlich",
    "cluster": "A1 conversation support",
    "cluster_desc": None,
}
KBS["K031"] = {
    "desc": "Kann einer Bekannten, die nachfragt, in welcher Firma er arbeitet, antworten.",
    "cat": "Interaktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K032"] = {
    "desc": "Kann reagieren, wenn sie in einer Cafeteria nach ihrer Herkunft und Muttersprache gefragt wird.",
    "cat": "Interaktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K033"] = {
    "desc": "Kann einer Kurskollegin sagen, was sie nach dem Kurs macht.",
    "cat": "Interaktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K034"] = {
    "desc": "Kann in alltäglichen Situationen elementare Angaben, die auf Zahlen basieren, verstehen und machen.",
    "cat": "Interaktion mündlich",
    "cluster": "Numbers/time as exchange currency",
    "cluster_desc": "Numbers, prices, times, dates, quantities, and short notes are portable information types across hotel, course, shop, transport, workplace, and appointment scenes.",
}
KBS["K035"] = {
    "desc": "Kann einfache Einkäufe machen, wenn es möglich ist, durch Zeigen und Gesten auf die gewünschten Waren hinzuweisen.",
    "cat": "Interaktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K036"] = {
    "desc": "Kann im Kursbüro die Telefonnummer angeben, unter der sie am Abend zu erreichen ist.",
    "cat": "Interaktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K037"] = {
    "desc": 'Kann eine Absprache über einen Termin verstehen und weitergeben (z.B. "Besprechung am Freitag um 10 Uhr").',
    "cat": "Interaktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K038"] = {
    "desc": "Kann in alltäglichen Situationen bei Unklarheiten auch mit Hilfe von Gesten um Wiederholung bitten.",
    "cat": "Interaktion mündlich",
    "cluster": "A1 conversation support",
    "cluster_desc": None,
}
KBS["K039"] = {
    "desc": "Kann eine Kollegin bitten, die Wegbeschreibung zum Schwimmbad zu wiederholen.",
    "cat": "Interaktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K040"] = {
    "desc": "Kann den Kursleiter bitten, dass er ihm zeigt, wie die Übung funktioniert, wenn er die Anweisung nicht richtig verstanden hat.",
    "cat": "Interaktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K041"] = {
    "desc": "Kann einen Freund bitten, ihm zu erklären, was ein Wort heißt.",
    "cat": "Interaktion mündlich", "cluster": None, "cluster_desc": None,
}

# ── Interaktion schriftlich (18 KBs) ──
KBS["K042"] = {
    "desc": "Kann mit Hilfe des Wörterbuches einfache, meist stichpunktartige schriftliche Mitteilungen zu vertrauten Themen machen, in denen er/sie die wenigen einfachen grammatischen Strukturen und Satzmuster noch nicht sicher anwendet.",
    "cat": "Interaktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K043"] = {
    "desc": "Kann kurze, einfache Texte schreiben, die zur Aufrechterhaltung von Sozialkontakten beitragen.",
    "cat": "Interaktion schriftlich",
    "cluster": "Micro-writing",
    "cluster_desc": "Short social texts, chat, personal details, simple notes, and connectors like 'und/oder/und dann' connect forms, notes, e-mails, and everyday written exchange.",
}
KBS["K044"] = {
    "desc": "Kann einfache Formulare und Fragebögen mit Angaben zu seiner/ihrer Person verstehen und ausfüllen.",
    "cat": "Interaktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K045"] = {
    "desc": "Kann bei der Ankunft im Hotel das Anmeldeformular ausfüllen (z.B. Name, Adresse, Staatsbürgerschaft, Daten).",
    "cat": "Interaktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K046"] = {
    "desc": "Kann auf einem Fragebogen Angaben zur Person (z.B. Beruf, Alter, Wohnort, Hobbys) machen.",
    "cat": "Interaktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K047"] = {
    "desc": "Kann bei der Kursanmeldung die bisherige Sprachausbildung (z.B. Kursort, Dauer) in einem Fragebogen angeben.",
    "cat": "Interaktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K048"] = {
    "desc": "Kann persönliche Angaben in schriftlicher Form machen und erfragen.",
    "cat": "Interaktion schriftlich",
    "cluster": "Micro-writing",
    "cluster_desc": None,
}
KBS["K049"] = {
    "desc": "Kann für ein Klassenporträt, das die Partnerklasse erhalten soll, mit einfachen Sätzen über sich schreiben und um einen Briefpartner bitten.",
    "cat": "Interaktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K050"] = {
    "desc": "Kann sich einem Partner für eine Lernpartnerschaft mit einfachen Mitteln vorstellen und/oder ihn um Angaben über sich selbst bitten.",
    "cat": "Interaktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K051"] = {
    "desc": "Kann sich beim Einsteigen in einen Chat mit einfachen Mitteln vorstellen und/oder einen Chat-Partner um Informationen bitten.",
    "cat": "Interaktion schriftlich",
    "cluster": "Micro-writing",
    "cluster_desc": None,
}
KBS["K052"] = {
    "desc": "Kann ganz einfache Mitteilungen schreiben.",
    "cat": "Interaktion schriftlich",
    "cluster": "Micro-writing",
    "cluster_desc": None,
}
KBS["K053"] = {
    "desc": "Kann eine Notiz schreiben, in der sie sich bei einer Kollegin für die Blumen zum Geburtstag bedankt.",
    "cat": "Interaktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K054"] = {
    "desc": "Kann einen Arbeitskollegen mit einer kurzen Notiz um einen Termin bitten.",
    "cat": "Interaktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K055"] = {
    "desc": "Kann in einer einfachen schriftlichen Notiz der Kursleiterin mitteilen, dass er in der nächsten Woche nicht da ist.",
    "cat": "Interaktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K056"] = {
    "desc": "Kann einfache Postkarten oder E-Mails schreiben.",
    "cat": "Interaktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K057"] = {
    "desc": "Kann einer Freundin eine Glückwunschkarte (z.B. zum Geburtstag) schreiben.",
    "cat": "Interaktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K058"] = {
    "desc": "Kann eine kurze, einfache Postkarte mit Feriengrüßen schreiben.",
    "cat": "Interaktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K059"] = {
    "desc": "Kann einem Freund eine kurze E-Mail darüber schreiben, was er gerade macht.",
    "cat": "Interaktion schriftlich", "cluster": None, "cluster_desc": None,
}

# ── Produktion mündlich (17 KBs) ──
KBS["K116"] = {
    "desc": "Kann in vertrauten alltäglichen Situationen kurze, unverbundene und meist vorgefertigte Äußerungen machen, mit vielen Pausen, um Begriffe zu suchen, schwierigere Wörter zu artikulieren oder noch einmal neu zu beginnen.",
    "cat": "Produktion mündlich",
    "cluster": "Oral production frame",
    "cluster_desc": "A1 spoken output is short, unconnected, prefabricated, built from simple words, and often linked only with 'und/oder/und dann'.",
}
KBS["K117"] = {
    "desc": "Kann in konkreten, vertrauten Situationen mit einfachen Wörtern, alltäglichen Ausdrücken und sehr einfachen Strukturen wichtige Informationen über sich selbst und die unmittelbare Umgebung geben.",
    "cat": "Produktion mündlich",
    "cluster": "Oral production frame",
    "cluster_desc": None,
}
KBS["K118"] = {
    "desc": "Kann die Buchstaben des Alphabets und ein begrenztes Repertoire an Wörtern und Wendungen so aussprechen, dass er/sie ohne allzu große Anstrengung verstanden wird.",
    "cat": "Produktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K119"] = {
    "desc": "Kann seine/ihre Äußerungen unter Berücksichtigung von Wort- und Satzakzenten und der Sprechmelodie einigermaßen angemessen einsetzen.",
    "cat": "Produktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K120"] = {
    "desc": 'Kann Wörter oder Wortgruppen mit einfachen Konnektoren wie "und", "oder", "und dann" verknüpfen.',
    "cat": "Produktion mündlich",
    "cluster": "Oral production frame",
    "cluster_desc": None,
}
KBS["K121"] = {
    "desc": "Kann mit einfachen, meist unverbundenen Ausdrücken sich selbst beschreiben, was er/sie macht und wo er/sie wohnt.",
    "cat": "Produktion mündlich",
    "cluster": "Oral production frame",
    "cluster_desc": None,
}
KBS["K122"] = {
    "desc": "Kann im Sprachkurs sagen, woher sie kommt und wo sie jetzt wohnt.",
    "cat": "Produktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K123"] = {
    "desc": "Kann Kolleginnen sagen, was sie beruflich macht und was ihr liebstes Hobby ist.",
    "cat": "Produktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K124"] = {
    "desc": "Kann einem Kollegen sagen, was sie derzeit an einem normalen Tag macht.",
    "cat": "Produktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K125"] = {
    "desc": "Kann mit einfachen, meist unverbundenen Ausdrücken über sich, andere Personen und die unmittelbare Umgebung sprechen.",
    "cat": "Produktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K126"] = {
    "desc": "Kann mit einfachen Ausdrücken und Sätzen ihren Partner beschreiben.",
    "cat": "Produktion mündlich",
    "cluster": "Oral production frame",
    "cluster_desc": None,
}
KBS["K127"] = {
    "desc": "Kann beschreiben, wie die Firma heißt, in der sie arbeitet, und was sie dort macht.",
    "cat": "Produktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K128"] = {
    "desc": "Kann bei einer Party einem anderen Gast sagen, wie groß die eigene Familie ist.",
    "cat": "Produktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K129"] = {
    "desc": "Kann Zahlen, wichtige Zeit- und Mengenangaben sowie Daten gut verständlich sprechen.",
    "cat": "Produktion mündlich",
    "cluster": "Numbers/time as exchange currency",
    "cluster_desc": None,
}
KBS["K130"] = {
    "desc": "Kann die eigene Telefonnummer so deutlich sprechen, dass sie mitgeschrieben werden kann.",
    "cat": "Produktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K131"] = {
    "desc": "Kann auf einem Amt wichtige Angaben wie Geburtsdatum oder Adresse verständlich sagen.",
    "cat": "Produktion mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K132"] = {
    "desc": "Kann in einem Geschäft wichtige Größenangaben mit einfachen sprachlichen Mitteln nennen.",
    "cat": "Produktion mündlich", "cluster": None, "cluster_desc": None,
}

# ── Produktion schriftlich (20 KBs) ──
KBS["K133"] = {
    "desc": "Kann kurze, einfache Angaben zur Person und zu ganz alltäglichen und vertrauten Dingen schreiben.",
    "cat": "Produktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K134"] = {
    "desc": "Kann mit Hilfe eines Wörterbuches zu alltäglichen, vertrauten Themen kurze Aufzeichnungen machen.",
    "cat": "Produktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K135"] = {
    "desc": "Kann ihm/ihr bekannte einzelne Wörter und häufig gebrauchte Wendungen einigermaßen korrekt schreiben.",
    "cat": "Produktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K136"] = {
    "desc": 'Kann Wörter oder Wortgruppen mit einfachen Konnektoren wie "und", "oder", "und dann" verknüpfen.',
    "cat": "Produktion schriftlich",
    "cluster": "Micro-writing",
    "cluster_desc": None,
}
KBS["K137"] = {
    "desc": "Kann Namen, einzelne Wörter und kurze Wortgruppen aufschreiben.",
    "cat": "Produktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K138"] = {
    "desc": "Kann Autor, Titel und Preis eines Buches, das er für den Kurs besorgen soll, aufschreiben.",
    "cat": "Produktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K139"] = {
    "desc": "Kann in einem Kurs Aufzeichnungen des Lehrers von Tafel, Folie oder Flipchart-Bogen selbst notieren.",
    "cat": "Produktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K140"] = {
    "desc": "Kann den Titel einer CD, die ihm von einem Freund empfohlen wird, aufschreiben.",
    "cat": "Produktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K141"] = {
    "desc": "Kann in sehr vertrauten Bereichen einfache Notizen für sich machen, die Zeit- und Ortsangaben enthalten.",
    "cat": "Produktion schriftlich",
    "cluster": "Numbers/time as exchange currency",
    "cluster_desc": None,
}
KBS["K142"] = {
    "desc": "Kann für sich einen Lernplan (mit Wochentagen, Daten, Uhrzeit und Aktivitäten) schreiben.",
    "cat": "Produktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K143"] = {
    "desc": "Kann sich geänderte Kursräume und Terminänderungen für die folgende Kurswoche von einem Aushang notieren.",
    "cat": "Produktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K144"] = {
    "desc": "Kann sich den Termin und die Uhrzeiten für den bevorstehenden Betriebsausflug notieren.",
    "cat": "Produktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K145"] = {
    "desc": "Kann in Stichpunkten Fakten und Daten aufschreiben, die sich auf alltägliche Aufgaben beziehen.",
    "cat": "Produktion schriftlich",
    "cluster": "Micro-writing",
    "cluster_desc": None,
}
KBS["K146"] = {
    "desc": "Kann in einfacher Form ihren Reiseplan und ihre Reiseroute notieren.",
    "cat": "Produktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K147"] = {
    "desc": "Kann in einer Wohngemeinschaft den Putzplan (z.B. Tage, Namen, Räumlichkeiten) schreiben.",
    "cat": "Produktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K148"] = {
    "desc": "Kann sich im Betrieb auf Anweisung der Chefin notieren, welche Seiten er wie oft kopieren soll.",
    "cat": "Produktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K149"] = {
    "desc": "Kann einfache persönliche Angaben in geschriebener Form machen.",
    "cat": "Produktion schriftlich",
    "cluster": "Micro-writing",
    "cluster_desc": None,
}
KBS["K150"] = {
    "desc": "Kann mit einfachen Sätzen schreiben, wo und wie er wohnt.",
    "cat": "Produktion schriftlich",
    "cluster": "Micro-writing",
    "cluster_desc": None,
}
KBS["K151"] = {
    "desc": "Kann über andere Personen schreiben, was diese machen.",
    "cat": "Produktion schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K152"] = {
    "desc": "Kann für eine Vorstellungsrunde im Kurs wichtige persönliche Angaben aufschreiben.",
    "cat": "Produktion schriftlich", "cluster": None, "cluster_desc": None,
}

# ── Rezeption mündlich (24 KBs) ──
KBS["K060"] = {
    "desc": "Kann vertraute alltägliche Ausdrücke und einfache Sätze verstehen, die konkrete Bedürfnisse des täglichen Lebens betreffen, wenn sie deutlich und langsam in Standardsprache gesprochen und wichtige Sachen wiederholt werden.",
    "cat": "Rezeption mündlich",
    "cluster": "Text/list reading",
    "cluster_desc": "Short text, familiar topic, visual support, internationalisms, list-like structure, and repeated reading bridge directly into K163 and K176.",
}
KBS["K061"] = {
    "desc": "Kann ihm/ihr bekannte Wörter und sehr einfache Strukturen verstehen, die ihn/sie selbst, die Familie und Dinge aus der unmittelbaren Umgebung betreffen, wenn langsam und klar gesprochen wird.",
    "cat": "Rezeption mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K062"] = {
    "desc": "Kann in langsam und deutlich gesprochenen kurzen Texten, die einen erheblichen Anteil an Internationalismen enthalten und Pausen zum Erfassen der Bedeutung bieten, ihm vertraute Themen verstehen.",
    "cat": "Rezeption mündlich",
    "cluster": "Text/list reading",
    "cluster_desc": None,
}
KBS["K063"] = {
    "desc": "Kann Namen, Zahlen, Preise und Zeitangaben verstehen, wenn deutlich gesprochen wird.",
    "cat": "Rezeption mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K064"] = {
    "desc": "Kann im vertrauten Bereich einfache Informationen, die Zeit- und Ortsangaben enthalten, verstehen.",
    "cat": "Rezeption mündlich",
    "cluster": "Numbers/time as exchange currency",
    "cluster_desc": None,
}
KBS["K065"] = {
    "desc": 'Kann eine einfache Terminmitteilung von Freunden oder Kollegen verstehen (z.B. "Freitag, 10.00 Uhr, Treffen").',
    "cat": "Rezeption mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K066"] = {
    "desc": "Kann eine einfache Mitteilung der Sekretärin über Zeiten, Termine und Räume, in denen ein Kurs abgehalten wird, verstehen.",
    "cat": "Rezeption mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K067"] = {
    "desc": "Kann bei einer Veranstaltung eine Ansage für das Publikum über die genaue Zeit des Beginns verstehen.",
    "cat": "Rezeption mündlich",
    "cluster": "Numbers/time as exchange currency",
    "cluster_desc": None,
}
KBS["K068"] = {
    "desc": "Kann in mündlichen Texten häufig gebrauchte Formeln (z.B. für Begrüßungen, Verabschiedungen oder Entschuldigungen) verstehen.",
    "cat": "Rezeption mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K069"] = {
    "desc": "Kann im Fernsehen die Begrüßung der Zuschauer am Anfang der Sendung verstehen.",
    "cat": "Rezeption mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K070"] = {
    "desc": "Kann am Ende eines Radiointerviews die Dank- und Abschiedsformeln verstehen.",
    "cat": "Rezeption mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K071"] = {
    "desc": "Kann verstehen, wenn die Gastgeberin ihre Gäste begrüßt.",
    "cat": "Rezeption mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K072"] = {
    "desc": "Kann in einfachen kurzen Texten, die langsam und deutlich gesprochen werden, internationale Wörter, Namen und Zahlen verstehen.",
    "cat": "Rezeption mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K073"] = {
    "desc": "Kann in einem Sprachlernprogramm verstehen, zu welcher Übung im Begleitheft ein Hörtext gehört und was er damit machen soll.",
    "cat": "Rezeption mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K074"] = {
    "desc": 'Kann am Flughafen einen kurzen Aufruf verstehen (z.B. "Herr Bauer zur Information bitte, Herr Bauer!").',
    "cat": "Rezeption mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K075"] = {
    "desc": 'Kann die Durchsage "Das Auto mit dem Kennzeichen [eigene Nummer] versperrt eine Einfahrt!" verstehen.',
    "cat": "Rezeption mündlich",
    "cluster": "Numbers/time as exchange currency",
    "cluster_desc": None,
}
KBS["K076"] = {
    "desc": "Kann in vertrauten Situationen kurze, einfache und klare Anweisungen verstehen.",
    "cat": "Rezeption mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K077"] = {
    "desc": 'Kann die Anweisung des Kursleiters "Schlagen Sie das Buch auf S. 14 auf" verstehen, besonders wenn diese gestisch oder visuell unterstützt wird.',
    "cat": "Rezeption mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K078"] = {
    "desc": 'Kann bei einer Computerschulung einfache Anweisungen verstehen (z.B. "Drücken Sie jetzt auf Enter").',
    "cat": "Rezeption mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K079"] = {
    "desc": "Kann eine Kollegin verstehen, die ihm mit einfachen Worten den Weg zu einem vereinbarten Treffpunkt erklärt.",
    "cat": "Rezeption mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K080"] = {
    "desc": "Kann in Nachrichten, vor allem in Fernsehnachrichten, die Namen, Zeit- und Ortsangaben und einen erheblichen Anteil an Internationalismen enthalten, das Thema identifizieren.",
    "cat": "Rezeption mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K081"] = {
    "desc": "Kann als Zuschauer von Fernsehnachrichten die Themen der verschiedenen Beiträge identifizieren.",
    "cat": "Rezeption mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K082"] = {
    "desc": 'Kann in einem Bericht zu einem vertrauten Thema in groben Zügen verstehen, welche Information neu ist (z.B. "Putin wurde bei den Wahlen in Russland zum Präsidenten gewählt").',
    "cat": "Rezeption mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K083"] = {
    "desc": 'Kann in Sportberichten die Ergebnisse seiner Lieblingssportart verstehen (z.B. "Schalke 04, Borussia Dortmund, 4:1").',
    "cat": "Rezeption mündlich", "cluster": None, "cluster_desc": None,
}

# ── Rezeption schriftlich (32 KBs) ──
KBS["K084"] = {
    "desc": "Kann einzelne Wörter und sehr einfache Sätze in einfachen und übersichtlichen alltäglichen Texten verstehen, die konkrete Bereiche und Bedürfnisse des täglichen Lebens betreffen.",
    "cat": "Rezeption schriftlich",
    "cluster": "Text/list reading",
    "cluster_desc": None,
}
KBS["K085"] = {
    "desc": "Kann in informierenden Texten, die viele Internationalismen enthalten und/oder illustriert sind, das Thema identifizieren und einzelne Informationen verstehen.",
    "cat": "Rezeption schriftlich",
    "cluster": "Text/list reading",
    "cluster_desc": None,
}
KBS["K086"] = {
    "desc": "Kann Teile von kurzen, einfachen Texten verstehen, wenn er/sie Gelegenheit zu wiederholtem Lesen hat.",
    "cat": "Rezeption schriftlich",
    "cluster": "Text/list reading",
    "cluster_desc": None,
}
KBS["K087"] = {
    "desc": "Kann Namen, Zahlen, Preise und Zeitangaben sowie einzelne Wörter und sehr einfache Ausdrücke verstehen, wenn der Kontext vertraut ist.",
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K088"] = {
    "desc": "Kann in knappen, einfachen Texten in geläufigsten Alltagssituationen Namen, Zahlen, Wörter und sehr einfache Strukturen verstehen.",
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K089"] = {
    "desc": "Kann aus dem Informationsblatt für die Hausbewohner entnehmen, wann und wo eine Versammlung stattfindet.",
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K090"] = {
    "desc": "Kann am Arbeitsplatz einen Aushang über den Betriebsausflug (z.B. Termin, Abfahrtszeiten, Zielort) verstehen.",
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K091"] = {
    "desc": "Kann beim Durchblättern von Kursprogrammen Termine, Anzahl und Dauer der Kurseinheiten und den Preis der Kurse verstehen.",
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K092"] = {
    "desc": "Kann den Inhalt von sehr einfachen Informationstexten und listenartigen Darstellungen zu vertrauten Themen erfassen, besonders wenn diese viele internationale Wörter und/oder visuelle Elemente enthalten.",
    "cat": "Rezeption schriftlich",
    "cluster": "Text/list reading",
    "cluster_desc": None,
}
KBS["K093"] = {
    "desc": "Kann in einem Kinoprogramm einen Film für den Abend aussuchen und Ort und Zeitpunkt des Beginns verstehen.",
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K094"] = {
    "desc": "Kann sich über Produkte, die sie für ihr Hobby braucht, informieren (z.B. über verschiedene Snowboards: Maße, Preis, Qualitätsangaben).",
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K095"] = {
    "desc": "Kann aus einem Fahrplan Abfahrts- und Ankunftszeiten für ein einfaches Reiseziel entnehmen.",
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K096"] = {
    "desc": "Kann aus kurzen informierenden Texten Angaben zu Personen und Orten entnehmen.",
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K097"] = {
    "desc": "Kann in einem Zeitungsartikel Angaben zu Alter, Wohnort und Beschäftigung einer Person verstehen.",
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K098"] = {
    "desc": "Kann als Fußballfan nach einem Spielabend in der Zeitung die Ergebnisse suchen und verstehen.",
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K099"] = {
    "desc": "Kann aus dem Inlay einer CD die wichtigsten biografischen Angaben der betreffenden Musikerin entnehmen.",
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K100"] = {
    "desc": "Kann Wörter und Ausdrücke in öffentlichen Aufschriften, denen man im Alltag oft begegnet, verstehen, besonders wenn sie konventionelle Logos oder Farben enthalten.",
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K101"] = {
    "desc": 'Kann wichtige Orientierungsschilder auf der Straße (z.B. "Bahnhof", "Parkplatz") verstehen.',
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K102"] = {
    "desc": 'Kann in einem Kaufhaus einzelne Angaben auf den Informationstafeln verstehen (z.B. "Sportartikel", "Lebensmittel", "Computerabteilung").',
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K103"] = {
    "desc": 'Kann an öffentlichen Orten Schilder wie "Rauchen verboten" verstehen.',
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K104"] = {
    "desc": "Kann kurze, einfache schriftliche Anleitungen verstehen, besonders wenn diese illustriert sind.",
    "cat": "Rezeption schriftlich",
    "cluster": "Text/list reading",
    "cluster_desc": None,
}
KBS["K105"] = {
    "desc": 'Kann kurze, einfache Orientierungshilfen wie "2. Stock rechts, Zimmer 24" verstehen, besonders wenn diese zusätzlich illustriert sind.',
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K106"] = {
    "desc": "Kann auf Medikamenten einfache Anweisungen verstehen (z.B. Menge, Zeit der Einnahme).",
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K107"] = {
    "desc": "Kann die wichtigsten Informationen aus den Sicherheitsvorschriften am Arbeitsplatz verstehen, wenn diese mit Logos illustriert sind.",
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K108"] = {
    "desc": "Kann in bewusst einfach geschriebenen kurzen Postkarten, E-Mails oder Briefen den Anlass oder die Hauptinformation verstehen.",
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K109"] = {
    "desc": "Kann Feriengrüße auf einer Postkarte verstehen.",
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K110"] = {
    "desc": "Kann den Anlass einer Postkarte verstehen (z.B. Feiertag, Gratulation, Jahreswechsel etc.).",
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K111"] = {
    "desc": "Kann eine E-Mail, die zu einem Treffen einlädt, verstehen.",
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K112"] = {
    "desc": "Kann elementare Befehle eines Computerprogramms verstehen.",
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K113"] = {
    "desc": 'Kann als Benutzer eines Computers Wörter wie "speichern", "löschen", "öffnen", "schließen" verstehen.',
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K114"] = {
    "desc": 'Kann im Internetcafé ein E-Mail-Programm benutzen und dabei Angaben wie "Nachricht neu", "Senden", "Empfangen" verstehen.',
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}
KBS["K115"] = {
    "desc": "Kann als Benutzerin eines Sprachlernprogramms auf CD-ROM verstehen, wie sie eine Übung ausdrucken kann.",
    "cat": "Rezeption schriftlich", "cluster": None, "cluster_desc": None,
}

# ── Sprachmittlung mündlich (24 KBs) ──
KBS["K153"] = {
    "desc": "Kann vereinzelte bekannte Wörter oder Ausdrücke aus häufig gebrauchten, einfachen und kurzen deutschsprachigen Äußerungen zu vertrauten Themen, die langsam und ganz deutlich in Standardsprache gesprochen werden, anderen Personen in der gemeinsamen Sprache weitergeben.",
    "cat": "Sprachmittlung mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K154"] = {
    "desc": "Kann Namen, Zahlen, Preisangaben und sehr einfache Informationen aus einfachen schriftlichen deutschen Texten von unmittelbarem Interesse, die illustriert und einfach strukturiert sind oder viele Internationalismen enthalten, anderen Personen in der gemeinsamen Sprache weitergeben.",
    "cat": "Sprachmittlung mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K155"] = {
    "desc": "Kann aus kurzen deutschsprachigen mündlichen Äußerungen wichtige Informationen, die auf Namen oder Zahlen basieren, anderen Personen in der gemeinsamen Sprache weitergeben.",
    "cat": "Sprachmittlung mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K156"] = {
    "desc": "Kann einer Bekannten an der Hotelrezeption in Berlin die Auskunft der deutschsprachigen Empfangsdame über die Frühstückszeit in der gemeinsamen Sprache weitergeben.",
    "cat": "Sprachmittlung mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K157"] = {
    "desc": "Kann beim Einkaufen in Zürich die Information der deutschsprachigen Verkäuferin über den Preis eines Kleides einer Bekannten in der gemeinsamen Sprache weitergeben.",
    "cat": "Sprachmittlung mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K158"] = {
    "desc": "Kann bei der Einschreibung für einen Deutschkurs im Sekretariat wichtige Informationen zu den Kosten und zum Kursbeginn einem Bekannten in der gemeinsamen Sprache weitergeben.",
    "cat": "Sprachmittlung mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K159"] = {
    "desc": "Kann aus kurzen deutschsprachigen mündlichen Äußerungen ganz einfache, alltägliche und ihm/ihr vertraute Informationen anderen Personen in der gemeinsamen Sprache weitergeben.",
    "cat": "Sprachmittlung mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K160"] = {
    "desc": "Kann auf einer Party einer Freundin einfache Fragen der deutschsprachigen Kollegen zu Herkunft, Wohnort und zur Dauer des Aufenthalts in der gemeinsamen Sprache weitergeben.",
    "cat": "Sprachmittlung mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K161"] = {
    "desc": 'Kann in einem Restaurant eine einfache Bemerkung des deutschsprachigen Kellners (z.B. "Mit oder ohne Eis?") einer Kollegin in der gemeinsamen Sprache weitergeben.',
    "cat": "Sprachmittlung mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K162"] = {
    "desc": 'Kann in einem Geschäft die Frage des deutschsprachigen Verkäufers nach der Zahlungsart (z.B. "Bezahlen Sie mit Karte?") für einen Kollegen in der gemeinsamen Sprache übersetzen.',
    "cat": "Sprachmittlung mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K163"] = {
    "desc": "Kann einzelne Informationen aus einem kurzen schriftlichen, oft listenartigen deutschsprachigen Text zu vertrauten Themen anderen Personen in der gemeinsamen Sprache weitergeben, wenn der Text einfachen Basiswortschatz, Internationalismen oder visuelle Elemente enthält.",
    "cat": "Sprachmittlung mündlich",
    "cluster": None,
    "cluster_desc": None,
    "_bridge_from": "Text/list reading",
}
KBS["K164"] = {
    "desc": "Kann einer neu eingezogenen Mitbewohnerin im Studentenwohnheim wichtige Angaben einer deutschsprachigen schriftlichen Einladung zu einem Sommerfest (z.B. Ort, Tag und Uhrzeit) in der gemeinsamen Sprache weitergeben.",
    "cat": "Sprachmittlung mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K165"] = {
    "desc": "Kann für einen Touristen einzelne einfache Wörter (z.B. Kinder - Eltern - Zug - Restaurant) aus einem deutschsprachigen Reiseprospekt in die gemeinsame Sprache übersetzen.",
    "cat": "Sprachmittlung mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K166"] = {
    "desc": "Kann einfache Begriffe (z.B. Sonne, Regen) der Wettervorhersage aus einer deutschsprachigen Tageszeitung für Bekannte in die gemeinsame Sprache übersetzen.",
    "cat": "Sprachmittlung mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K167"] = {
    "desc": 'Kann aus einer anderen Sprache häufig gebrauchte Ausdrücke und Strukturen (z.B. "Guten Tag!", "Guten Appetit!", "Bezahlen, bitte!") an Deutschsprachige auf Deutsch weitergeben, wobei der Gesprächspartner beim Formulieren helfen kann.',
    "cat": "Sprachmittlung mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K168"] = {
    "desc": "Kann aus schriftlichen Texten einer anderen Sprache einige wichtige Wörter aus dem Basiswortschatz oder andere Informationen mit Hilfe eines Wörterbuches an Deutschsprachige auf Deutsch weitergeben, wobei aufgrund der Aussprache auch ein klärendes Nachfragen des Partners nötig sein kann.",
    "cat": "Sprachmittlung mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K169"] = {
    "desc": "Kann in sehr vertrauten Situationen geläufige mündliche Informationen oder Fragen aus einer anderen Sprache Deutschsprachigen sehr einfach auf Deutsch weitergeben.",
    "cat": "Sprachmittlung mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K170"] = {
    "desc": 'Kann in einem Restaurant helfen, den Getränkewunsch einer Bekannten (z.B. "Un verre d\'eau, s\'il vous plaît!") für die deutschsprachige Bedienung auf Deutsch zu übersetzen.',
    "cat": "Sprachmittlung mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K171"] = {
    "desc": 'Kann einem deutschsprachigen Touristen die Wegerklärung eines Polizisten mit sehr einfachen Worten (z.B. "rechts", "links") auf Deutsch weitergeben.',
    "cat": "Sprachmittlung mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K172"] = {
    "desc": "Kann in einem Geschäft einem deutschen Touristen behilflich sein und für ihn auf Deutsch den Preis von Waren nennen.",
    "cat": "Sprachmittlung mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K173"] = {
    "desc": "Kann einfache anderssprachige Informationen von Schildern und Aufschriften Deutschsprachigen in Einzelwörtern auf Deutsch weitergeben.",
    "cat": "Sprachmittlung mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K174"] = {
    "desc": 'Kann die Aufschrift auf dem Schild einer Geschäftstür (z.B. "fermé") für einen deutschsprachigen Touristen übersetzen.',
    "cat": "Sprachmittlung mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K175"] = {
    "desc": 'Kann in einem Restaurant die Aufschrift (z.B. "caballeros") auf der Toilettentür für einen deutschsprachigen Touristen übersetzen.',
    "cat": "Sprachmittlung mündlich", "cluster": None, "cluster_desc": None,
}
KBS["K176"] = {
    "desc": 'Kann im Hotel einfache Begriffe auf der Informationstafel (z.B. "breakfast") für einen deutschsprachigen Gast übersetzen.',
    "cat": "Sprachmittlung mündlich",
    "cluster": None,
    "cluster_desc": None,
    "_bridge_from": "Text/list reading",
}

# ═══════════════════════════════════════════════════════════════
#  CLUSTERS
# ═══════════════════════════════════════════════════════════════

CLUSTERS = {
    "A1 conversation support": {
        "members": {"K001", "K003", "K004", "K005", "K006", "K007", "K030", "K038"},
        "desc": "Slow partner, repetition, pauses, short utterances, intonation, and repair are the normal operating system for A1 speech.",
    },
    "Social contact operators": {
        "members": {"K009", "K010", "K014", "K017", "K018", "K022", "K026"},
        "desc": "Greetings, introductions, well-being, likes/dislikes, small requests, and thanks are entry/exit moves inside scenes, not full replacement scenes.",
    },
    "Numbers/time as exchange currency": {
        "members": {"K034", "K064", "K067", "K075", "K129", "K141"},
        "desc": "Numbers, prices, times, dates, quantities, and short notes are portable information types across hotel, course, shop, transport, workplace, and appointment scenes.",
    },
    "Micro-writing": {
        "members": {"K043", "K048", "K051", "K052", "K136", "K145", "K149", "K150"},
        "desc": "Short social texts, chat, personal details, simple notes, and connectors like 'und/oder/und dann' connect forms, notes, e-mails, and everyday written exchange.",
    },
    "Oral production frame": {
        "members": {"K116", "K117", "K120", "K121", "K126"},
        "desc": "A1 spoken output is short, unconnected, prefabricated, built from simple words, and often linked only with 'und/oder/und dann'.",
    },
    "Text/list reading": {
        "members": {"K060", "K062", "K084", "K085", "K086", "K092", "K104"},
        "desc": "Short text, familiar topic, visual support, internationalisms, list-like structure, and repeated reading bridge directly into K163 and K176.",
        "bridges_to": {"K163", "K176"},
    },
}

CATEGORIES = sorted(set(k["cat"] for k in KBS.values()))
CAT_KB = defaultdict(list)
for kid, kdata in KBS.items():
    CAT_KB[kdata["cat"]].append(kid)

# ── KEYWORD HOOKS (Triggergerüche) ──
# Extract the KEY scenario from each KB
SCENE_WORDS = {
    "K007": "Intonation einsetzen",
    "K006": "Intonation interpretieren",
    "K005": "Pausen, Begriffe suchen",
    "K004": "fremder Akzent, Nachfragen",
    "K003": "direkt gerichtete Fragen",
    "K001": "Partner langsam, hilft",
    "K002": "Missverständnisse",
    "K008": "buchstabierte Wörter, Namen, Adressen",
    "K009": "Kontakte, Grüßen, Höflichkeitsformeln",
    "K010": "Begrüßungen, Verabschiedungen",
    "K011": "Gruppe, dazustoßen",
    "K012": "Arbeitsschluss, Abschiedsgruß",
    "K013": "Amt, verabschieden",
    "K014": "vorstellen, vorgestellt werden",
    "K015": "Kursgruppe, Vorstellungsrunde",
    "K016": "Arbeitsplatz, Kollegin vorgestellt",
    "K017": "neu in Gruppe, vorgestellt",
    "K018": "Befinden fragen, antworten",
    "K019": 'Chef "Wie geht\'s?"',
    "K020": "Freundin, wie es geht",
    "K021": "Kursort, Kolleginnen, wie geht's",
    "K022": "Vorlieben, Abneigungen",
    "K023": "Hobby, was gern macht",
    "K024": "Musik, mag/nicht mag",
    "K025": "Vorlieben beim Essen",
    "K026": "bitten, bedanken",
    "K027": "Stift, Papier, bitten, bedanken",
    "K028": "Rezeption, Pass",
    "K029": "Brot bitten, weitergeben",
    "K030": "einfache Antworten",
    "K031": "Firma, arbeitet",
    "K032": "Cafeteria, Herkunft, Muttersprache",
    "K033": "nach dem Kurs",
    "K034": "Zahlen, elementare Angaben",
    "K035": "Einkäufe, Zeigen, Gesten",
    "K036": "Telefonnummer angeben",
    "K037": "Termin, Besprechung",
    "K038": "Gesten, Wiederholung bitten",
    "K039": "Wegbeschreibung wiederholen",
    "K040": "Übung zeigen",
    "K041": "Wort erklären",
    "K042": "Wörterbuch, stichpunktartig",
    "K043": "Sozialkontakte, Texte schreiben",
    "K044": "Formulare, Fragebögen",
    "K045": "Hotel, Anmeldeformular",
    "K046": "Fragebogen, Person",
    "K047": "Kursanmeldung, Sprachausbildung",
    "K048": "persönliche Angaben schriftlich",
    "K049": "Klassenporträt, Briefpartner",
    "K050": "Lernpartnerschaft, vorstellen",
    "K051": "Chat, vorstellen",
    "K052": "einfache Mitteilungen",
    "K053": "Notiz, Blumen, bedankt",
    "K054": "Notiz, Termin bitten",
    "K055": "Notiz, nächste Woche nicht da",
    "K056": "Postkarten, E-Mails",
    "K057": "Glückwunschkarte",
    "K058": "Postkarte, Feriengrüße",
    "K059": "E-Mail, was er macht",
    "K060": "vertraute Ausdrücke, langsam, wiederholt",
    "K061": "Familie, Umgebung, langsam klar",
    "K062": "Internationalismen, Pausen",
    "K063": "Namen, Zahlen, Preise, Zeitangaben hören",
    "K064": "Zeit- und Ortsangaben hören",
    "K065": "Terminmitteilung, Freunde",
    "K066": "Sekretärin, Zeiten Kurs",
    "K067": "Ansage, Beginnzeit",
    "K068": "Formeln, Begrüßungen, Entschuldigungen",
    "K069": "Fernsehen, Begrüßung",
    "K070": "Radiointerview, Dank, Abschied",
    "K071": "Gastgeberin, begrüßt",
    "K072": "internationale Wörter, Namen, Zahlen",
    "K073": "Sprachlernprogramm, Übung",
    "K074": "Flughafen, Aufruf",
    "K075": "Durchsage, Auto Kennzeichen",
    "K076": "einfache Anweisungen",
    "K077": "Buch aufschlagen",
    "K078": "Computerschulung, Enter",
    "K079": "Weg erklären",
    "K080": "Fernsehnachrichten, Thema",
    "K081": "Themen, Beiträge identifizieren",
    "K082": "neue Information, Bericht",
    "K083": "Sportberichte, Ergebnisse",
    "K084": "einzelne Wörter, alltägliche Texte",
    "K085": "Internationalismen, illustriert",
    "K086": "wiederholtes Lesen",
    "K087": "Namen, Zahlen, Preise lesen",
    "K088": "knappe Texte, Alltagssituationen",
    "K089": "Informationsblatt, Versammlung",
    "K090": "Aushang, Betriebsausflug",
    "K091": "Kursprogramme, Preis",
    "K092": "listenartig, visuelle Elemente",
    "K093": "Kinoprogramm, Film",
    "K094": "Produkte, Hobby, Snowboard",
    "K095": "Fahrplan, Abfahrtszeiten",
    "K096": "Angaben zu Personen und Orten",
    "K097": "Zeitungsartikel, Alter, Wohnort",
    "K098": "Fußball, Ergebnisse Zeitung",
    "K099": "CD Inlay, Musikerin",
    "K100": "Aufschriften, Logos, Farben",
    "K101": "Orientierungsschilder, Bahnhof",
    "K102": "Kaufhaus, Informationstafeln",
    "K103": "Rauchen verboten",
    "K104": "schriftliche Anleitungen, illustriert",
    "K105": "Orientierungshilfen, 2. Stock",
    "K106": "Medikamente, Einnahme",
    "K107": "Sicherheitsvorschriften, Logos",
    "K108": "Postkarten, E-Mails, Anlass",
    "K109": "Feriengrüße, Postkarte",
    "K110": "Anlass Postkarte",
    "K111": "E-Mail, Treffen einlädt",
    "K112": "Computerprogramm, Befehle",
    "K113": "speichern, löschen, öffnen",
    "K114": "E-Mail-Programm, Internetcafé",
    "K115": "Sprachlernprogramm, ausdrucken",
    "K116": "kurze unverbundene Äußerungen, Pausen",
    "K117": "Information über sich, unmittelbare Umgebung",
    "K118": "Buchstaben aussprechen",
    "K119": "Wort- und Satzakzente, Sprechmelodie",
    "K120": "Konnektoren und/oder/und dann",
    "K121": "sich selbst beschreiben, wohnt",
    "K122": "woher, wo wohnt",
    "K123": "beruflich, Hobby",
    "K124": "normaler Tag",
    "K125": "andere Personen, Umgebung sprechen",
    "K126": "Partner beschreiben",
    "K127": "Firma, was macht",
    "K128": "Familie, wie groß",
    "K129": "Zahlen, Zeit, Mengen sprechen",
    "K130": "Telefonnummer sprechen",
    "K131": "Amt, Geburtsdatum, Adresse",
    "K132": "Geschäft, Größenangaben",
    "K133": "Angaben zur Person schreiben",
    "K134": "Wörterbuch, Aufzeichnungen",
    "K135": "Wörter korrekt schreiben",
    "K136": "Konnektoren und/oder schriftlich",
    "K137": "Namen, Wortgruppen aufschreiben",
    "K138": "Autor, Titel, Preis Buch",
    "K139": "Tafel, Flipchart notieren",
    "K140": "CD Titel aufschreiben",
    "K141": "Notizen, Zeit- und Ortsangaben",
    "K142": "Lernplan, Wochentage",
    "K143": "Aushang, Kursräume notieren",
    "K144": "Betriebsausflug, Termin notieren",
    "K145": "Fakten und Daten, Stichpunkte",
    "K146": "Reiseplan, Reiseroute notieren",
    "K147": "Putzplan, Wohngemeinschaft",
    "K148": "kopieren, Seiten notieren",
    "K149": "persönliche Angaben geschrieben",
    "K150": "wo und wie wohnt schreiben",
    "K151": "andere Personen, was machen schreiben",
    "K152": "Vorstellungsrunde, Angaben aufschreiben",
    "K153": "bekannte Wörter, gemeinsame Sprache weitergeben",
    "K154": "Namen, Zahlen aus Texten weitergeben",
    "K155": "Informationen basierend auf Namen/Zahlen weitergeben",
    "K156": "Hotelrezeption, Frühstückszeit weitergeben",
    "K157": "Einkaufen, Preis weitergeben",
    "K158": "Deutschkurs, Kosten weitergeben",
    "K159": "alltägliche Informationen weitergeben",
    "K160": "Party, Herkunft weitergeben",
    "K161": "Restaurant, Kellner weitergeben",
    "K162": "Geschäft, Zahlungsart übersetzen",
    "K163": "listenartiger Text, Informationen weitergeben",
    "K164": "Studentenwohnheim, Einladung weitergeben",
    "K165": "Reiseprospekt, Wörter übersetzen",
    "K166": "Wettervorhersage, übersetzen",
    "K167": "andere Sprache → Deutsch weitergeben",
    "K168": "Wörterbuch, Basiswortschatz weitergeben",
    "K169": "geläufige Infos → Deutsch weitergeben",
    "K170": "Getränkewunsch → Deutsch übersetzen",
    "K171": "Wegerklärung → Deutsch weitergeben",
    "K172": "Tourist, Preis nennen",
    "K173": "Schilder, Aufschriften weitergeben",
    "K174": "fermé → geschlossen übersetzen",
    "K175": "caballeros → Herren übersetzen",
    "K176": "breakfast → Frühstück übersetzen",
}


# ═══════════════════════════════════════════════════════════════
#  DRILL MODES
# ═══════════════════════════════════════════════════════════════

def drill_kb_to_desc():
    """KB number → recall description."""
    print("\n╔══════════════════════════════════════╗")
    print("║  DRILL: KB-Nummer → Beschreibung    ║")
    print("╚══════════════════════════════════════╝")
    print("Enter 'q' to quit, '?' for hint, 'c' for category\n")

    pool = list(KBS.keys())
    random.shuffle(pool)
    correct = 0
    total = 0

    for kid in pool:
        data = KBS[kid]
        total += 1
        print(f"\n── {kid} ({data['cat']}) ──")
        ans = input("Beschreibung? ").strip()

        if ans.lower() == "q":
            break
        if ans == "?":
            keywords = SCENE_WORDS.get(kid, "kein Stichwort")
            print(f"  💡 Stichwort: {keywords}")
            ans = input("Beschreibung? ").strip()
        if ans == "c":
            print(f"  Kategorie: {data['cat']}")
            ans = input("Beschreibung? ").strip()

        print(f"\n  📋 SOLL: {data['desc']}")
        self_eval = input("  Richtig? [y/n/s(treng)] ").strip().lower()
        if self_eval == "y":
            correct += 1
        elif self_eval == "s":
            correct += 0.5
        print(f"  ── Score: {correct}/{total} ({correct/total*100:.0f}%) ──\n")

    print(f"\n=== ENDE: {correct}/{total} korrekt ===")


def drill_desc_to_kb():
    """Description → recall KB number and category."""
    print("\n╔══════════════════════════════════════╗")
    print("║  DRILL: Beschreibung → KB-Nummer    ║")
    print("╚══════════════════════════════════════╝")

    pool = list(KBS.keys())
    random.shuffle(pool)
    correct = 0
    total = 0

    for kid in pool:
        data = KBS[kid]
        total += 1
        print(f"\n── {data['cat']} ──")
        print(f"📝 {data['desc']}")
        ans = input("KB-Nummer? ").strip()

        if ans.lower() == "q":
            break
        if ans == "?":
            print(f"  💡 Bereich {data['cat']}, {SCENE_WORDS.get(kid, '')}")
            ans = input("KB-Nummer? ").strip()

        print(f"  📋 SOLL: {kid}")
        if ans.upper() == kid:
            correct += 1
            print("  ✅")
        else:
            print(f"  ❌ (du: {ans})")
        print(f"  ── Score: {correct}/{total} ──\n")

    print(f"\n=== ENDE: {correct}/{total} korrekt ===")


def drill_cluster():
    """Cluster name → recall all members."""
    print("\n╔══════════════════════════════════════╗")
    print("║  DRILL: Cluster → KBs               ║")
    print("╚══════════════════════════════════════╝")
    print("Name all KBs in the cluster. Separate with spaces or commas.\n")

    pool = list(CLUSTERS.keys())
    random.shuffle(pool)

    for cl in pool:
        cdata = CLUSTERS[cl]
        expected = cdata["members"]
        print(f"\n── CLUSTER: {cl} ──")
        print(f"   {cdata['desc']}")
        ans = input("KBs? ").strip().upper()

        if ans.lower() == "q":
            break

        # parse answer
        import re
        given = set(re.findall(r"K\d+", ans))
        missing = expected - given
        extra = given - expected
        correct_count = len(expected & given)

        print(f"  🎯 {correct_count}/{len(expected)} richtig")
        if missing:
            print(f"  ❌ Fehlend: {', '.join(sorted(missing))}")
        if extra:
            print(f"  ➕ Extra: {', '.join(sorted(extra))}")
        if "bridges_to" in cdata:
            print(f"  🌉 Bridges to: {', '.join(sorted(cdata['bridges_to']))}")


def drill_category():
    """Category → recall range of KBs."""
    print("\n╔══════════════════════════════════════╗")
    print("║  DRILL: Kategorie → KB-Bereich      ║")
    print("╚══════════════════════════════════════╝")

    cats = sorted(CATEGORIES)
    random.shuffle(cats)

    for cat in cats:
        kbs = sorted(CAT_KB[cat], key=lambda x: int(x[1:]))
        range_str = f"{kbs[0]}–{kbs[-1]} (count: {len(kbs)})"
        print(f"\n── {cat} ──")
        ans = input("KB-Bereich? ").strip()

        if ans.lower() == "q":
            break
        print(f"  📋 {range_str}")
        print(f"  Liste: {', '.join(kbs)}")


def drill_keywords():
    """Key scenario trigger words → recall KB."""
    print("\n╔══════════════════════════════════════╗")
    print("║  DRILL: Stichwort → KB-Nummer       ║")
    print("╚══════════════════════════════════════╝")

    pool = list(SCENE_WORDS.keys())
    random.shuffle(pool)
    correct = 0
    total = 0

    for kid in pool:
        kw = SCENE_WORDS[kid]
        total += 1
        print(f"\n── {KBS[kid]['cat']} ──")
        print(f"🏷️  {kw}")
        ans = input("KB? ").strip().upper()

        if ans.lower() == "q":
            break
        if ans == kid:
            correct += 1
            print("  ✅")
        else:
            print(f"  ❌ SOLL: {kid}")
        print(f"  Score: {correct}/{total}")


def drill_gap_fill():
    """Show description with key words blanked out."""
    print("\n╔══════════════════════════════════════╗")
    print("║  DRILL: Lückentext → KB erkennen    ║")
    print("╚══════════════════════════════════════╝")

    pool = list(KBS.keys())
    random.shuffle(pool)
    correct = 0
    total = 0

    for kid in pool:
        desc = KBS[kid]["desc"]
        # Blank out the first clause roughly (simplistic)
        parts = desc.split(",", 1)
        if len(parts) > 1:
            blanked = "______" + parts[1]
        else:
            blanked = "______" + desc[20:] if len(desc) > 20 else desc

        total += 1
        print(f"\n── {KBS[kid]['cat']} ──")
        print(f"📝 {blanked}")
        ans = input("KB? ").strip().upper()

        if ans.lower() == "q":
            break
        if ans == "?":
            print(f"  💡 {SCENE_WORDS.get(kid, '')}")
            ans = input("KB? ").strip().upper()
        if ans == kid:
            correct += 1
            print("  ✅")
        else:
            print(f"  ❌ SOLL: {kid}")
        print(f"  Score: {correct}/{total}")


def show_overview():
    """Print summary of all categories and clusters."""
    print("\n╔════════════════════════════════════════════════╗")
    print("║        A1 KB GRAPH — ÜBERSICHT                ║")
    print("╚════════════════════════════════════════════════╝")

    for cat in CATEGORIES:
        kbs = sorted(CAT_KB[cat], key=lambda x: int(x[1:]))
        print(f"\n📁 {cat} ({len(kbs)} KBs):")
        print(f"   {', '.join(kbs)}")

    print(f"\n{'─'*50}")
    print(f"\n🔗 CLUSTERS:")
    for clname, cdata in CLUSTERS.items():
        print(f"\n   {clname}:")
        print(f"   {', '.join(sorted(cdata['members']))}")
        print(f"   → {cdata['desc']}")
        if "bridges_to" in cdata:
            print(f"   🌉 Bridges to: {', '.join(sorted(cdata['bridges_to']))}")

    print(f"\n{'─'*50}")
    print(f"Total: {len(KBS)} KBs | {len(CATEGORIES)} Categories | {len(CLUSTERS)} Clusters")


# ═══════════════════════════════════════════════════════════════
#  MAIN MENU
# ═══════════════════════════════════════════════════════════════

def main():
    menu = {
        "1": ("KB → Beschreibung", drill_kb_to_desc),
        "2": ("Beschreibung → KB", drill_desc_to_kb),
        "3": ("Stichwort → KB", drill_keywords),
        "4": ("Cluster → KBs", drill_cluster),
        "5": ("Kategorie → Bereich", drill_category),
        "6": ("Lückentext → KB", drill_gap_fill),
        "0": ("Übersicht", show_overview),
    }

    print("╔══════════════════════════════════════╗")
    print("║    A1 KB-Graph Memory Drills        ║")
    print("║    176 Kann-Beschreibungen (CEFR)    ║")
    print("╚══════════════════════════════════════╝")

    while True:
        print("\n── DRILL-MODUS ──")
        for k, (label, _) in menu.items():
            print(f"  [{k}] {label}")
        print(f"  [q] Quit")

        choice = input("\nWahl? ").strip()
        if choice.lower() == "q":
            print("Tschüss!")
            break

        if choice in menu:
            menu[choice][1]()
        else:
            print("Ungültig.")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        arg = sys.argv[1]
        if arg == "0" or arg == "overview":
            show_overview()
        elif arg == "1" or arg == "kb2desc":
            drill_kb_to_desc()
        elif arg == "2" or arg == "desc2kb":
            drill_desc_to_kb()
        elif arg == "3" or arg == "keyword":
            drill_keywords()
        elif arg == "4" or arg == "cluster":
            drill_cluster()
        elif arg == "5" or arg == "category":
            drill_category()
        elif arg == "6" or arg == "gap":
            drill_gap_fill()
        else:
            print(f"Unknown mode: {arg}")
            print("Modes: 0/overview 1/kb2desc 2/desc2kb 3/keyword 4/cluster 5/category 6/gap")
    else:
        main()
