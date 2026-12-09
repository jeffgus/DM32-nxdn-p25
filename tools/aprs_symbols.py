#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Jeff Gustafson
"""The codeplug editor's APRS symbols: writes the picker's module and the symbol names.

Every symbol of the APRS tables (aprs.org symbols/symbolsX.txt, reserved codes and the TNC stream switches left out):
its group, an emoji when Unicode has a clear match (drawn by the computer's own fonts), else an icon drawn here, and
its name in English and Spanish (our own wording). The icons are original, MIT like this file.

    python3 tools/aprs_symbols.py JS_OUT STRINGS_OUT

JS_OUT is static/js/codeplug/aprssymbols.js of the editor (integration/cps/aprs-symbols.patch carries it), STRINGS_OUT
integration/cps/strings-aprs.json.
"""
import json, sys
from pathlib import Path

W = "#fff"
def txt(s, size=8, y=None, fill=W):
    y = y if y is not None else 12 + size * 0.36
    return f'<text x="12" y="{y:.1f}" font-size="{size}" font-weight="700" font-family="system-ui,sans-serif" text-anchor="middle" fill="{fill}">{s}</text>'
def st(d, w=1.6):
    return f'<path d="{d}" fill="none" stroke="{W}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>'
def fl(d, fill=W):
    return f'<path d="{d}" fill="{fill}"/>'
def circ(cx, cy, r, fill=None, w=1.6):
    return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill or "none"}"' + ("" if fill else f' stroke="{W}" stroke-width="{w}"') + "/>"
STAR = "M12 4.5l2.1 4.6 5 .5-3.8 3.4 1.1 4.9L12 15.4l-4.4 2.5 1.1-4.9L4.9 9.6l5-.5z"
def small_star(x, y, r=2.6, fill=W):
    import math
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append(f"{x + rr * math.cos(a):.2f} {y + rr * math.sin(a):.2f}")
    return f'<path d="M{"L".join(pts)}Z" fill="{fill}"/>'
CLOUD = "M7 15h10a3 3 0 0 0 .3-6A4.5 4.5 0 0 0 8.6 8 3.5 3.5 0 0 0 7 15z"

C = {"ham": "#5e35b1", "wx": "#00838f", "emer": "#c62828", "veh": "#1565c0", "place": "#2e7d32", "other": "#546e7a",
     "navy": "#1a3a6b", "brown": "#6d4c41", "orange": "#e65100", "olive": "#5d6b2f", "amber": "#ef8f00"}

# (code, group, emoji or None, icon (bg, inner) or None, en, es)
def I(bg, *parts):
    return (C.get(bg, bg), "".join(parts))

PRIMARY = [
 ("!", "emer", None, I("navy", fl("M12 4l6 2v5c0 4-2.7 7-6 9-3.3-2-6-5-6-9V6z"), small_star(12, 11.5, 3.2, C["navy"])), "Police station", "Estación de policía"),
 ("#", "ham", None, I("ham", st("M12 15V8"), st("M9 9.5a4.2 4.2 0 0 1 6 0M7 6.8a7 7 0 0 1 10 0", 1.4), txt("DIGI", 5.5, 20.5)), "Digipeater", "Digirrepetidor"),
 ("$", "place", "☎️", None, "Telephone", "Teléfono"),
 ("%", "ham", None, I("ham", txt("DX", 9, 12.5), txt("CLUSTER", 4.2, 18.5)), "DX cluster", "Clúster DX"),
 ("&", "ham", None, I("ham", txt("HF", 9, 12), st("M6 16.5h12M15.5 14.5l2.5 2-2.5 2M8.5 14.5l-2.5 2 2.5 2", 1.3)), "HF gateway", "Pasarela HF"),
 ("'", "veh", "🛩️", None, "Small aircraft", "Avioneta"),
 ("(", "ham", None, I("ham", f'<rect x="10.5" y="4" width="3" height="3" fill="{W}"/>', st("M5.5 4.5h4v2h-4zM14.5 4.5h4v2h-4z", 1.1), st("M12 7v2.5", 1.1), fl("M4 15l2-3.5h12l2 3.5v3H4z"), circ(7.5, 18.5, 1.6, C["ham"]), circ(7.5, 18.5, 1.1, W), circ(16.5, 18.5, 1.6, C["ham"]), circ(16.5, 18.5, 1.1, W), f'<rect x="7.5" y="12.3" width="9" height="2.2" fill="{C["ham"]}"/>'), "Mobile satellite station", "Estación satelital móvil"),
 (")", "place", "♿", None, "Wheelchair (accessible)", "Silla de ruedas (accesible)"),
 ("*", "veh", None, I("veh", fl("M5 14l3.5-4h4.5l2 2.5H19v2.5H5z"), st("M3.5 17.5h13.5c1.5 0 2.5-.8 2.5-2", 1.4), st("M10 10l1-2.5", 1.2)), "Snowmobile", "Moto de nieve"),
 ("+", "emer", None, I("emer", fl("M10 5h4v5h5v4h-5v5h-4v-5H5v-4h5z")), "Red Cross", "Cruz Roja"),
 (",", "place", None, I("olive", txt("BS", 9)), "Boy Scouts", "Boy Scouts"),
 ("-", "place", "🏠", None, "House", "Casa"),
 (".", "other", "❌", None, "X marker", "Marca X"),
 ("/", "other", "🔴", None, "Red dot", "Punto rojo"),
 ("0", "other", "⭕", None, "Circle (obsolete)", "Círculo (obsoleto)"),
 (":", "emer", "🔥", None, "Fire", "Fuego"),
 (";", "place", "⛺", None, "Campground (portable)", "Campamento (portátil)"),
 ("<", "veh", "🏍️", None, "Motorcycle", "Motocicleta"),
 ("=", "veh", "🚂", None, "Locomotive", "Locomotora"),
 (">", "veh", "🚗", None, "Car", "Coche"),
 ("?", "ham", None, I("other", st("M6.5 6h11v3.5h-11zM6.5 10.5h11V14h-11zM6.5 15h11v3.5h-11z", 1.3), circ(15.5, 7.75, .7, W), circ(15.5, 12.25, .7, W), circ(15.5, 16.75, .7, W)), "File server", "Servidor de archivos"),
 ("@", "wx", None, I("wx", '<path d="M12 4.5c-3.5 0-5.5 2-6 4.5 1.5-1.2 3-1.5 4.2-1.2M12 19.5c3.5 0 5.5-2 6-4.5-1.5 1.2-3 1.5-4.2 1.2M4.5 12c0 3.5 2 5.5 4.5 6-1.2-1.5-1.5-3-1.2-4.2M19.5 12c0-3.5-2-5.5-4.5-6 1.2 1.5 1.5 3 1.2 4.2" fill="none" stroke="#fff" stroke-width="1.5" stroke-linecap="round" stroke-dasharray="2.2 1.6"/>', circ(12, 12, 2.2, W)), "Hurricane track (predicted)", "Trayectoria de huracán (prevista)"),
 ("A", "emer", None, I("place", f'<rect x="5" y="8" width="14" height="10" rx="1.5" fill="{W}"/>', st("M9.5 8V6.5h5V8", 1.3), fl("M11 10h2v2h2v2h-2v2h-2v-2H9v-2h2z", C["place"])), "Aid station", "Puesto de primeros auxilios"),
 ("B", "ham", None, I("ham", txt("BBS", 7.5)), "BBS (bulletin board)", "BBS (tablón de mensajes)"),
 ("C", "veh", "🛶", None, "Canoe", "Canoa"),
 ("E", "other", "👁️", None, "Eyeball (event)", "Ojo (evento)"),
 ("F", "veh", "🚜", None, "Farm vehicle", "Vehículo agrícola"),
 ("G", "other", None, I("other", st("M5 5h14v14H5zM9.7 5v14M14.3 5v14M5 9.7h14M5 14.3h14", 1.1)), "Grid square", "Cuadrícula (locator)"),
 ("H", "place", "🏨", None, "Hotel", "Hotel"),
 ("I", "ham", None, I("ham", txt("TCP", 6.5, 10.5), txt("IP", 6.5, 17.5)), "TCP/IP station", "Estación TCP/IP"),
 ("K", "place", "🏫", None, "School", "Escuela"),
 ("L", "ham", "💻", None, "PC user", "Usuario de PC"),
 ("M", "ham", None, I("other", txt("MAC", 7)), "MacAPRS", "MacAPRS"),
 ("N", "ham", None, I("ham", st("M5 7.5h14v9H5zM5 7.5l7 5 7-5", 1.3), txt("NTS", 4.5, 21)), "NTS traffic station", "Estación de tráfico NTS"),
 ("O", "veh", "🎈", None, "Balloon", "Globo"),
 ("P", "emer", "🚓", None, "Police car", "Coche de policía"),
 ("R", "veh", None, I("veh", f'<rect x="3" y="7" width="13" height="9" rx="1" fill="{W}"/>', fl("M16 10h2.5l2.5 3v3h-5z"), f'<rect x="5" y="9" width="3" height="2.5" fill="{C["veh"]}"/><rect x="9.5" y="9" width="3" height="2.5" fill="{C["veh"]}"/>', circ(7, 17, 1.7, C["veh"]), circ(7, 17, 1.2, W), circ(17.5, 17, 1.7, C["veh"]), circ(17.5, 17, 1.2, W)), "RV (motorhome)", "Autocaravana"),
 ("S", "veh", None, I("navy", fl("M12 3c1.6 2.5 2 5.5 2 9l4.5 5v2H14l-1 2h-2l-1-2H5.5v-2L10 12c0-3.5.4-6.5 2-9z")), "Space shuttle", "Transbordador espacial"),
 ("T", "ham", None, I("ham", st("M5 6.5h14v9H5zM9 19h6M12 15.5V19", 1.3), txt("SSTV", 4.5, 12.6)), "SSTV (slow-scan TV)", "SSTV (TV de barrido lento)"),
 ("U", "veh", "🚌", None, "Bus", "Autobús"),
 ("V", "ham", None, I("ham", st("M5 6.5h14v9H5zM9 19h6M12 15.5V19", 1.3), txt("ATV", 5, 12.8)), "ATV (amateur TV)", "ATV (TV de aficionado)"),
 ("W", "wx", None, I("wx", txt("NWS", 7.5)), "National Weather Service site", "Oficina del servicio meteorológico"),
 ("X", "veh", "🚁", None, "Helicopter", "Helicóptero"),
 ("Y", "veh", "⛵", None, "Sailboat (yacht)", "Velero"),
 ("Z", "ham", None, I("other", txt("WIN", 7)), "WinAPRS", "WinAPRS"),
 ("[", "other", "🚶", None, "Person (jogger)", "Persona (a pie)"),
 ("\\", "ham", None, I("ham", st("M12 4l8.5 15h-17z", 1.4), txt("DF", 6.5, 16.5)), "DF station (triangle)", "Estación de radiogoniometría"),
 ("]", "place", "🏤", None, "Post office", "Oficina de correos"),
 ("^", "veh", "✈️", None, "Large aircraft", "Avión"),
 ("_", "wx", None, I("wx", st("M12 20V11M7 8.5h10", 1.4), circ(7, 8.5, 1.8, W), circ(17, 8.5, 1.8, W), st("M12 11V6", 1.4), circ(12, 5.5, 1.8, W)), "Weather station", "Estación meteorológica"),
 ("`", "ham", "📡", None, "Dish antenna", "Antena parabólica"),
 ("a", "emer", "🚑", None, "Ambulance", "Ambulancia"),
 ("b", "veh", "🚲", None, "Bicycle", "Bicicleta"),
 ("c", "emer", None, I("emer", txt("ICP", 8)), "Incident command post", "Puesto de mando de incidentes"),
 ("d", "emer", None, I("emer", st("M4.5 11L12 5.5l7.5 5.5V19h-15z", 1.4), st("M8.5 19v-5h7v5", 1.2), txt("FD", 4.5, 12.5)), "Fire station", "Estación de bomberos"),
 ("e", "other", "🐎", None, "Horse (equestrian)", "Caballo (ecuestre)"),
 ("f", "emer", "🚒", None, "Fire truck", "Camión de bomberos"),
 ("g", "veh", None, I("#0277bd", st("M2.5 11.5h19", 1.8), st("M12 7.5v10", 1.6), st("M9.5 17h5", 1.4)), "Glider", "Planeador"),
 ("h", "emer", "🏥", None, "Hospital", "Hospital"),
 ("i", "place", "🏝️", None, "Island (IOTA)", "Isla (IOTA)"),
 ("j", "veh", "🚙", None, "Jeep", "Todoterreno"),
 ("k", "veh", "🛻", None, "Pickup truck", "Camioneta"),
 ("l", "ham", "💻", None, "Laptop", "Portátil"),
 ("m", "ham", None, I("ham", st("M12 15V7", 1.4), st("M9 9a4.2 4.2 0 0 1 6 0", 1.3), txt("MIC-E", 4.6, 20.5)), "Mic-E repeater", "Repetidor Mic-E"),
 ("n", "ham", None, I("#37474f", circ(12, 12, 7, None, 1.4), circ(12, 12, 4, None, 1.4), circ(12, 12, 1.5, W)), "Node (bullseye)", "Nodo (diana)"),
 ("o", "emer", None, I("orange", txt("EOC", 8)), "Emergency operations center", "Centro de operaciones de emergencia"),
 ("p", "other", "🐕", None, "Rover (dog)", "Rover (perro)"),
 ("q", "other", None, I("other", st("M5 8h14v11H5zM9.7 8v11M14.3 8v11M5 11.7h14M5 15.3h14", 1.0), fl("M12 2.5l3 3.5H9z")), "Grid square (above 128 m)", "Cuadrícula (sobre 128 m)"),
 ("r", "ham", None, I("ham", st("M12 6.5L8.5 20M12 6.5L15.5 20M9.7 15.5h4.6M10.8 11h2.4", 1.3), st("M7.5 5.5a6 6 0 0 0 0 6M16.5 5.5a6 6 0 0 1 0 6", 1.2), circ(12, 6.5, 1.1, W)), "Repeater", "Repetidor"),
 ("s", "veh", "🚤", None, "Power boat", "Lancha"),
 ("t", "place", None, I("brown", f'<rect x="6" y="6" width="8" height="13" rx="1" fill="{W}"/>', f'<rect x="7.5" y="7.5" width="5" height="3.5" fill="{C["brown"]}"/>', st("M14 9h2.5v7.5a1.5 1.5 0 0 0 3 0V10l-2-2", 1.2), txt("T", 6, 16.5, C["brown"])), "Truck stop", "Área de servicio para camiones"),
 ("u", "veh", "🚛", None, "Semi truck (18-wheeler)", "Tráiler"),
 ("v", "veh", "🚐", None, "Van", "Furgoneta"),
 ("w", "place", "💧", None, "Water station", "Estación de agua"),
 ("x", "ham", None, I("other", txt("XAP", 7)), "xAPRS (Unix)", "xAPRS (Unix)"),
 ("y", "ham", None, I("ham", st("M4 10h16M12 10v10", 1.4), st("M6.5 6.5v7M10 7v6M13.5 7.5v5M17 8v4", 1.3)), "Yagi antenna at home", "Antena Yagi en casa"),
]

ALTERNATE = [
 ("!", "emer", "🚨", None, "Emergency", "Emergencia"),
 ("#", "ham", None, I("#2e7d32", fl(STAR)), "Digipeater (overlay star)", "Digirrepetidor (estrella con letra)"),
 ("$", "place", "🏦", None, "Bank or ATM", "Banco o cajero"),
 ("%", "place", None, I("amber", fl("M13.5 3.5L7 13h4.5L10 20.5 17 10.5h-4.5z")), "Power plant", "Central eléctrica"),
 ("&", "ham", None, I("ham", txt("GW", 9)), "Gateway", "Pasarela"),
 ("'", "emer", "💥", None, "Crash site", "Lugar de accidente"),
 ("(", "wx", "☁️", None, "Cloudy", "Nublado"),
 (")", "wx", None, I("orange", f'<ellipse cx="12" cy="12" rx="9" ry="4" fill="none" stroke="{W}" stroke-width="1.2" transform="rotate(-20 12 12)"/>', fl("M12 6.5c2.5 2.5 3.5 4.5 3.5 6.5a3.5 3.5 0 0 1-7 0c0-1.5.8-2.6 1.6-3.4.2 1.2.8 2 1.6 2.3-.6-1.8-.3-3.6.3-5.4z")), "Firenet (MEO, MODIS)", "Firenet (MEO, MODIS)"),
 ("+", "place", "⛪", None, "Church", "Iglesia"),
 (",", "place", None, I("place", txt("GS", 9)), "Girl Scouts", "Girl Scouts"),
 ("-", "place", "🏠", None, "House (HF)", "Casa (HF)"),
 (".", "other", "❓", None, "Ambiguous (question mark)", "Ambiguo (interrogación)"),
 ("/", "other", "📍", None, "Waypoint", "Punto de ruta"),
 ("0", "ham", "⭕", None, "Circle (IRLP, EchoLink, WIRES)", "Círculo (IRLP, EchoLink, WIRES)"),
 ("8", "ham", "📶", None, "Network node (802.11)", "Nodo de red (802.11)"),
 ("9", "place", "⛽", None, "Gas station", "Gasolinera"),
 (";", "place", "🏞️", None, "Park or picnic area", "Parque o merendero"),
 ("<", "wx", None, I("emer", st("M7 20V4.5", 1.6), fl("M7.8 5h10l-3 3.5 3 3.5h-10z")), "Advisory (one flag)", "Aviso (una bandera)"),
 (">", "veh", "🚗", None, "Car (overlay)", "Coche (con letra)"),
 ("?", "place", "ℹ️", None, "Information kiosk", "Punto de información"),
 ("@", "wx", "🌀", None, "Hurricane or tropical storm", "Huracán o tormenta tropical"),
 ("A", "other", None, I("other", f'<rect x="6" y="6" width="12" height="12" rx="1" fill="none" stroke="{W}" stroke-width="1.6"/>'), "Box (overlay: DTMF, RFID)", "Caja (con letra: DTMF, RFID)"),
 ("C", "emer", None, I("navy", fl("M1.5 8.5L8.5 1.5h3.5L1.5 12z", "#ff7043"), txt("CG", 8.5, 16)), "Coast Guard", "Guardia costera"),
 ("D", "place", None, I("brown", st("M8 4v16M16 4v16", 1.4), st("M6 7h12M6 11h12M6 15h12M6 19h12", 1.1)), "Depot", "Depósito o estación"),
 ("E", "wx", None, I("other", fl("M6 20V13h3.5v7z"), fl("M3.5 20h17v1h-17z"), circ(8.5, 10, 2.2, W), circ(11.5, 7.5, 2.6, W), circ(15.5, 5.5, 3, W)), "Smoke", "Humo"),
 ("H", "wx", "🌫️", None, "Haze", "Calima"),
 ("I", "wx", "🌦️", None, "Rain shower", "Chubasco"),
 ("K", "ham", None, I("#37474f", st("M9 5.5V2.5", 1.5), f'<rect x="7.5" y="5.5" width="9" height="15" rx="1.5" fill="{W}"/>', st("M9.5 8.5h5M9.5 10.5h5M9.5 12.5h5", .9).replace(W, "#37474f"), f'<rect x="9.5" y="15" width="5" height="3" fill="#37474f"/>'), "Handheld radio (Kenwood)", "Radio portátil (Kenwood)"),
 ("L", "place", None, I("navy", fl("M10.5 7h3l1.5 13h-6z"), fl("M10 6h4l-2-2.5z"), f'<rect x="10.3" y="11" width="3.4" height="1.6" fill="#e53935"/><rect x="10" y="15" width="4" height="1.6" fill="#e53935"/>', st("M15.5 6.5l4-1.5M15.5 8l4 1.5M8.5 6.5l-4-1.5M8.5 8l-4 1.5", 1.1)), "Lighthouse", "Faro"),
 ("M", "ham", None, I("olive", txt("MARS", 6.3)), "MARS (military auxiliary radio)", "MARS (radio auxiliar militar)"),
 ("N", "place", None, I("navy", fl("M10 6h4l1.5 10h-7z"), f'<rect x="8.7" y="9.5" width="6.6" height="2.2" fill="#e53935"/>', st("M11 6V3.5h2V6", 1.1), st("M4 18.5c1.5-1.2 3-1.2 4.5 0s3 1.2 4.5 0 3-1.2 4.5 0 2 1 2.5.5", 1.3)), "Navigation buoy", "Boya de navegación"),
 ("O", "veh", "🚀", None, "Rocket (overlay balloon)", "Cohete (globo con letra)"),
 ("P", "place", "🅿️", None, "Parking", "Aparcamiento"),
 ("Q", "wx", None, I("brown", st("M3 12h3l1.5-4 2 9 2.5-12 2.5 13 2-8 1.5 4H21", 1.4)), "Earthquake", "Terremoto"),
 ("R", "place", "🍴", None, "Restaurant", "Restaurante"),
 ("S", "ham", "🛰️", None, "Satellite (PACSAT)", "Satélite (PACSAT)"),
 ("T", "wx", "⛈️", None, "Thunderstorm", "Tormenta eléctrica"),
 ("U", "wx", "☀️", None, "Sunny", "Soleado"),
 ("V", "veh", None, I("navy", st("M8.5 6h7l3.5 6-3.5 6h-7L5 12z", 1.4), circ(12, 12, 1.5, W)), "VORTAC navigation aid", "Radiofaro VORTAC"),
 ("W", "wx", None, I("wx", txt("NWS", 7.5, 16.5), small_star(12, 7, 2.4)), "NWS site (overlay)", "Oficina meteorológica (con letra)"),
 ("X", "emer", "💊", None, "Pharmacy", "Farmacia"),
 ("Y", "ham", "📻", None, "Radio or device", "Radio o dispositivo"),
 ("[", "wx", None, I("wx", fl(CLOUD.replace("M7 15", "M7 13").replace("0 0 7 15z", "0 0 7 13z")), f'<rect x="9" y="13" width="6" height="5" fill="{W}"/>'), "Wall cloud", "Nube de pared"),
 ("\\", "other", None, I("other", circ(12, 12, 6, None, 1.4), st("M12 3.5v5M12 15.5v5M3.5 12h5M15.5 12h5", 1.4), circ(12, 12, 1.5, W)), "GPS (overlay)", "GPS (con letra)"),
 ("^", "veh", "✈️", None, "Aircraft (overlay)", "Aeronave (con letra)"),
 ("_", "wx", None, I("wx", txt("WX", 9, 15), small_star(17.5, 6.5, 2.4)), "Weather site (digipeater)", "Estación meteorológica (digirrepetidor)"),
 ("`", "wx", "🌧️", None, "Rain", "Lluvia"),
 ("a", "ham", None, I("emer", txt("ARES", 6.5)), "ARRL, ARES, Winlink, D-STAR", "ARRL, ARES, Winlink, D-STAR"),
 ("c", "emer", None, I("navy", circ(12, 12, 7.5, None, 1.4), fl("M12 6.5l5 8.7H7z")), "Civil defense (RACES, SATERN)", "Defensa civil (RACES, SATERN)"),
 ("d", "ham", None, I("ham", txt("DX", 9, 12.5), circ(12, 17.5, 1.2, W)), "DX spot", "Spot DX"),
 ("e", "wx", None, I("wx", fl(CLOUD.replace("M7 15", "M7 12").replace("0 0 7 15z", "0 0 7 12z")), circ(8.5, 16, 1.1, W), circ(12, 18, 1.1, W), circ(15.5, 16, 1.1, W), st("M10 15.5l-.8 1.6M14 17.5l-.8 1.6", 1.1)), "Sleet", "Aguanieve"),
 ("f", "wx", "🌪️", None, "Funnel cloud", "Nube embudo"),
 ("g", "wx", None, I("emer", st("M6 20.5V3.5", 1.6), fl("M6.8 4h9l-2.5 2.8 2.5 2.8h-9z"), fl("M6.8 11h9l-2.5 2.8 2.5 2.8h-9z")), "Gale (two flags)", "Temporal (dos banderas)"),
 ("h", "place", "🏪", None, "Store", "Tienda"),
 ("i", "place", None, I("other", txt("POI", 7.5)), "Point of interest", "Punto de interés"),
 ("j", "emer", "🚧", None, "Work zone", "Zona de obras"),
 ("k", "veh", "🚙", None, "Special vehicle (SUV, 4x4)", "Vehículo especial (SUV, 4x4)"),
 ("l", "other", None, I("other", f'<rect x="4" y="5" width="10" height="9" fill="none" stroke="{W}" stroke-width="1.3" stroke-dasharray="2 1.5"/>', circ(15, 15, 4.5, None, 1.3)), "Area (box, circle)", "Área (caja, círculo)"),
 ("m", "other", None, I("other", f'<rect x="3.5" y="7" width="17" height="9" rx="1" fill="{W}"/>', txt("123", 6.5, 13.8, C["other"]), st("M12 16v4", 1.4)), "Value sign", "Cartel de valor"),
 ("n", "other", None, I("other", st("M12 5l7.5 13h-15z", 1.6)), "Triangle (overlay)", "Triángulo (con letra)"),
 ("o", "other", "⚪", None, "Small circle", "Círculo pequeño"),
 ("r", "place", "🚻", None, "Restrooms", "Aseos"),
 ("s", "veh", "🚢", None, "Ship (overlay)", "Barco (con letra)"),
 ("t", "wx", "🌪️", None, "Tornado", "Tornado"),
 ("u", "veh", "🚚", None, "Truck (overlay)", "Camión (con letra)"),
 ("v", "veh", "🚐", None, "Van (overlay)", "Furgoneta (con letra)"),
 ("w", "wx", None, I("veh", st("M4 9c2-1.6 4-1.6 6 0s4 1.6 6 0 3-1 4-.5M4 13c2-1.6 4-1.6 6 0s4 1.6 6 0 3-1 4-.5M4 17c2-1.6 4-1.6 6 0s4 1.6 6 0 3-1 4-.5", 1.4)), "Flooding", "Inundación"),
 ("x", "emer", None, I("amber", f'<rect x="4" y="8" width="16" height="5" fill="{W}"/>', fl("M6 8h2.5l-2.5 5H3.5zM11 8h2.5l-2.5 5H8.5zM16 8h2.5l-2.5 5h-2.5z", "#c62828"), st("M7 13v7M17 13v7", 1.4)), "Wreck or obstruction", "Accidente u obstáculo"),
 ("y", "wx", None, I("wx", txt("SKY", 7, 11), txt("WARN", 4.8, 18)), "Skywarn", "Skywarn"),
 ("z", "place", None, I("place", st("M3.5 12L12 5l8.5 7", 1.6), circ(12, 11.5, 1.6, W), st("M12 13.5v3.5M9.5 15h5M12 17l-2 3M12 17l2 3", 1.3)), "Shelter", "Refugio"),
]

GROUPS = ["veh", "place", "emer", "wx", "ham", "other"]
GROUP_NAMES = {"veh": ("Vehicles", "Vehículos"), "place": ("Places", "Lugares"), "emer": ("Emergency and services", "Emergencias y servicios"),
               "wx": ("Weather", "Meteorología"), "ham": ("Radio and stations", "Radio y estaciones"), "other": ("Other", "Otros")}

def build(out_js, out_strings):
    rows, icons, en, es = [], {}, {}, {}
    for table, lst in (("/", PRIMARY), ("\\", ALTERNATE)):
        seen = set()
        for code, group, emoji, icon, name_en, name_es in lst:
            assert code not in seen, (table, code)
            seen.add(code)
            assert (emoji is None) != (icon is None), (table, code)
            sid = ("p" if table == "/" else "a") + format(ord(code), "02x")
            rows.append({"id": sid, "table": table, "code": code, "group": group, **({"emoji": emoji} if emoji else {})})
            if icon:
                bg, inner = icon
                icons[sid] = f'<rect x="1" y="1" width="22" height="22" rx="5" fill="{bg}"/>{inner}'
            en[f"editor.aprs.sym.{sid}"] = name_en
            es[f"editor.aprs.sym.{sid}"] = name_es
    for g, (e, s) in GROUP_NAMES.items():
        en[f"editor.aprs.group.{g}"] = e
        es[f"editor.aprs.group.{g}"] = s
    ui = {
        "editor.aprs.pick": ("Choose a symbol", "Elegir un símbolo"),
        "editor.aprs.search": ("Search symbols", "Buscar símbolos"),
        "editor.aprs.other": ("Other symbol ({table}{code})", "Otro símbolo ({table}{code})"),
        "editor.aprs.overlay": ("Overlay {c}", "Letra superpuesta {c}"),
        "editor.aprs.table_code": ("Table or overlay, code", "Tabla o letra superpuesta, código"),
        "editor.aprs.table_code.help": ("An alternate-table symbol (\\) can carry an overlay: put a digit or capital letter in place of the \\.",
                                        "Un símbolo de la tabla alternativa (\\) admite una letra superpuesta: pon un dígito o una mayúscula en lugar de \\."),
        "editor.aprs.none_found": ("No symbol matches", "Ningún símbolo coincide"),
    }
    for k, (e, s) in ui.items():
        en[k], es[k] = e, s
    js = ["// SPDX-License-Identifier: MIT",
          "// Copyright (c) 2026 Jeff Gustafson",
          "// The APRS symbols the editor offers by name (generated by DM32-nxdn-p25 tools/aprs_symbols.py; do not edit by hand).",
          "// The list follows the APRS symbol tables (aprs.org symbols/symbolsX.txt): reserved codes and the TNC stream",
          "// switches are left out. A symbol with a clear Unicode match shows its emoji (drawn by the computer's own fonts);",
          "// every other one has an icon drawn for this editor, MIT like the rest of this file. The names are",
          "// editor.aprs.sym.<id> strings: id is p (primary table /) or a (alternate table \\) and the code's ASCII in hex.",
          "",
          f"export const APRS_GROUPS = {json.dumps(GROUPS)};",
          "",
          "export const APRS_SYMBOLS = [",
          *[f"\t{json.dumps(r, ensure_ascii=False)}," for r in rows],
          "];",
          "",
          "const ICONS = {",
          *[f"\t{k}: {json.dumps(v)}," for k, v in icons.items()],
          "};",
          "",
          "const BY_KEY = new Map(APRS_SYMBOLS.map((s) => [s.table + s.code, s]));",
          "",
          "// An overlay: a digit or capital letter in the table position stands for the alternate table with that character",
          "export function isOverlay(table) {",
          "\treturn /^[0-9A-Z]$/.test(table);",
          "}",
          "",
          "// The symbol a table (or overlay) and code name, or null when the list has none",
          "export function findSymbol(table, code) {",
          "\treturn BY_KEY.get((isOverlay(table) ? \"\\\\\" : table) + code) ?? null;",
          "}",
          "",
          "// A symbol's picture as SVG markup (24 x 24), or null when it has an emoji instead",
          "export function symbolSvg(sym, size = 24) {",
          "\tconst inner = sym && ICONS[sym.id];",
          "\treturn inner ? `<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\" width=\"${size}\" height=\"${size}\" aria-hidden=\"true\">${inner}</svg>` : null;",
          "}",
          ""]
    Path(out_js).write_text("\n".join(js))
    Path(out_strings).write_text(json.dumps({"es": es, "en": en}, ensure_ascii=False, indent=2) + "\n")
    p = sum(1 for r in rows if r["table"] == "/"); a = len(rows) - p
    print(f"{len(rows)} symbols ({p} primary, {a} alternate), {len(icons)} drawn, {len(rows) - len(icons)} emoji")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    build(sys.argv[1], sys.argv[2])
