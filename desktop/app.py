import asyncio
import csv
import json
import os
import subprocess
import threading
import time
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox

import customtkinter as ctk
from bleak import BleakScanner
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
import matplotlib.dates as mdates
from matplotlib.ticker import FuncFormatter
from PIL import Image, ImageDraw
import pystray

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_JSON = os.path.join(APP_DIR, "pesajes.json")
DATA_CSV = os.path.join(APP_DIR, "pesajes.csv")

SEX_COEFFS = {
    "female": [-0.3332, 0.7509, 0.0196, 0.0072, 22.7193],
    "male":   [-0.3315, 0.6216, 0.0183, 0.0085, 22.5540],
}

DEFAULT_PROFILES = [
    {"id": "ian", "name": "Ian", "heightCm": 175, "age": 34, "sex": "male", "minKg": 83.0, "maxKg": 150.0},
    {"id": "novia", "name": "Novia", "heightCm": 165, "age": 30, "sex": "female", "minKg": 45.0, "maxKg": 82.0},
]

RISK_INFO = [
    {
        "key": "under",
        "label": "Bajo peso (IMC < 18.5)",
        "min_bmi": 0.0,
        "max_bmi": 18.5,
        "color": "#0284c7",
        "risks": [
            ("Pérdida de masa muscular:", "disminución progresiva de fuerza si se sostiene en el tiempo."),
            ("Déficits nutricionales:", "mayor riesgo de falta de hierro, vitamina D, B12 y fatiga crónica."),
            ("Menor densidad ósea:", "riesgo de osteopenia u osteoporosis a mediano y largo plazo."),
            ("Inmunidad reducida:", "menor respuesta defensiva y posibles alteraciones hormonales."),
        ],
    },
    {
        "key": "normal",
        "label": "Peso saludable (IMC 18.5 – 24.9)",
        "min_bmi": 18.5,
        "max_bmi": 25.0,
        "color": "#059669",
        "risks": [
            ("Riesgo cardiometabólico bajo:", "rango óptimo para la salud cardiovascular y metabólica."),
            ("Preservar masa muscular:", "enfocate en hidratación, proteína y evitar variaciones bruscas."),
            ("Controlar composición:", "incluso en IMC normal conviene vigilar % de grasa y músculo."),
        ],
    },
    {
        "key": "over",
        "label": "Sobrepeso (IMC 25.0 – 29.9)",
        "min_bmi": 25.0,
        "max_bmi": 30.0,
        "color": "#d97706",
        "risks": [
            ("Resistencia a la insulina:", "mantenerlo por meses o años eleva el riesgo de prediabetes."),
            ("Hipertensión y dislipidemia:", "mayor probabilidad de presión arterial y colesterol elevados."),
            ("Hígado graso metabólico:", "inicio de acumulación de grasa visceral."),
            ("Sobrecarga articular:", "desgaste sostenido en rodillas, tobillos y zona lumbar."),
        ],
    },
    {
        "key": "ob1",
        "label": "Obesidad Grado I (IMC 30.0 – 34.9)",
        "min_bmi": 30.0,
        "max_bmi": 35.0,
        "color": "#ea580c",
        "risks": [
            ("Diabetes tipo 2 e hipertensión:", "sostener este rango por años multiplica el riesgo metabólico."),
            ("Apnea del sueño y reflujo:", "mayor frecuencia de interrupciones del descanso y fatiga diurna."),
            ("Desgaste articular acelerado:", "mayor carga mecánica en caderas, rodillas y columna."),
            ("Inflamación crónica:", "estrés metabólico sostenido asociado a grasa visceral elevada."),
        ],
    },
    {
        "key": "ob2",
        "label": "Obesidad Grado II+ (IMC ≥ 35.0)",
        "min_bmi": 35.0,
        "max_bmi": 999.0,
        "color": "#dc2626",
        "risks": [
            ("Diabetes tipo 2 e hipertensión:", "riesgo muy elevado de resistencia severa a la insulina y presión alta."),
            ("Síndrome metabólico y riesgo cardiovascular:", "mayor probabilidad de eventos cardiovasculares si se sostiene en el tiempo."),
            ("Apnea severa e hígado graso:", "alta probabilidad de interrupciones del sueño y esteatosis hepática avanzada."),
            ("Estrés articular severo:", "limitación funcional progresiva; se recomienda seguimiento médico."),
        ],
    },
]

THEMES = {
    "light": {
        "bg_app": "#f1f5f9",
        "bg_card": "#ffffff",
        "bg_panel": "#ffffff",
        "bg_sub": "#f8fafc",
        "border": "#cbd5e1",
        "text": "#0f172a",
        "muted": "#475569",
        "grid": "#e2e8f0",
        "pill_bg": "#e2e8f0",
        "accent_text": "#1d4ed8",
        "btn_sec": "#e2e8f0",
        "btn_sec_hover": "#cbd5e1",
        "btn_sec_text": "#0f172a",
        "proj_bg": "#dcfce7",
        "proj_text": "#166534",
        "tree_bg": "#ffffff",
        "tree_head": "#f1f5f9",
        "tree_head_fg": "#1e3a8a",
        "tree_sel": "#bfdbfe",
        "status_bg": "#e0f2fe",
        "status_fg": "#0369a1",
    },
    "dark": {
        "bg_app": "#0b0f17",
        "bg_card": "#131a26",
        "bg_panel": "#0f172a",
        "bg_sub": "#0f172a",
        "border": "#263248",
        "text": "#e6edf7",
        "muted": "#8fa1bd",
        "grid": "#1e293b",
        "pill_bg": "#1e293b",
        "accent_text": "#93c5fd",
        "btn_sec": "#1e293b",
        "btn_sec_hover": "#334155",
        "btn_sec_text": "#e6edf7",
        "proj_bg": "#064e3b",
        "proj_text": "#a7f3d0",
        "tree_bg": "#0f172a",
        "tree_head": "#131a26",
        "tree_head_fg": "#93c5fd",
        "tree_sel": "#1e3a8a",
        "status_bg": "#131a26",
        "status_fg": "#93c5fd",
    },
}

current_theme = "light"

MESES_ES = [
    "", "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"
]


def pal():
    return THEMES[current_theme]


def fmt_num(val, decimals=1, signed=False):
    if val is None:
        return "--"
    fmt = f"{{:{'+' if signed else ''}.{decimals}f}}"
    return fmt.format(float(val)).replace(".", ",")


def format_fecha_es(iso_str, include_time=True):
    try:
        dt = datetime.fromisoformat(iso_str)
        base = f"{dt.day} de {MESES_ES[dt.month]} de {dt.year}"
        if include_time:
            return f"{base}, {dt.strftime('%H:%M')}"
        return base
    except Exception:
        return iso_str[:16].replace("T", " ")


scanning_lock = threading.Lock()
is_scanning = False
auto_listen_var = None
auto_listen_enabled = True
last_auto_sig = {"sig": "", "ts": 0.0}
tray_icon = None
main_win = None
status_var = None
ble_badge = None
theme_btn = None
status_pill_ref = None
status_lbl_ref = None
profile_var = None
profile_combo = None
chart_metric_seg = None
goals_zoom_slider = None
x_zoom_slider = None
show_all_goals_var = None
tree_widget = None
kpi_vars = {}
kpi_cards = []

mpl_fig = None
mpl_ax = None
mpl_canvas = None
mpl_hover_state = {"dates": [], "vals": [], "recs": [], "vline": None, "last_idx": -1, "base_xlim": None, "base_ylim": None}
mpl_pan_state = {"active": False, "x": None, "y": None, "xlim": None, "ylim": None, "last_draw": 0.0}
pinned_point_ids = set()
pinned_pool = []
tooltip_frame = None
tooltip_labels = []

body_label = None
body_card_ref = None
body_name_lbl = None
body_cat_lbl = None
body_sub_lbl = None
body_ctk_img = None
sel_mini_cards = []

risk_cards_frame = None
duration_canvas = None
goals_cards_frame = None
goals_summary_var = None
goals_bar_ref = None
goals_summary_lbl = None
dash_scroll_ref = None
tabview_ref = None
tab_dash_ref = None
chart_card_ref = None
dur_card_ref = None
hist_card_ref = None
sec_lbls = []
sec_btns = []


def load_data():
    if not os.path.exists(DATA_JSON):
        return {"profiles": list(DEFAULT_PROFILES), "activeProfileId": "ian", "records": []}

    with open(DATA_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)

    changed = False
    if "profiles" not in data or not data["profiles"]:
        old_p = data.get("profile", {})
        ian_p = dict(DEFAULT_PROFILES[0])
        if old_p:
            ian_p["heightCm"] = old_p.get("heightCm", 175)
            ian_p["age"] = old_p.get("age", 34)
            ian_p["sex"] = old_p.get("sex", "male")
        data["profiles"] = [ian_p, dict(DEFAULT_PROFILES[1])]
        data.setdefault("activeProfileId", "ian")
        changed = True

    for r in data.get("records", []):
        if "profileId" not in r or not r["profileId"]:
            r["profileId"] = "novia" if r.get("weightKg", 100) < 83.0 else "ian"
            changed = True

    if changed:
        save_data(data)
    return data


def save_data(data):
    with open(DATA_JSON, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    export_csv(data)


def export_csv(data):
    name_map = {p["id"]: p["name"] for p in data.get("profiles", [])}
    fields = [
        "timestamp", "profile", "weightKg", "impedance", "bmi",
        "bodyFatPct", "leanMassKg", "waterPct", "bmr", "source"
    ]
    with open(DATA_CSV, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for r in data.get("records", []):
            row = dict(r)
            row["profile"] = name_map.get(r.get("profileId"), r.get("profileId", ""))
            writer.writerow(row)


def compute_metrics(weight_kg, impedance, profile):
    h_cm = float(profile.get("heightCm", 175))
    age = int(profile.get("age", 34))
    sex = profile.get("sex", "male")

    h_m = h_cm / 100.0
    bmi = round(weight_kg / (h_m * h_m), 1)

    if sex == "female":
        bmr = 864.6 + weight_kg * 10.2036 - h_cm * 0.39336 - age * 6.204
    else:
        bmr = 877.8 + weight_kg * 14.916 - h_cm * 0.726 - age * 8.976
    bmr = round(max(500.0, min(5000.0, bmr)))

    if not impedance or impedance <= 100 or impedance >= 3000:
        return {"bmi": bmi, "bodyFatPct": None, "leanMassKg": None, "waterPct": None, "bmr": bmr}

    # Fórmula oficial de Xiaomi / Huami (Mi Body Composition Scale 2 / Zepp Life)
    lbm = (h_cm * 9.058 / 100.0) * (h_cm / 100.0) + weight_kg * 0.32 + 12.226 - impedance * 0.0068 - age * 0.0542
    const = (9.25 if age <= 49 else 7.25) if sex == "female" else 0.8

    coef = 1.0
    if sex == "male" and weight_kg < 61:
        coef = 0.98
    elif sex == "female" and weight_kg > 60:
        coef = 0.96
        if h_cm > 160:
            coef *= 1.03
    elif sex == "female" and weight_kg < 50:
        coef = 1.02
        if h_cm > 160:
            coef *= 1.03

    raw_fat = (1.0 - (((lbm - const) * coef) / weight_kg)) * 100.0
    body_fat = round(max(5.0, min(75.0, raw_fat)), 1)

    base_bone = 0.245691014 if sex == "female" else 0.18016894
    bone_mass = (base_bone - (lbm * 0.05158)) * -1.0
    bone_mass = bone_mass + 0.1 if bone_mass > 2.2 else bone_mass - 0.1
    bone_mass = max(0.5, min(8.0, bone_mass))

    muscle_mass = round(max(10.0, min(120.0, weight_kg - ((body_fat * 0.01) * weight_kg) - bone_mass)), 1)
    muscle_pct = round((muscle_mass / weight_kg) * 100.0, 1)

    raw_water = (100.0 - body_fat) * 0.7
    w_coef = 1.02 if raw_water <= 50.0 else 0.98
    water_pct = round(max(35.0, min(75.0, raw_water * w_coef)), 1)

    return {
        "bmi": bmi,
        "bodyFatPct": body_fat,
        "leanMassKg": muscle_mass,
        "musclePct": muscle_pct,
        "waterPct": water_pct,
        "bmr": bmr,
    }


def get_muscle_pct(rec):
    if rec.get("musclePct") is not None:
        return rec["musclePct"]
    if rec.get("leanMassKg") is not None and rec.get("weightKg"):
        return round((float(rec["leanMassKg"]) / float(rec["weightKg"])) * 100.0, 1)
    return None


def get_bmi_category(bmi):
    if bmi is None:
        return RISK_INFO[1]
    for cat in RISK_INFO:
        if cat["min_bmi"] <= bmi < cat["max_bmi"]:
            return cat
    return RISK_INFO[-1]


def detect_profile_for_weight(weight_kg, data):
    profiles = data.get("profiles", [])
    matches = [
        p for p in profiles
        if float(p.get("minKg", 0)) <= weight_kg <= float(p.get("maxKg", 300))
    ]
    if len(matches) == 1:
        return matches[0]
    active_id = data.get("activeProfileId", "ian")
    for p in profiles:
        if p["id"] == active_id:
            return p
    return profiles[0]


def parse_mi_scale_packet(data: bytes):
    if len(data) < 13:
        return None
    flags = data[1]
    is_stabilized = bool(flags & (1 << 5))
    weight_removed = bool(flags & (1 << 7))

    raw_imp = int.from_bytes(data[9:11], byteorder="little")
    impedance = None if (raw_imp <= 100 or raw_imp >= 3000) else raw_imp

    raw_weight = int.from_bytes(data[11:13], byteorder="little")
    weight_kg = round(raw_weight / 200.0, 2)
    return {
        "weightKg": weight_kg,
        "impedance": impedance,
        "isStabilized": is_stabilized,
        "weightRemoved": weight_removed,
    }


def save_ble_reading(reading):
    data = load_data()
    if data.get("records"):
        last = data["records"][0]
        try:
            age_sec = (datetime.now().astimezone() - datetime.fromisoformat(last["timestamp"])).total_seconds()
        except Exception:
            age_sec = 9999
        if (
            age_sec < 900
            and last.get("weightKg") == reading["weightKg"]
            and last.get("impedance") == reading["impedance"]
        ):
            set_ble_visual("idle" if auto_listen_enabled else "paused")
            return

    profile = detect_profile_for_weight(reading["weightKg"], data)
    metrics = compute_metrics(reading["weightKg"], reading["impedance"], profile)
    record = {
        "id": f"ble_{int(time.time())}",
        "profileId": profile["id"],
        "timestamp": datetime.now().astimezone().isoformat(),
        "weightKg": reading["weightKg"],
        "impedance": reading["impedance"],
        **metrics,
        "source": "ble_desktop",
    }
    data["records"].insert(0, record)
    save_data(data)

    fat_txt = f" | Grasa: {fmt_num(metrics['bodyFatPct'], 1)}%" if metrics["bodyFatPct"] else ""
    msg = f"[{profile['name']}] {fmt_num(reading['weightKg'], 2)} kg{fat_txt} | IMC: {fmt_num(metrics['bmi'], 1)}"
    set_status_ui(f"✓ Guardado {msg}")
    set_ble_visual("saved", f"✓ GUARDADO: {fmt_num(reading['weightKg'], 2)} kg")
    notify("Pesaje guardado", msg)
    if main_win:
        def _switch_and_refresh():
            if profile_var:
                profile_var.set(profile["name"])
            refresh_all_views()
        main_win.after(0, _switch_and_refresh)


def start_background_ble_listener():
    def bg_worker():
        pending = {"reading": None, "first_ts": 0.0}

        async def loop_async():
            def callback(device, adv):
                if not auto_listen_enabled:
                    return
                rssi = getattr(adv, "rssi", None)
                if rssi is not None and rssi <= -120:
                    return
                name = (device.name or "").upper()
                local_name = (getattr(adv, "local_name", None) or "").upper()
                service_data = adv.service_data or {}
                service_uuids = [u.lower() for u in (adv.service_uuids or [])]
                mfg_data = adv.manufacturer_data or {}

                has_scale_svc = any(("181b" in k.lower() or "181d" in k.lower() or "fe95" in k.lower()) for k in service_data)
                has_scale_uuid = any(("181b" in u or "181d" in u or "fe95" in u) for u in service_uuids)
                has_huami_mfg = (343 in mfg_data) or (911 in mfg_data)
                is_mi_name = any(tag in (name + " " + local_name) for tag in ("MIB", "MI ", "SCALE", "XMTZC"))

                if not (is_mi_name or has_scale_svc or has_scale_uuid or has_huami_mfg):
                    return

                try:
                    with open(os.path.join(APP_DIR, "ble_debug.log"), "a", encoding="utf-8") as lf:
                        svc_hex = {u: bytes(v).hex() for u, v in service_data.items()}
                        mfg_hex = {m: bytes(v).hex() for m, v in mfg_data.items()}
                        lf.write(f"{datetime.now().isoformat()} addr={device.address} rssi={rssi} name={name or local_name} uuids={service_uuids} svc={svc_hex} mfg={mfg_hex}\n")
                except Exception:
                    pass

                for uuid, payload in service_data.items():
                    if "181b" in uuid.lower() or "181d" in uuid.lower() or len(payload) >= 13:
                        raw_bytes = bytes(payload)
                        parsed = parse_mi_scale_packet(raw_bytes)
                        if not parsed or parsed["weightKg"] < 5.0:
                            continue

                        if not parsed["isStabilized"]:
                            set_ble_visual("receiving", f"⚡ RECIBIENDO: {parsed['weightKg']:.2f} kg")
                            set_status_ui(f"Recibiendo datos de balanza: {parsed['weightKg']:.2f} kg (estabilizando...)")
                            continue

                        now = time.time()
                        sig = f"{parsed['weightKg']:.2f}_{parsed['impedance']}"
                        if sig == last_auto_sig["sig"] and (now - last_auto_sig["ts"]) < 120.0:
                            continue

                        if parsed["impedance"] is not None:
                            last_auto_sig["sig"] = sig
                            last_auto_sig["ts"] = now
                            pending["reading"] = None
                            save_ble_reading(parsed)
                        else:
                            if last_auto_sig["sig"].startswith(f"{parsed['weightKg']:.2f}_") and (now - last_auto_sig["ts"]) < 120.0:
                                continue
                            set_ble_visual("receiving", f"⚡ CAPTURANDO: {fmt_num(parsed['weightKg'], 2)} kg")
                            if pending["reading"] is None or pending["reading"]["weightKg"] != parsed["weightKg"]:
                                pending["reading"] = parsed
                                pending["first_ts"] = now

            while True:
                try:
                    scanner = BleakScanner(detection_callback=callback)
                    async with scanner:
                        # Reiniciar el scanner cada ~12s para limpiar la caché BLE de Windows WinRT
                        for _ in range(24):
                            await asyncio.sleep(0.5)
                            if pending["reading"] is not None and (time.time() - pending["first_ts"]) >= 3.0:
                                r = pending["reading"]
                                pending["reading"] = None
                                sig = f"{r['weightKg']:.2f}_{r['impedance']}"
                                now = time.time()
                                if sig != last_auto_sig["sig"] or (now - last_auto_sig["ts"]) >= 120.0:
                                    last_auto_sig["sig"] = sig
                                    last_auto_sig["ts"] = now
                                    save_ble_reading(r)
                    await asyncio.sleep(0.2)
                except Exception as bg_exc:
                    try:
                        with open(os.path.join(APP_DIR, "ble_debug.log"), "a", encoding="utf-8") as lf:
                            lf.write(f"{datetime.now().isoformat()} BG_ERR: {type(bg_exc).__name__}: {bg_exc}\n")
                    except Exception:
                        pass
                    await asyncio.sleep(5.0)

        asyncio.run(loop_async())

    threading.Thread(target=bg_worker, daemon=True).start()


def make_icon_image(active=False):
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    bg = (245, 158, 11, 255) if active else (59, 130, 246, 255)
    d.rounded_rectangle([4, 4, 60, 60], radius=14, fill=bg)
    d.rounded_rectangle([14, 12, 50, 24], radius=4, fill=(15, 23, 42, 255))
    d.ellipse([16, 30, 26, 40], fill=(226, 232, 240, 255))
    d.ellipse([38, 30, 48, 40], fill=(226, 232, 240, 255))
    d.ellipse([16, 44, 26, 54], fill=(226, 232, 240, 255))
    d.ellipse([38, 44, 48, 54], fill=(226, 232, 240, 255))
    return img


def notify(title, msg):
    if tray_icon:
        try:
            tray_icon.notify(msg, title)
        except Exception:
            pass


def set_status_ui(text):
    if main_win and status_var:
        main_win.after(0, lambda: status_var.set(text))


ble_reset_after_id = None


def set_ble_visual(state, text=None):
    global ble_reset_after_id
    if not main_win:
        return
    p = pal()

    def _apply():
        global ble_reset_after_id
        if ble_reset_after_id:
            try:
                main_win.after_cancel(ble_reset_after_id)
            except Exception:
                pass
            ble_reset_after_id = None

        if ble_badge:
            if state == "receiving":
                ble_badge.configure(fg_color="#d97706", border_color="#f59e0b", text_color="#ffffff", text=text or "⚡ RECIBIENDO...")
            elif state == "saved":
                ble_badge.configure(fg_color="#059669", border_color="#10b981", text_color="#ffffff", text=text or "✓ GUARDADO")
            elif state == "paused":
                ble_badge.configure(fg_color=p["btn_sec"], border_color=p["border"], text_color=p["muted"], text=text or "○ BLE: Pausado")
            else:
                ble_badge.configure(fg_color=p["bg_card"], border_color="#3b82f6", text_color=p["text"], text=text or "● BLE: Escuchando")

        if state in ("receiving", "saved"):
            delay = 5000 if state == "receiving" else 6000
            ble_reset_after_id = main_win.after(delay, lambda: set_ble_visual("idle" if auto_listen_enabled else "paused"))

    main_win.after(0, _apply)


def get_selected_profile(data):
    profiles = data.get("profiles", [])
    if not profile_var:
        return profiles[0] if profiles else None
    name = profile_var.get()
    for p in profiles:
        if p["name"] == name:
            return p
    return profiles[0] if profiles else None


def refresh_profile_combo():
    if not (profile_combo and profile_var):
        return
    data = load_data()
    names = [p["name"] for p in data.get("profiles", [])]
    profile_combo.configure(values=names)
    if profile_var.get() not in names and names:
        active_id = data.get("activeProfileId", "ian")
        match = next((p["name"] for p in data.get("profiles", []) if p["id"] == active_id), names[0])
        profile_var.set(match)


def compute_composition_goals(vals, profile, metric):
    if not vals:
        return None
    sex = profile.get("sex", "male")
    current = vals[-1]
    start = vals[0]

    if metric == "Grasa (%)":
        h_low, h_high, ideal = (12.0, 20.0, 16.0) if sex == "male" else (20.0, 28.0, 24.0)
        want_lower = current > h_high
        want_higher = current < h_low
    else:  # Músculo (%)
        h_low, h_high, ideal = (68.0, 82.0, 74.0) if sex == "male" else (60.0, 75.0, 66.0)
        want_lower = False
        want_higher = current < ideal

    steps = []
    if want_lower:
        ref = max(start, current)
        total = ref - ideal
        n = max(3, min(5, round(total / 4.0)))
        drop = total / n
        found_active = False
        for i in range(1, n + 1):
            tv = ideal if i == n else round(ref - drop * i, 1)
            if current <= tv:
                st = "done"
            elif not found_active:
                st, found_active = "active", True
            else:
                st = "pending"
            steps.append({"title": "Meta final" if i == n else f"Paso {i}", "val": tv, "status": st})
    elif want_higher:
        ref = min(start, current)
        total = ideal - ref
        n = max(3, min(5, round(total / 2.5)))
        gain = total / n
        found_active = False
        for i in range(1, n + 1):
            tv = ideal if i == n else round(ref + gain * i, 1)
            if current >= tv:
                st = "done"
            elif not found_active:
                st, found_active = "active", True
            else:
                st = "pending"
            steps.append({"title": "Meta final" if i == n else f"Paso {i}", "val": tv, "status": st})
    else:
        steps.append({"title": "Óptimo", "val": ideal, "status": "done"})

    return {"healthy_low": h_low, "healthy_high": h_high, "steps": steps}


def draw_evolution_chart(recs, profile, preserve_zoom=False):
    if not (mpl_ax and mpl_canvas and mpl_fig):
        return
    prev_xlim = mpl_ax.get_xlim() if preserve_zoom else None
    prev_ylim = mpl_ax.get_ylim() if preserve_zoom else None
    p = pal()
    mpl_fig.set_facecolor(p["bg_panel"])
    mpl_ax.clear()
    mpl_ax.set_facecolor(p["bg_panel"])

    ordered = sorted(recs, key=lambda r: r["timestamp"])
    metric = chart_metric_seg.get() if chart_metric_seg else "Peso (kg)"

    dates = []
    vals = []
    valid_recs = []
    for r in ordered:
        if metric == "Peso (kg)":
            val = r.get("weightKg")
        elif metric == "IMC":
            val = r.get("bmi")
        elif metric == "Grasa (%)":
            val = r.get("bodyFatPct")
        else:
            val = get_muscle_pct(r)
        if val is not None:
            dates.append(datetime.fromisoformat(r["timestamp"]).replace(tzinfo=None))
            vals.append(float(val))
            valid_recs.append(r)

    mpl_hover_state["dates"] = dates
    mpl_hover_state["vals"] = vals
    mpl_hover_state["recs"] = valid_recs
    mpl_hover_state["last_idx"] = -1
    mpl_hover_state["vline"] = None
    if tooltip_frame:
        tooltip_frame.place_forget()

    if len(vals) < 2:
        mpl_ax.text(0.5, 0.5, "Necesitás al menos 2 registros con esta métrica.", ha="center", va="center", color=p["muted"], transform=mpl_ax.transAxes)
        mpl_canvas.draw_idle()
        return

    h_m = float(profile.get("heightCm", 175)) / 100.0
    if metric in ("Peso (kg)", "IMC"):
        healthy_low = round(18.5 * h_m * h_m, 1) if metric == "Peso (kg)" else 18.5
        healthy_high = round(24.9 * h_m * h_m, 1) if metric == "Peso (kg)" else 24.9
        plan = compute_auto_goals(recs, profile)
        goal_steps = [
            {"title": s["title"], "val": s["target_w"] if metric == "Peso (kg)" else s["target_bmi"], "status": s["status"]}
            for s in (plan["steps"] if plan else [])
        ]
    else:
        comp = compute_composition_goals(vals, profile, metric)
        healthy_low = comp["healthy_low"] if comp else None
        healthy_high = comp["healthy_high"] if comp else None
        goal_steps = comp["steps"] if comp else []

    lo_cands = [min(vals)]
    hi_cands = [max(vals)]
    if healthy_low is not None and min(vals) <= healthy_high + 10:
        lo_cands.append(healthy_low)
    if healthy_high is not None and max(vals) >= healthy_low - 10:
        hi_cands.append(healthy_high)
    if goal_steps:
        zoom_val = goals_zoom_slider.get() if goals_zoom_slider else 0.0
        show_all = show_all_goals_var.get() if show_all_goals_var else False
        all_gvs = [s["val"] for s in goal_steps]
        for s in goal_steps:
            gv = s["val"]
            if s["status"] in ("done", "active"):
                lo_cands.append(gv)
                hi_cands.append(gv)
        if show_all and all_gvs:
            lo_cands.extend(all_gvs)
            hi_cands.extend(all_gvs)
        elif zoom_val > 0.01 and all_gvs:
            cur_lo, cur_hi = min(lo_cands), max(hi_cands)
            full_lo, full_hi = min(cur_lo, min(all_gvs)), max(cur_hi, max(all_gvs))
            lo_cands.append(cur_lo - (cur_lo - full_lo) * zoom_val)
            hi_cands.append(cur_hi + (full_hi - cur_hi) * zoom_val)

    lo, hi = min(lo_cands), max(hi_cands)
    pad_y = max(1.0, (hi - lo) * 0.12)
    y_min, y_max = lo - pad_y, hi + pad_y
    mpl_ax.set_ylim(y_min, y_max)

    if healthy_low is not None and healthy_high is not None:
        mpl_ax.axhspan(healthy_low, healthy_high, color="#10b981", alpha=0.11, zorder=1)

    mpl_ax.plot(dates, vals, color="#2563eb", linewidth=2.4, zorder=3)
    mpl_ax.fill_between(dates, vals, y_min, color="#3b82f6", alpha=0.12, zorder=2)
    mpl_ax.scatter(dates[:-1], vals[:-1], color="#0ea5e9", s=28, zorder=4, edgecolors=p["bg_panel"], linewidths=0.8)
    mpl_ax.scatter([dates[-1]], [vals[-1]], color="#10b981", s=56, zorder=5, edgecolors=p["bg_panel"], linewidths=1.2)

    # Puntos fijados con clic (naranja + tarjeta completa multicolor)
    pin_dates, pin_vals, pin_items = [], [], []
    for dt_i, val_i, rec_i in zip(dates, vals, valid_recs):
        if rec_i["id"] in pinned_point_ids:
            pin_dates.append(dt_i)
            pin_vals.append(val_i)
            pin_items.append((dt_i, val_i, rec_i))
    if pin_dates:
        mpl_ax.scatter(pin_dates, pin_vals, color="#f97316", s=74, zorder=7, edgecolors="#ffffff", linewidths=1.3)
    mpl_hover_state["pinned_items"] = pin_items

    if goal_steps:
        unit = "kg" if metric == "Peso (kg)" else ("IMC" if metric == "IMC" else "%")
        for s in goal_steps:
            gv = s["val"]
            if not (y_min <= gv <= y_max):
                continue
            f_col = "#059669" if s["status"] == "done" else ("#d97706" if s["status"] == "active" else "#64748b")
            mpl_ax.axhline(gv, color=f_col, linestyle="--", linewidth=1.1, alpha=0.75, zorder=2)
            short_t = s["title"].split(" — ")[0]
            mpl_ax.text(
                0.99, gv, f"⚑ {short_t}: {fmt_num(gv, 1)} {unit}",
                transform=mpl_ax.get_yaxis_transform(),
                ha="right", va="bottom", color=f_col, fontsize=8, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.2", facecolor=p["bg_card"], edgecolor=f_col, alpha=0.92, linewidth=0.9),
            )

    mpl_ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: fmt_num(x, 1)))

    mpl_ax.grid(True, linestyle="--", color=p["grid"], alpha=0.8)
    mpl_ax.tick_params(colors=p["muted"], labelsize=8.5)
    for spine in ("top", "right"):
        mpl_ax.spines[spine].set_visible(False)
    for spine in ("bottom", "left"):
        mpl_ax.spines[spine].set_color(p["border"])

    mpl_ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m/%y"))
    mpl_fig.autofmt_xdate(rotation=0, ha="center")
    mpl_fig.tight_layout(pad=1.2)

    vline = mpl_ax.axvline(dates[0], color=p["muted"], linestyle=":", linewidth=1.2, visible=False, zorder=2)
    mpl_hover_state["vline"] = vline
    mpl_hover_state["base_xlim"] = mpl_ax.get_xlim()
    mpl_hover_state["base_ylim"] = mpl_ax.get_ylim()

    xz = x_zoom_slider.get() if x_zoom_slider else 0.0
    if preserve_zoom and prev_xlim and prev_ylim:
        mpl_ax.set_xlim(*prev_xlim)
        mpl_ax.set_ylim(*prev_ylim)
    elif xz > 0.02 and mpl_hover_state["base_xlim"]:
        bx0, bx1 = mpl_hover_state["base_xlim"]
        span_x = bx1 - bx0
        new_span = span_x * max(0.12, 1.0 - xz * 0.88)
        mpl_ax.set_xlim(bx1 - new_span, bx1)

    mpl_canvas.draw()
    render_pinned_cards()


def build_record_rows(rec):
    p = pal()
    ts = format_fecha_es(rec["timestamp"], include_time=True)
    mus_v = get_muscle_pct(rec)
    bmi_v = rec.get("bmi")
    bmi_col = get_bmi_category(bmi_v)["color"]

    fat_v = rec.get("bodyFatPct")
    fat_kg = round(rec["weightKg"] * (fat_v / 100.0), 1) if fat_v is not None else None
    fat_txt = f"Grasa: {fmt_num(fat_v, 1)}% ({fmt_num(fat_kg, 1)} kg)" if fat_v is not None else "Grasa: --"

    mus_kg = rec.get("leanMassKg")
    mus_txt = (
        f"Músculo: {fmt_num(mus_v, 1)}% ({fmt_num(mus_kg, 1)} kg)"
        if mus_v is not None and mus_kg is not None
        else (f"Músculo: {fmt_num(mus_v, 1)}%" if mus_v is not None else "Músculo: --")
    )
    return [
        (ts, p["text"]),
        (f"Peso: {fmt_num(rec['weightKg'], 2)} kg", "#0284c7" if current_theme == "light" else "#38bdf8"),
        (f"IMC: {fmt_num(bmi_v, 1) if bmi_v is not None else '--'}", bmi_col),
        (fat_txt, "#d97706" if current_theme == "light" else "#f59e0b"),
        (mus_txt, "#059669" if current_theme == "light" else "#10b981"),
    ]


def render_pinned_cards():
    for card, _lbls in pinned_pool:
        card.place_forget()

    items = mpl_hover_state.get("pinned_items") or []
    if not items or not mpl_canvas or not mpl_ax:
        return
    p = pal()
    widget = mpl_canvas.get_tk_widget()
    widget.update_idletasks()
    cw = widget.winfo_width()
    ch = widget.winfo_height()
    if cw < 50 or ch < 50:
        return

    x0, x1 = mpl_ax.get_xlim()
    y0, y1 = mpl_ax.get_ylim()
    pool_idx = 0
    for dt_i, val_i, rec_i in items:
        if pool_idx >= len(pinned_pool):
            break
        x_num = mdates.date2num(dt_i)
        if not (x0 <= x_num <= x1 and y0 <= val_i <= y1):
            continue
        disp = mpl_ax.transData.transform((x_num, val_i))
        px = int(disp[0])
        py = int(ch - disp[1])

        card, lbls = pinned_pool[pool_idx]
        pool_idx += 1
        card.configure(bg=p["bg_card"], highlightbackground="#f97316")
        for lbl, (txt, col) in zip(lbls, build_record_rows(rec_i)):
            lbl.configure(text=txt, fg=col, bg=p["bg_card"])

        tx = px - 215 if px > cw - 230 else px + 12
        ty = py - 125 if py > ch - 135 else py + 12
        card.place(x=max(6, tx), y=max(6, ty))
        card.lift()


def on_mpl_press(event):
    if event.inaxes != mpl_ax:
        return
    if getattr(event, "dblclick", False):
        pinned_point_ids.clear()
        redraw_chart_only()
        refresh_silhouette_latest()
        return
    if event.button == 3 and event.xdata is not None and mpl_hover_state["dates"]:
        dates_num = mdates.date2num(mpl_hover_state["dates"])
        idx = min(range(len(dates_num)), key=lambda i: abs(dates_num[i] - event.xdata))
        rec = mpl_hover_state["recs"][idx]
        data = load_data()
        profile = get_selected_profile(data)
        fecha_txt = format_fecha_es(rec["timestamp"], include_time=True)
        if profile:
            draw_body_silhouette([rec], profile, clicked_date=format_fecha_es(rec["timestamp"], include_time=False))

        menu = tk.Menu(main_win, tearoff=0, bg="#131a26", fg="#e6edf7", activebackground="#1e3a8a", activeforeground="#ffffff")
        menu.add_command(label=f"{fecha_txt}  •  {fmt_num(rec['weightKg'], 2)} kg", state="disabled")
        menu.add_separator()

        def delete_this():
            if not messagebox.askyesno("Eliminar registro", f"¿Eliminar el pesaje del {fecha_txt} ({fmt_num(rec['weightKg'], 2)} kg)?"):
                return
            d = load_data()
            d["records"] = [r for r in d["records"] if r["id"] != rec["id"]]
            save_data(d)
            refresh_all_views()

        menu.add_command(label="🗑 Eliminar registro", command=delete_this)

        other_profiles = [pr for pr in data.get("profiles", []) if not profile or pr["id"] != profile["id"]]
        if other_profiles:
            sub = tk.Menu(menu, tearoff=0, bg="#131a26", fg="#e6edf7", activebackground="#1e3a8a", activeforeground="#ffffff")
            for target_p in other_profiles:
                def move_to(tp=target_p):
                    d = load_data()
                    for r in d["records"]:
                        if r["id"] == rec["id"]:
                            r["profileId"] = tp["id"]
                            if r.get("impedance"):
                                r.update(compute_metrics(r["weightKg"], r["impedance"], tp))
                            else:
                                h_m = float(tp["heightCm"]) / 100.0
                                r["bmi"] = round(r["weightKg"] / (h_m * h_m), 1)
                    save_data(d)
                    refresh_all_views()
                sub.add_command(label=target_p["name"], command=move_to)
            menu.add_cascade(label="👤 Mover a perfil", menu=sub)

        try:
            menu.tk_popup(event.guiEvent.x_root, event.guiEvent.y_root)
        finally:
            menu.grab_release()
        return

    if event.button == 1 and event.xdata is not None and event.ydata is not None:
        mpl_pan_state["active"] = True
        mpl_pan_state["x"] = event.x
        mpl_pan_state["y"] = event.y
        mpl_pan_state["xlim"] = mpl_ax.get_xlim()
        mpl_pan_state["ylim"] = mpl_ax.get_ylim()
        mpl_pan_state["last_draw"] = 0.0
        if tooltip_frame:
            tooltip_frame.place_forget()
        mpl_canvas.get_tk_widget().configure(cursor="fleur")


def on_mpl_release(event):
    if mpl_pan_state["active"]:
        was_click = (
            event.x is not None and event.y is not None
            and abs(event.x - mpl_pan_state["x"]) < 5
            and abs(event.y - mpl_pan_state["y"]) < 5
        )
        mpl_pan_state["active"] = False
        mpl_canvas.get_tk_widget().configure(cursor="")
        mpl_canvas.draw_idle()

        if was_click and event.inaxes == mpl_ax and event.xdata is not None and mpl_hover_state["dates"]:
            dates_num = mdates.date2num(mpl_hover_state["dates"])
            idx = min(range(len(dates_num)), key=lambda i: abs(dates_num[i] - event.xdata))
            rec = mpl_hover_state["recs"][idx]
            if rec["id"] in pinned_point_ids:
                pinned_point_ids.remove(rec["id"])
            else:
                pinned_point_ids.add(rec["id"])
            data = load_data()
            profile = get_selected_profile(data)
            if profile:
                draw_body_silhouette([rec], profile, clicked_date=format_fecha_es(rec["timestamp"], include_time=False))
            redraw_chart_only(preserve_zoom=True)
        elif main_win:
            main_win.after(20, render_pinned_cards)


def refresh_silhouette_latest():
    data = load_data()
    profile = get_selected_profile(data)
    if not profile:
        return
    recs = [r for r in data.get("records", []) if r.get("profileId") == profile["id"]]
    recs.sort(key=lambda r: r["timestamp"], reverse=True)
    draw_body_silhouette(recs, profile)


def clamp_limits(x0, x1, y0, y1):
    bx = mpl_hover_state.get("base_xlim")
    by = mpl_hover_state.get("base_ylim")
    if bx:
        b_span = bx[1] - bx[0]
        cur_span = min(x1 - x0, b_span)
        x0 = max(bx[0], min(bx[1] - cur_span, x0))
        x1 = x0 + cur_span
    if by:
        by_span = (by[1] - by[0]) * 1.5
        cur_y = min(y1 - y0, by_span)
        y_mid = (y0 + y1) / 2
        y_center = max(by[0] - by_span * 0.2, min(by[1] + by_span * 0.2, y_mid))
        y0, y1 = y_center - cur_y / 2, y_center + cur_y / 2
    return (x0, x1), (y0, y1)


def on_mpl_inspect(event):
    if mpl_pan_state["active"] and event.x is not None and event.y is not None:
        now = time.monotonic()
        if now - mpl_pan_state["last_draw"] < 0.035:
            return
        mpl_pan_state["last_draw"] = now
        bbox = mpl_ax.get_window_extent()
        if bbox.width > 0 and bbox.height > 0:
            x0, x1 = mpl_pan_state["xlim"]
            y0, y1 = mpl_pan_state["ylim"]
            dx = (event.x - mpl_pan_state["x"]) * (x1 - x0) / bbox.width
            dy = (event.y - mpl_pan_state["y"]) * (y1 - y0) / bbox.height
            nx, ny = clamp_limits(x0 - dx, x1 - dx, y0 - dy, y1 - dy)
            mpl_ax.set_xlim(*nx)
            mpl_ax.set_ylim(*ny)
            mpl_canvas.draw_idle()
        return

    if event.inaxes != mpl_ax or not mpl_hover_state["dates"]:
        if tooltip_frame:
            tooltip_frame.place_forget()
        return
    if event.xdata is None:
        return
    p = pal()
    dates_num = mdates.date2num(mpl_hover_state["dates"])
    idx = min(range(len(dates_num)), key=lambda i: abs(dates_num[i] - event.xdata))

    rec = mpl_hover_state["recs"][idx]
    rows = build_record_rows(rec)

    if tooltip_frame and tooltip_labels:
        tooltip_frame.configure(bg=p["bg_card"], highlightbackground="#3b82f6")
        for lbl, (txt, col) in zip(tooltip_labels, rows):
            lbl.configure(text=txt, fg=col, bg=p["bg_card"])
        cw = mpl_canvas.get_tk_widget().winfo_width()
        ch = mpl_canvas.get_tk_widget().winfo_height()
        px = int(event.x)
        py = int(ch - event.y)
        tx = px - 225 if px > cw - 240 else px + 14
        ty = py - 125 if py > ch - 135 else py + 12
        tooltip_frame.place(x=max(6, tx), y=max(6, ty))
        tooltip_frame.lift()

    if mpl_hover_state["last_idx"] != idx:
        mpl_hover_state["last_idx"] = idx
        status_tip = "  |  ".join(txt for txt, _ in rows)
        set_status_ui(f"Registro seleccionado: {status_tip}")


def on_mpl_scroll(event):
    ctrl_held = (event.key and "control" in str(event.key).lower()) or bool(getattr(event.guiEvent, "state", 0) & 0x0004)
    if not ctrl_held:
        if dash_scroll_ref and hasattr(dash_scroll_ref, "_parent_canvas"):
            dash_scroll_ref._parent_canvas.yview_scroll(-3 if event.button == "up" else 3, "units")
        return

    if event.inaxes != mpl_ax or event.xdata is None or event.ydata is None:
        return
    scale = 0.82 if event.button == "up" else 1.22

    cur_xlim = mpl_ax.get_xlim()
    cur_ylim = mpl_ax.get_ylim()

    x_left = event.xdata - cur_xlim[0]
    x_right = cur_xlim[1] - event.xdata
    y_bot = event.ydata - cur_ylim[0]
    y_top = cur_ylim[1] - event.ydata

    nx, ny = clamp_limits(
        event.xdata - x_left * scale, event.xdata + x_right * scale,
        event.ydata - y_bot * scale, event.ydata + y_top * scale,
    )
    mpl_ax.set_xlim(*nx)
    mpl_ax.set_ylim(*ny)
    mpl_canvas.draw_idle()
    if main_win:
        main_win.after(20, render_pinned_cards)


def draw_body_silhouette(recs, profile, clicked_date=None):
    global body_ctk_img
    if not body_label:
        return
    p = pal()
    sex = profile.get("sex", "male")
    h_cm = float(profile.get("heightCm", 175))
    h_m = h_cm / 100.0
    latest = recs[0] if recs else None
    bmi = latest.get("bmi") if latest else None
    if bmi is None and latest:
        bmi = round(latest["weightKg"] / (h_m * h_m), 1)
    cat = get_bmi_category(bmi)
    color = cat["color"]

    prefix = "body_female" if sex == "female" else "body_male"
    if bmi is not None and bmi >= 35.0:
        suffix = "_obese"
    elif bmi is not None and bmi >= 30.0:
        suffix = "_ob1"
    elif bmi is not None and bmi >= 25.0:
        suffix = "_over"
    else:
        suffix = ""

    candidates = [
        f"{prefix}{suffix}.png",
        f"{prefix}_obese.png" if suffix == "_ob1" else f"{prefix}_over.png",
        f"{prefix}.png",
        "body_male.png",
    ]
    asset_path = ""
    for cand in candidates:
        cand_p = os.path.join(APP_DIR, "assets", cand)
        if os.path.exists(cand_p):
            asset_path = cand_p
            break

    if os.path.exists(asset_path):
        im = Image.open(asset_path).convert("RGBA").resize((152, 152), Image.Resampling.LANCZOS)
        mask = Image.new("L", (152, 152), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, 152, 152], radius=18, fill=255)
        im.putalpha(mask)

        body_ctk_img = ctk.CTkImage(light_image=im, dark_image=im, size=(152, 152))
        body_label.configure(image=body_ctk_img, text="")
        if body_card_ref:
            body_card_ref.configure(border_color=color, fg_color=p["bg_card"])
        sex_lbl = "♂" if sex == "male" else "♀"
        body_name_lbl.configure(text=f"{sex_lbl} {profile['name']}", text_color=p["text"])
        body_cat_lbl.configure(text=cat["label"].split(" (")[0], text_color=color)
        if latest:
            date_t = clicked_date or format_fecha_es(latest["timestamp"], include_time=True)
            body_sub_lbl.configure(text=date_t, text_color=p["muted"])
            fat_v = latest.get("bodyFatPct")
            fat_kg = round(latest["weightKg"] * (fat_v / 100.0), 1) if fat_v is not None else None
            fat_mini = f"{fmt_num(fat_v, 1)}% ({fmt_num(fat_kg, 1)} kg)" if fat_v is not None else "--"

            mus_v = get_muscle_pct(latest)
            mus_kg = latest.get("leanMassKg")
            mus_mini = (
                f"{fmt_num(mus_v, 1)}% ({fmt_num(mus_kg, 1)} kg)"
                if mus_v is not None and mus_kg is not None
                else (f"{fmt_num(mus_v, 1)}%" if mus_v is not None else "--")
            )
            vals_mini = [
                (f"{fmt_num(latest['weightKg'], 2)} kg", "#0284c7" if current_theme == "light" else "#38bdf8"),
                (f"{fmt_num(bmi, 1)}", color),
                (fat_mini, "#d97706" if current_theme == "light" else "#f59e0b"),
                (mus_mini, "#059669" if current_theme == "light" else "#10b981"),
            ]
            for (mc, ml_t, ml_v), (v_txt, v_col) in zip(sel_mini_cards, vals_mini):
                mc.configure(fg_color=p["bg_sub"], border_color=p["border"])
                ml_t.configure(text_color=p["muted"])
                ml_v.configure(text=v_txt, text_color=v_col)
        else:
            body_sub_lbl.configure(text="--", text_color=p["muted"])
            for mc, ml_t, ml_v in sel_mini_cards:
                mc.configure(fg_color=p["bg_sub"], border_color=p["border"])
                ml_t.configure(text_color=p["muted"])
                ml_v.configure(text="--", text_color=p["text"])


def analyze_risks_and_duration(recs, profile):
    if not recs:
        return None
    ordered = sorted(recs, key=lambda r: r["timestamp"])
    h_cm = float(profile.get("heightCm", 175))
    h_m = h_cm / 100.0

    days_by_cat = {cat["key"]: 0.0 for cat in RISK_INFO}
    for i in range(len(ordered)):
        r = ordered[i]
        bmi = r.get("bmi") or round(r["weightKg"] / (h_m * h_m), 1)
        cat = get_bmi_category(bmi)
        t1 = datetime.fromisoformat(r["timestamp"])
        t2 = datetime.fromisoformat(ordered[i + 1]["timestamp"]) if i < len(ordered) - 1 else datetime.now().astimezone()
        days_by_cat[cat["key"]] += max(0.0, (t2 - t1).total_seconds() / 86400.0)

    latest = ordered[-1]
    latest_bmi = latest.get("bmi") or round(latest["weightKg"] / (h_m * h_m), 1)
    current_cat = get_bmi_category(latest_bmi)
    streak_start = datetime.fromisoformat(latest["timestamp"])
    for r in reversed(ordered[:-1]):
        b = r.get("bmi") or round(r["weightKg"] / (h_m * h_m), 1)
        if get_bmi_category(b)["key"] == current_cat["key"]:
            streak_start = datetime.fromisoformat(r["timestamp"])
        else:
            break
    streak_days = max(1, int((datetime.now().astimezone() - streak_start).total_seconds() / 86400.0))

    t_last = datetime.fromisoformat(latest["timestamp"])
    recent = [r for r in ordered if (t_last - datetime.fromisoformat(r["timestamp"])).days <= 60]
    if len(recent) < 2:
        recent = ordered[-min(len(ordered), 5):]
    rate_week = 0.0
    if len(recent) >= 2:
        dt_days = max(1.0, (datetime.fromisoformat(recent[-1]["timestamp"]) - datetime.fromisoformat(recent[0]["timestamp"])).total_seconds() / 86400.0)
        rate_week = (recent[-1]["weightKg"] - recent[0]["weightKg"]) / (dt_days / 7.0)

    return {
        "current_cat": current_cat,
        "latest_weight": latest["weightKg"],
        "latest_bmi": latest_bmi,
        "streak_days": streak_days,
        "days_by_cat": days_by_cat,
        "rate_week": rate_week,
        "healthy_min_kg": round(18.5 * h_m * h_m, 1),
        "healthy_max_kg": round(24.9 * h_m * h_m, 1),
    }


def render_risks_tab(recs, profile):
    if not (duration_canvas and risk_cards_frame):
        return
    p = pal()
    duration_canvas.configure(bg=p["bg_panel"])
    analysis = analyze_risks_and_duration(recs, profile)
    duration_canvas.delete("all")
    for child in risk_cards_frame.winfo_children():
        child.destroy()

    if not analysis:
        ctk.CTkLabel(risk_cards_frame, text="Sin registros suficientes para analizar riesgos.", text_color=p["muted"]).pack(pady=16)
        return

    w = duration_canvas.winfo_width()
    h = duration_canvas.winfo_height()
    if w > 120 and h > 60:
        total_days = max(1.0, sum(analysis["days_by_cat"].values()))
        y = 16
        bar_h = 22
        for cat in RISK_INFO:
            days = analysis["days_by_cat"][cat["key"]]
            if days <= 0.1 and cat["key"] != analysis["current_cat"]["key"]:
                continue
            pct = days / total_days
            duration_canvas.create_text(12, y + bar_h / 2, text=cat["label"], anchor="w", fill=p["text"], font=("Segoe UI", 9, "bold"))
            bar_x = 205
            bar_w = max(6, int((w - bar_x - 95) * pct))
            duration_canvas.create_rectangle(bar_x, y, w - 95, y + bar_h, fill=p["bg_sub"], outline=p["border"])
            duration_canvas.create_rectangle(bar_x, y, bar_x + bar_w, y + bar_h, fill=cat["color"], outline="")
            duration_canvas.create_text(w - 12, y + bar_h / 2, text=f"{int(round(days))}d ({pct*100:.0f}%)", anchor="e", fill=p["muted"], font=("Segoe UI", 9, "bold"))
            y += 30

    cat = analysis["current_cat"]
    col = cat["color"]
    rate = analysis["rate_week"]
    if rate < -0.05:
        trend_txt, trend_col = f"▼ Bajando {fmt_num(abs(rate), 2)} kg/sem", "#059669"
    elif rate > 0.05:
        trend_txt, trend_col = f"▲ Subiendo {fmt_num(rate, 2)} kg/sem", "#d97706"
    else:
        trend_txt, trend_col = "● Estable", "#0284c7"

    # Card 1: Estado y Racha actual
    c1 = ctk.CTkFrame(risk_cards_frame, fg_color=p["bg_card"], corner_radius=10, border_width=1.5, border_color=col, height=1)
    c1.pack(fill="x", pady=(0, 8))
    c1_top = ctk.CTkFrame(c1, fg_color="transparent", height=1)
    c1_top.pack(fill="x", padx=12, pady=(10, 4))
    ctk.CTkLabel(c1_top, text=cat["label"], text_color=col, font=("Segoe UI", 14, "bold")).pack(side="left")
    pill = ctk.CTkFrame(c1_top, fg_color=p["pill_bg"], corner_radius=8, height=1)
    pill.pack(side="right")
    ctk.CTkLabel(pill, text=f"⏱ ~{analysis['streak_days']} días en este rango", text_color=p["text"], font=("Segoe UI", 11, "bold")).pack(padx=10, pady=3)

    c1_sub = ctk.CTkFrame(c1, fg_color="transparent", height=1)
    c1_sub.pack(fill="x", padx=12, pady=(0, 10))
    ctk.CTkLabel(c1_sub, text=f"Tendencia: {trend_txt}", text_color=trend_col, font=("Segoe UI", 12, "bold")).pack(side="left")
    ctk.CTkLabel(c1_sub, text=f"Zona saludable: {fmt_num(analysis['healthy_min_kg'], 1)}–{fmt_num(analysis['healthy_max_kg'], 1)} kg", text_color="#059669", font=("Segoe UI", 12, "bold")).pack(side="right")

    if analysis["latest_weight"] > analysis["healthy_max_kg"] and rate < -0.05:
        weeks = (analysis["latest_weight"] - analysis["healthy_max_kg"]) / abs(rate)
        proj = ctk.CTkFrame(risk_cards_frame, fg_color=p["proj_bg"], corner_radius=8, height=1)
        proj.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(proj, text=f"🎯 Proyección: ~{weeks:.0f} semanas para entrar en zona saludable ({fmt_num(analysis['healthy_max_kg'], 1)} kg)", text_color=p["proj_text"], font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=12, pady=7)

    # Card 2: Riesgos con palabra clave en negrita y color
    c2 = ctk.CTkFrame(risk_cards_frame, fg_color=p["bg_card"], corner_radius=10, border_width=1, border_color=p["border"], height=1)
    c2.pack(fill="x", pady=(0, 6))
    ctk.CTkLabel(c2, text="RIESGOS DE SOSTENER ESTE RANGO", text_color=p["accent_text"], font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=12, pady=(10, 6))

    for lead, desc in cat["risks"]:
        row = ctk.CTkFrame(c2, fg_color=p["bg_sub"], corner_radius=8, height=1)
        row.pack(fill="x", padx=10, pady=3)
        ctk.CTkLabel(row, text="▎", text_color=col, font=("Segoe UI", 14, "bold")).pack(side="left", padx=(8, 4), pady=6)

        txt_box = tk.Text(
            row, bg=p["bg_sub"], fg=p["text"], font=("Segoe UI", 10),
            wrap="word", height=2, borderwidth=0, highlightthickness=0, cursor="arrow"
        )
        txt_box.tag_configure("lead", foreground=col, font=("Segoe UI", 10, "bold"))
        txt_box.tag_configure("body", foreground=p["text"], font=("Segoe UI", 10))
        txt_box.insert("end", lead + " ", "lead")
        txt_box.insert("end", desc, "body")
        txt_box.configure(state="disabled")
        txt_box.pack(side="left", fill="x", expand=True, padx=(0, 10), pady=5)

    ctk.CTkLabel(c2, text="Orientación informativa OMS; no reemplaza evaluación médica.", text_color=p["muted"], font=("Segoe UI", 10)).pack(anchor="w", padx=12, pady=(6, 10))


def compute_auto_goals(recs, profile):
    if not recs:
        return None
    ordered = sorted(recs, key=lambda r: r["timestamp"])
    h_cm = float(profile.get("heightCm", 175))
    h_m = h_cm / 100.0
    sex = profile.get("sex", "male")

    current_w = ordered[-1]["weightKg"]
    start_w = ordered[0]["weightKg"]
    current_bmi = round(current_w / (h_m * h_m), 1)

    ideal_bmi = 22.5 if sex == "male" else 21.5
    ideal_w = round(ideal_bmi * h_m * h_m, 1)
    healthy_max_w = round(24.9 * h_m * h_m, 1)
    healthy_min_w = round(18.5 * h_m * h_m, 1)

    steps = []
    rate_kg_week = 0.5

    if current_w > healthy_max_w:
        ref_start = max(start_w, current_w)
        total_to_lose = ref_start - ideal_w
        n_steps = max(3, min(6, round(total_to_lose / 6.0)))
        step_drop = total_to_lose / n_steps

        prev_target = ref_start
        found_active = False
        for i in range(1, n_steps + 1):
            target_w = ideal_w if i == n_steps else round(ref_start - step_drop * i, 1)
            target_bmi = round(target_w / (h_m * h_m), 1)
            delta = round(prev_target - target_w, 1)
            weeks = max(1, round(delta / rate_kg_week))

            if current_w <= target_w:
                status, rem, step_pct = "done", 0.0, 1.0
            elif not found_active:
                status = "active"
                rem = round(current_w - target_w, 1)
                found_active = True
                step_pct = max(0.03, min(0.99, (prev_target - current_w) / max(0.1, prev_target - target_w)))
            else:
                status, rem, step_pct = "pending", round(current_w - target_w, 1), 0.0

            label = "Meta final (Peso ideal)" if i == n_steps else f"Paso {i}"
            if i < n_steps and prev_target > healthy_max_w >= target_w:
                label += " — Entrada a zona saludable"

            steps.append({
                "title": label,
                "target_w": target_w,
                "target_bmi": target_bmi,
                "delta_txt": f"-{delta:.1f} kg",
                "weeks": weeks,
                "status": status,
                "remaining": rem,
                "step_pct": step_pct,
            })
            prev_target = target_w

        progress_pct = max(0.0, min(100.0, ((ref_start - current_w) / max(0.1, ref_start - ideal_w)) * 100.0))
        mode = "loss"
    elif current_w < healthy_min_w:
        ref_start = min(start_w, current_w)
        ideal_w = round(20.0 * h_m * h_m, 1)
        total_gain = ideal_w - ref_start
        n_steps = max(2, min(4, round(total_gain / 3.0)))
        step_gain = total_gain / n_steps
        prev_target = ref_start
        found_active = False
        for i in range(1, n_steps + 1):
            target_w = ideal_w if i == n_steps else round(ref_start + step_gain * i, 1)
            target_bmi_s = round(target_w / (h_m * h_m), 1)
            delta = round(target_w - prev_target, 1)
            weeks = max(1, round(delta / 0.35))
            if current_w >= target_w:
                status, rem, step_pct = "done", 0.0, 1.0
            elif not found_active:
                status = "active"
                rem = round(target_w - current_w, 1)
                found_active = True
                step_pct = max(0.03, min(0.99, (current_w - prev_target) / max(0.1, target_w - prev_target)))
            else:
                status, rem, step_pct = "pending", round(target_w - current_w, 1), 0.0
            steps.append({
                "title": "Meta final (Peso saludable)" if i == n_steps else f"Paso {i}",
                "target_w": target_w,
                "target_bmi": target_bmi_s,
                "delta_txt": f"+{delta:.1f} kg",
                "weeks": weeks,
                "status": status,
                "remaining": rem,
                "step_pct": step_pct,
            })
            prev_target = target_w
        progress_pct = max(0.0, min(100.0, ((current_w - ref_start) / max(0.1, ideal_w - ref_start)) * 100.0))
        mode = "gain"
    else:
        progress_pct = 100.0
        mode = "maintain"
        steps = [
            {
                "title": "Mantener rango saludable",
                "target_w": current_w,
                "target_bmi": current_bmi,
                "delta_txt": f"{healthy_min_w}–{healthy_max_w} kg",
                "weeks": 4,
                "status": "active",
                "remaining": 0.0,
                "step_pct": 1.0,
            },
            {
                "title": "Peso óptimo de referencia",
                "target_w": ideal_w,
                "target_bmi": ideal_bmi,
                "delta_txt": f"{ideal_w - current_w:+.1f} kg",
                "weeks": max(1, round(abs(ideal_w - current_w) / 0.3)),
                "status": "done" if abs(ideal_w - current_w) <= 1.5 else "pending",
                "remaining": round(abs(ideal_w - current_w), 1),
                "step_pct": 1.0 if abs(ideal_w - current_w) <= 1.5 else 0.5,
            },
        ]

    return {
        "mode": mode,
        "current_w": current_w,
        "current_bmi": current_bmi,
        "ideal_w": ideal_w,
        "healthy_min_w": healthy_min_w,
        "healthy_max_w": healthy_max_w,
        "progress_pct": progress_pct,
        "steps": steps,
    }


def render_goals_tab(recs, profile):
    if not (goals_cards_frame and goals_summary_var):
        return
    p = pal()
    for child in goals_cards_frame.winfo_children():
        child.destroy()

    plan = compute_auto_goals(recs, profile)
    if not plan:
        goals_summary_var.set("Sin registros para calcular objetivos.")
        return

    diff_ideal = plan["current_w"] - plan["ideal_w"]
    if plan["mode"] == "loss":
        goals_summary_var.set(
            f"Actual: {fmt_num(plan['current_w'], 2)} kg  •  Ideal ({fmt_num(profile['heightCm'], 0)} cm): {fmt_num(plan['ideal_w'], 1)} kg  •  "
            f"Faltan {fmt_num(diff_ideal, 1)} kg  •  Progreso: {plan['progress_pct']:.0f}%"
        )
    elif plan["mode"] == "gain":
        goals_summary_var.set(
            f"Actual: {fmt_num(plan['current_w'], 2)} kg  •  Ideal: {fmt_num(plan['ideal_w'], 1)} kg  •  Progreso: {plan['progress_pct']:.0f}%"
        )
    else:
        goals_summary_var.set(
            f"¡En zona saludable! ({fmt_num(plan['healthy_min_w'], 1)}–{fmt_num(plan['healthy_max_w'], 1)} kg)  •  Actual: {fmt_num(plan['current_w'], 2)} kg"
        )

    prog_card = ctk.CTkFrame(goals_cards_frame, fg_color=p["bg_card"], corner_radius=10, border_width=1, border_color=p["border"], height=1)
    prog_card.pack(fill="x", pady=(0, 8))
    prog_top = ctk.CTkFrame(prog_card, fg_color="transparent", height=1)
    prog_top.pack(fill="x", padx=12, pady=(8, 4))
    ctk.CTkLabel(prog_top, text=f"Progreso hacia peso ideal ({fmt_num(plan['ideal_w'], 1)} kg)", text_color=p["muted"], font=("Segoe UI", 12, "bold")).pack(side="left")
    ctk.CTkLabel(prog_top, text=f"{plan['progress_pct']:.0f}%", text_color="#059669", font=("Segoe UI", 12, "bold")).pack(side="right")
    pbar = ctk.CTkProgressBar(prog_card, height=10, progress_color="#10b981", fg_color=p["bg_sub"])
    pbar.set(max(0.02, plan["progress_pct"] / 100.0))
    pbar.pack(fill="x", padx=12, pady=(0, 10))

    for s in plan["steps"]:
        if s["status"] == "done":
            border, badge_bg, badge_fg, badge_txt = "#10b981", "#dcfce7" if current_theme == "light" else "#064e3b", "#166534" if current_theme == "light" else "#a7f3d0", "COMPLETADO ✓"
        elif s["status"] == "active":
            border, badge_bg, badge_fg, badge_txt = "#3b82f6", "#dbeafe" if current_theme == "light" else "#1e3a8a", "#1e40af" if current_theme == "light" else "#e6edf7", f"EN CURSO (faltan {s['remaining']:.1f} kg)"
        else:
            border, badge_bg, badge_fg, badge_txt = p["border"], p["pill_bg"], p["muted"], f"PENDIENTE (~{s['weeks']} sem)"

        card = ctk.CTkFrame(goals_cards_frame, fg_color=p["bg_card"], corner_radius=10, border_width=1.5, border_color=border, height=1)
        card.pack(fill="x", pady=4)

        top_row = ctk.CTkFrame(card, fg_color="transparent", height=1)
        top_row.pack(fill="x", padx=12, pady=(8, 2))
        ctk.CTkLabel(top_row, text=s["title"], text_color=p["text"], font=("Segoe UI", 13, "bold")).pack(side="left")
        badge = ctk.CTkFrame(top_row, fg_color=badge_bg, corner_radius=6, height=1)
        badge.pack(side="right")
        ctk.CTkLabel(badge, text=badge_txt, text_color=badge_fg, font=("Segoe UI", 10, "bold")).pack(padx=8, pady=2)

        sub = f"Meta: {fmt_num(s['target_w'], 1)} kg (IMC {fmt_num(s['target_bmi'], 1)})  •  Etapa: {s['delta_txt'].replace('.', ',')}  •  ~{s['weeks']} sem"
        ctk.CTkLabel(card, text=sub, text_color=p["muted"], font=("Segoe UI", 11), anchor="w").pack(fill="x", padx=12, pady=(0, 4))

        sp_row = ctk.CTkFrame(card, fg_color="transparent", height=1)
        sp_row.pack(fill="x", padx=12, pady=(0, 8))
        sp_col = "#10b981" if s["status"] == "done" else ("#3b82f6" if s["status"] == "active" else "#94a3b8")
        sp_bar = ctk.CTkProgressBar(sp_row, height=7, progress_color=sp_col, fg_color=p["bg_sub"])
        sp_bar.set(max(0.01, s.get("step_pct", 0.0)))
        sp_bar.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ctk.CTkLabel(sp_row, text=f"{int(round(s.get('step_pct', 0.0) * 100))}%", text_color=sp_col, font=("Segoe UI", 10, "bold"), width=34).pack(side="right")


def redraw_chart_only(preserve_zoom=False):
    if not main_win:
        return
    data = load_data()
    profile = get_selected_profile(data)
    if not profile:
        return
    recs = [r for r in data.get("records", []) if r.get("profileId") == profile["id"]]
    recs.sort(key=lambda r: r["timestamp"], reverse=True)
    draw_evolution_chart(recs, profile, preserve_zoom=preserve_zoom)


def refresh_all_views():
    if not main_win:
        return
    data = load_data()
    profile = get_selected_profile(data)
    if not profile:
        return

    recs = [r for r in data.get("records", []) if r.get("profileId") == profile["id"]]
    recs.sort(key=lambda r: r["timestamp"], reverse=True)

    if recs:
        latest = recs[0]
        prev = recs[1] if len(recs) > 1 else None
        first = recs[-1]
        delta_prev = f"{fmt_num(latest['weightKg'] - prev['weightKg'], 2, signed=True)} kg vs ant." if prev else "Primer registro"
        delta_total = f"{fmt_num(latest['weightKg'] - first['weightKg'], 2, signed=True)} kg total" if len(recs) > 1 else ""
        cat = get_bmi_category(latest.get("bmi"))

        kpi_vars["weight"].set(f"{fmt_num(latest['weightKg'], 2)} kg")
        kpi_vars["weight_sub"].set(f"{delta_prev}  |  {delta_total}".strip(" |"))
        kpi_vars["bmi"].set(f"{fmt_num(latest.get('bmi'), 1)}")
        kpi_vars["bmi_sub"].set(cat["label"].split(" (")[0])
        fat_v = latest.get("bodyFatPct")
        fat_kg = round(latest["weightKg"] * (fat_v / 100.0), 1) if fat_v is not None else None
        kpi_vars["fat"].set(f"{fmt_num(fat_v, 1)}%" if fat_v is not None else "--")
        kpi_vars["fat_sub"].set(f"Masa: {fmt_num(fat_kg, 1)} kg" if fat_kg is not None else f"IMC: {fmt_num(latest.get('bmi'), 1)}")
        mus_p = get_muscle_pct(latest)
        kpi_vars["muscle"].set(f"{fmt_num(mus_p, 1)}%" if mus_p is not None else "--")
        kpi_vars["muscle_sub"].set(f"Masa: {fmt_num(latest.get('leanMassKg'), 1)} kg")
        kpi_vars["water"].set(f"{fmt_num(latest['waterPct'], 1)}%" if latest.get("waterPct") is not None else "--")
        kpi_vars["water_sub"].set(f"BMR: {latest.get('bmr', '--')} kcal")
    else:
        for k in kpi_vars:
            kpi_vars[k].set("--")

    if tree_widget and tree_widget.winfo_exists():
        for item in tree_widget.get_children():
            tree_widget.delete(item)
        for r in recs:
            mus_p = get_muscle_pct(r)
            tree_widget.insert("", "end", iid=r["id"], values=(
                format_fecha_es(r["timestamp"], include_time=True),
                profile["name"],
                fmt_num(r["weightKg"], 2),
                r.get("impedance") or "--",
                fmt_num(r.get("bmi"), 1),
                f"{fmt_num(r['bodyFatPct'], 1)}%" if r.get("bodyFatPct") is not None else "--",
                f"{fmt_num(mus_p, 1)}%" if mus_p is not None else "--",
                fmt_num(r.get("leanMassKg"), 1),
                f"{fmt_num(r['waterPct'], 1)}%" if r.get("waterPct") is not None else "--",
                r.get("bmr") or "--",
            ))

    draw_evolution_chart(recs, profile)
    draw_body_silhouette(recs, profile)
    render_risks_tab(recs, profile)
    render_goals_tab(recs, profile)


def set_tray_active(active):
    if tray_icon:
        tray_icon.icon = make_icon_image(active=active)
        tray_icon.title = "Mi Scale 2 — Escuchando BLE..." if active else "Mi Scale 2 — Listo"


async def scan_once_async(timeout_sec=45):
    found_event = asyncio.Event()
    best_reading = {"data": None}

    def callback(device, adv):
        rssi = getattr(adv, "rssi", None)
        if rssi is not None and rssi <= -120:
            return
        name = (device.name or "").upper()
        service_data = adv.service_data or {}
        has_181b = any("181b" in k.lower() for k in service_data)
        if name not in ("MIBFS", "MIBCS") and not has_181b:
            return
        for uuid, payload in service_data.items():
            if "181b" in uuid.lower() or len(payload) >= 13:
                parsed = parse_mi_scale_packet(bytes(payload))
                if not parsed or not parsed["isStabilized"] or parsed["weightRemoved"]:
                    continue
                best_reading["data"] = parsed
                if parsed["impedance"] is not None:
                    found_event.set()

    scanner = BleakScanner(detection_callback=callback)
    async with scanner:
        try:
            await asyncio.wait_for(found_event.wait(), timeout=timeout_sec)
        except asyncio.TimeoutError:
            pass
    return best_reading["data"]


def trigger_weigh_in():
    global is_scanning
    with scanning_lock:
        if is_scanning:
            notify("Mi Scale 2", "Ya estoy escuchando la balanza. Subite descalzo.")
            return
        is_scanning = True

    def worker():
        global is_scanning
        set_tray_active(True)
        set_ble_visual("receiving", "⚡ CAPTURANDO BLE...")
        set_status_ui("Escuchando BLE (45s)... Subite descalzo a la balanza.")
        notify("Mi Scale 2", "Escuchando BLE (45s)... Subite descalzo a la balanza.")
        try:
            reading = asyncio.run(scan_once_async(45))
            if reading:
                save_ble_reading(reading)
            else:
                set_ble_visual("idle" if auto_listen_enabled else "paused")
                set_status_ui("Tiempo agotado sin detectar pesaje estabilizado.")
                notify("Mi Scale 2", "No se detectó ningún pesaje estabilizado en 45 segundos.")
        except Exception as exc:
            set_ble_visual("idle" if auto_listen_enabled else "paused")
            set_status_ui(f"Error BLE: {exc}")
            notify("Error BLE", str(exc))
        finally:
            with scanning_lock:
                is_scanning = False
            set_tray_active(False)

    threading.Thread(target=worker, daemon=True).start()


def build_ai_summary():
    data = load_data()
    p = get_selected_profile(data)
    recs = [r for r in data.get("records", []) if r.get("profileId") == p["id"]]
    recs.sort(key=lambda r: r["timestamp"], reverse=True)

    header = (
        f"Analizá la evolución de composición corporal de {p['name']} "
        f"({'Masculino' if p.get('sex') == 'male' else 'Femenino'}, {p.get('age')} años, {p.get('heightCm')} cm)."
    )
    lines = [header, "", f"Registros ({len(recs)}, más reciente primero):"]
    for r in recs:
        ts = r["timestamp"][:16].replace("T", " ")
        mus_p = get_muscle_pct(r)
        lines.append(
            f"- {ts} | Peso: {r['weightKg']} kg | IMC: {r.get('bmi', 'N/A')} | "
            f"Grasa: {r.get('bodyFatPct', 'N/A')}% | Músculo: {mus_p if mus_p is not None else 'N/A'}% ({r.get('leanMassKg', 'N/A')} kg) | "
            f"Agua: {r.get('waterPct', 'N/A')}% | Impedancia: {r.get('impedance', 'N/A')} Ω"
        )
    return "\n".join(lines)


def copy_for_ai():
    text = build_ai_summary()
    if main_win:
        def do_copy():
            main_win.clipboard_clear()
            main_win.clipboard_append(text)
            main_win.update()
            set_status_ui("Resumen del perfil seleccionado copiado al portapapeles para IA.")
        main_win.after(0, do_copy)
    notify("Copiado para IA", "Resumen copiado al portapapeles.")


def copy_for_whatsapp():
    data = load_data()
    p = get_selected_profile(data)
    recs = [r for r in data.get("records", []) if r.get("profileId") == p["id"]]
    recs.sort(key=lambda r: r["timestamp"], reverse=True)
    if not recs:
        notify("WhatsApp", "No hay registros para copiar.")
        return

    latest = recs[0]
    prev = recs[1] if len(recs) > 1 else None
    delta_txt = f" ({fmt_num(latest['weightKg'] - prev['weightKg'], 2, signed=True)} kg vs anterior)" if prev else ""
    cat = get_bmi_category(latest.get("bmi"))
    fecha_txt = format_fecha_es(latest["timestamp"], include_time=True)

    lines = [
        f"⚖️ *Pesaje — {p['name']}*",
        f"📅 {fecha_txt}",
        "",
        f"• *Peso:* {fmt_num(latest['weightKg'], 2)} kg{delta_txt}",
        f"• *IMC:* {fmt_num(latest.get('bmi'), 1)} ({cat['label'].split(' (')[0]})",
    ]
    fat_v = latest.get("bodyFatPct")
    if fat_v is not None:
        fat_kg = round(latest["weightKg"] * (fat_v / 100.0), 1)
        lines.append(f"• *Grasa:* {fmt_num(fat_v, 1)}% ({fmt_num(fat_kg, 1)} kg)")
    mus_v = get_muscle_pct(latest)
    mus_kg = latest.get("leanMassKg")
    if mus_v is not None:
        m_extra = f" ({fmt_num(mus_kg, 1)} kg)" if mus_kg is not None else ""
        lines.append(f"• *Músculo:* {fmt_num(mus_v, 1)}%{m_extra}")
    if latest.get("waterPct") is not None:
        lines.append(f"• *Agua:* {fmt_num(latest['waterPct'], 1)}%")
    if latest.get("bmr") is not None:
        lines.append(f"• *Metabolismo basal:* {latest['bmr']} kcal")

    text = "\n".join(lines)
    if main_win:
        def do_copy():
            main_win.clipboard_clear()
            main_win.clipboard_append(text)
            main_win.update()
        main_win.after(0, do_copy)
    notify("Copiado para WhatsApp", "Último pesaje listo para pegar en WhatsApp.")


def open_data_folder():
    subprocess.Popen(["explorer", APP_DIR])


def open_profiles_dialog():
    p = pal()
    data = load_data()
    win = ctk.CTkToplevel(main_win)
    win.title("Administrar Perfiles")
    win.geometry("560x410")
    win.transient(main_win)

    listbox = tk.Listbox(win, bg=p["bg_card"], fg=p["text"], font=("Segoe UI", 10), height=6, bd=0, highlightthickness=1, highlightbackground=p["border"])
    listbox.pack(fill="x", padx=16, pady=(14, 8))

    form = ctk.CTkFrame(win, fg_color="transparent")
    form.pack(fill="x", padx=16, pady=6)

    fields = {}
    sex_choice_var = tk.StringVar(value="Hombre")
    specs = [
        ("name", "Nombre", 0, 0),
        ("heightCm", "Altura (cm)", 0, 1),
        ("age", "Edad", 0, 2),
        ("sex", "Sexo", 1, 0),
        ("minKg", "Peso mín auto (kg)", 1, 1),
        ("maxKg", "Peso máx auto (kg)", 1, 2),
    ]
    for key, label, r, c in specs:
        f = ctk.CTkFrame(form, fg_color="transparent")
        f.grid(row=r, column=c, padx=6, pady=4, sticky="ew")
        ctk.CTkLabel(f, text=label, font=("Segoe UI", 11), text_color=p["muted"]).pack(anchor="w")
        if key == "sex":
            cb = ctk.CTkComboBox(f, variable=sex_choice_var, values=["Hombre", "Mujer"], state="readonly", height=32)
            cb.pack(fill="x")
            fields[key] = cb
        else:
            ent = ctk.CTkEntry(f, height=32)
            ent.pack(fill="x")
            fields[key] = ent
    form.columnconfigure((0, 1, 2), weight=1)

    def reload_list():
        listbox.delete(0, tk.END)
        for pr in data["profiles"]:
            sx = "Mujer" if pr.get("sex") == "female" else "Hombre"
            listbox.insert(tk.END, f"{pr['name']} ({sx}, {fmt_num(pr['heightCm'], 0)}cm, {pr['age']}a) [{fmt_num(pr['minKg'], 1)}–{fmt_num(pr['maxKg'], 1)} kg]")

    def on_select(evt=None):
        sel = listbox.curselection()
        if not sel:
            return
        pr = data["profiles"][sel[0]]
        for k, widget in fields.items():
            if k == "sex":
                sex_choice_var.set("Mujer" if pr.get("sex") == "female" else "Hombre")
            else:
                widget.delete(0, tk.END)
                val = pr.get(k, "")
                widget.insert(0, str(val).replace(".", ","))

    def parse_f(raw, default):
        try:
            return float(raw.strip().replace(",", "."))
        except Exception:
            return default

    def save_selected():
        sel = listbox.curselection()
        name = fields["name"].get().strip()
        if not name:
            return
        new_obj = {
            "name": name,
            "heightCm": parse_f(fields["heightCm"].get(), 170.0),
            "age": int(parse_f(fields["age"].get(), 30)),
            "sex": "female" if sex_choice_var.get() == "Mujer" else "male",
            "minKg": parse_f(fields["minKg"].get(), 40.0),
            "maxKg": parse_f(fields["maxKg"].get(), 150.0),
        }
        if sel:
            idx = sel[0]
            pr = data["profiles"][idx]
            pr.update(new_obj)
            h_m = float(pr["heightCm"]) / 100.0
            for r in data["records"]:
                if r.get("profileId") == pr["id"]:
                    if r.get("source") == "ble_desktop" and r.get("impedance"):
                        r.update(compute_metrics(r["weightKg"], r.get("impedance"), pr))
                    else:
                        r["bmi"] = round(r["weightKg"] / (h_m * h_m), 1)
        else:
            new_obj["id"] = f"p_{int(time.time())}"
            data["profiles"].append(new_obj)
            idx = len(data["profiles"]) - 1
        save_data(data)
        reload_list()
        listbox.selection_set(idx)
        on_select()
        refresh_profile_combo()
        refresh_all_views()

    def add_new():
        listbox.selection_clear(0, tk.END)
        save_selected()

    def delete_selected():
        sel = listbox.curselection()
        if not sel:
            return
        if len(data["profiles"]) <= 1:
            messagebox.showwarning("Eliminar perfil", "Debe quedar al menos un perfil.")
            return
        idx = sel[0]
        target = data["profiles"][idx]
        count = sum(1 for r in data["records"] if r.get("profileId") == target["id"])
        fallback = next(pr for pr in data["profiles"] if pr["id"] != target["id"])
        msg = f"¿Eliminar el perfil '{target['name']}'?"
        if count > 0:
            msg += f"\n\nSus {count} registro(s) se moverán a '{fallback['name']}'."
        if not messagebox.askyesno("Eliminar perfil", msg):
            return
        for r in data["records"]:
            if r.get("profileId") == target["id"]:
                r["profileId"] = fallback["id"]
        data["profiles"].pop(idx)
        if data.get("activeProfileId") == target["id"]:
            data["activeProfileId"] = fallback["id"]
        save_data(data)
        reload_list()
        listbox.selection_set(0)
        on_select()
        refresh_profile_combo()
        refresh_all_views()

    listbox.bind("<<ListboxSelect>>", on_select)
    reload_list()
    if data["profiles"]:
        listbox.selection_set(0)
        on_select()

    bar = ctk.CTkFrame(win, fg_color="transparent")
    bar.pack(fill="x", padx=16, pady=12)
    ctk.CTkButton(bar, text="Guardar cambios", command=save_selected, corner_radius=8, width=130).pack(side="left", padx=4)
    ctk.CTkButton(bar, text="Crear nuevo", command=add_new, fg_color="#10b981", hover_color="#059669", corner_radius=8, width=120).pack(side="left", padx=4)
    ctk.CTkButton(bar, text="Eliminar", command=delete_selected, fg_color="#ef4444", hover_color="#dc2626", corner_radius=8, width=100).pack(side="right", padx=4)


def reassign_selected():
    sel = tree_widget.selection()
    if not sel:
        messagebox.showinfo("Mover perfil", "Seleccioná primero una o más filas en la tabla.")
        return
    data = load_data()
    profiles = data["profiles"]
    if len(profiles) < 2:
        return

    win = ctk.CTkToplevel(main_win)
    win.title("Mover a perfil")
    win.geometry("300x160")
    win.transient(main_win)

    ctk.CTkLabel(win, text=f"Mover {len(sel)} registro(s) a:", font=("Segoe UI", 12)).pack(pady=(16, 8))
    choice = tk.StringVar(value=profiles[0]["name"])
    ctk.CTkComboBox(win, variable=choice, values=[p["name"] for p in profiles], state="readonly").pack(padx=20, fill="x")

    def confirm():
        target = next((p for p in profiles if p["name"] == choice.get()), None)
        if not target:
            return
        sel_set = set(sel)
        for r in data["records"]:
            if r["id"] in sel_set:
                r["profileId"] = target["id"]
                if r.get("impedance"):
                    r.update(compute_metrics(r["weightKg"], r["impedance"], target))
                else:
                    h_m = float(target["heightCm"]) / 100.0
                    r["bmi"] = round(r["weightKg"] / (h_m * h_m), 1)
        save_data(data)
        refresh_all_views()
        win.destroy()

    ctk.CTkButton(win, text="Aplicar", command=confirm, corner_radius=8).pack(pady=16)


def show_window():
    if main_win:
        main_win.after(0, lambda: (main_win.deiconify(), main_win.lift(), main_win.focus_force(), refresh_all_views()))


def hide_window():
    if main_win:
        main_win.withdraw()


def quit_app():
    if tray_icon:
        tray_icon.stop()
    if main_win:
        main_win.after(0, main_win.destroy)


def start_tray():
    global tray_icon
    menu = pystray.Menu(
        pystray.MenuItem("Abrir Mi Scale 2", lambda icon, item: show_window(), default=True),
        pystray.MenuItem("Iniciar pesaje (BLE)", lambda icon, item: trigger_weigh_in()),
        pystray.MenuItem("Copiar para WhatsApp", lambda icon, item: copy_for_whatsapp()),
        pystray.MenuItem("Copiar resumen para IA", lambda icon, item: copy_for_ai()),
        pystray.MenuItem("Abrir carpeta de datos", lambda icon, item: open_data_folder()),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Salir", lambda icon, item: quit_app()),
    )
    tray_icon = pystray.Icon("MiScale2", make_icon_image(False), "Mi Scale 2 — Listo", menu)
    tray_icon.run()


def apply_treeview_style():
    # Ajustes / Historial siempre permanece en modo oscuro
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("Treeview", background="#0f172a", foreground="#e6edf7", fieldbackground="#0f172a", rowheight=28, borderwidth=0)
    style.configure("Treeview.Heading", background="#131a26", foreground="#93c5fd", font=("Segoe UI", 9, "bold"), borderwidth=0)
    style.map("Treeview", background=[("selected", "#1e3a8a")], foreground=[("selected", "#ffffff")])


def toggle_theme():
    global current_theme
    current_theme = "dark" if current_theme == "light" else "light"
    ctk.set_appearance_mode(current_theme)
    p = pal()
    apply_treeview_style()

    main_win.configure(fg_color=p["bg_app"])
    if tabview_ref:
        tabview_ref.configure(fg_color=p["bg_app"], segmented_button_fg_color=p["bg_card"])
    if tab_dash_ref:
        tab_dash_ref.configure(fg_color=p["bg_app"])
    if chart_card_ref:
        chart_card_ref.configure(fg_color=p["bg_panel"], border_color=p["border"])
    if dur_card_ref:
        dur_card_ref.configure(fg_color=p["bg_panel"], border_color=p["border"])
    if goals_bar_ref:
        goals_bar_ref.configure(fg_color=p["bg_card"], border_color=p["border"])
    if goals_summary_lbl:
        goals_summary_lbl.configure(text_color=p["text"])
    if mpl_canvas:
        mpl_canvas.get_tk_widget().configure(bg=p["bg_panel"])
    for card, lbl_t, lbl_v in kpi_cards:
        card.configure(fg_color=p["bg_card"], border_color=p["border"])
        lbl_t.configure(text_color=p["muted"])
        lbl_v.configure(text_color=p["text"])
    for lbl in sec_lbls:
        lbl.configure(text_color=p["text"])
    for btn in sec_btns:
        btn.configure(fg_color=p["btn_sec"], hover_color=p["btn_sec_hover"], text_color=p["btn_sec_text"])
    if theme_btn and theme_btn.winfo_exists():
        theme_btn.configure(text="☀ Modo claro" if current_theme == "dark" else "🌙 Modo oscuro")

    set_ble_visual("idle" if auto_listen_enabled else "paused")
    refresh_all_views()


def main():
    global main_win, status_var, ble_badge, theme_btn, status_pill_ref, status_lbl_ref, profile_var, profile_combo
    global chart_metric_seg, goals_zoom_slider, x_zoom_slider, show_all_goals_var, auto_listen_var
    global tree_widget, mpl_fig, mpl_ax, mpl_canvas
    global body_label, body_card_ref, body_name_lbl, body_cat_lbl, body_sub_lbl
    global risk_cards_frame, duration_canvas, goals_cards_frame, goals_summary_var, goals_bar_ref, goals_summary_lbl
    global tooltip_frame, tooltip_labels, dash_scroll_ref, tabview_ref, tab_dash_ref, chart_card_ref, dur_card_ref, hist_card_ref
    global sel_mini_cards

    data = load_data()
    if not os.path.exists(DATA_CSV):
        export_csv(data)

    p = pal()
    main_win = ctk.CTk()
    main_win.title("Mi Body Composition Scale 2")
    sw = main_win.winfo_screenwidth()
    sh = main_win.winfo_screenheight()
    win_w = max(960, int(sw * 0.54))
    win_h = max(780, int(sh * 0.90))
    pos_x = max(0, (sw - win_w) // 2)
    pos_y = max(10, (sh - win_h) // 2 - 20)
    main_win.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
    main_win.minsize(960, 740)
    main_win.configure(fg_color=p["bg_app"])
    main_win.protocol("WM_DELETE_WINDOW", hide_window)
    apply_treeview_style()

    status_var = tk.StringVar(value="Escucha BLE automática activa. Subite descalzo a la balanza en cualquier momento.")
    profile_var = tk.StringVar(value="Ian")
    auto_listen_var = tk.BooleanVar(value=True)

    # Header
    top = ctk.CTkFrame(main_win, fg_color="transparent")
    top.pack(fill="x", padx=18, pady=(14, 8))

    left_top = ctk.CTkFrame(top, fg_color="transparent")
    left_top.pack(side="left")
    lbl_brand = ctk.CTkLabel(left_top, text="Mi Scale 2", font=("Segoe UI", 21, "bold"), text_color=p["text"])
    lbl_brand.pack(side="left", padx=(0, 14))
    sec_lbls.append(lbl_brand)

    ctk.CTkLabel(left_top, text="Perfil:", font=("Segoe UI", 12, "bold"), text_color=p["muted"]).pack(side="left", padx=(0, 6))
    profile_combo = ctk.CTkComboBox(left_top, variable=profile_var, state="readonly", width=150, corner_radius=8, command=lambda _: refresh_all_views())
    profile_combo.pack(side="left", padx=(0, 10))
    ctk.CTkButton(
        left_top, text="💬 Copiar para WhatsApp", command=copy_for_whatsapp,
        fg_color="#25d366", hover_color="#128c7e", text_color="#ffffff",
        corner_radius=8, font=("Segoe UI", 11, "bold"), width=165, height=30
    ).pack(side="left")

    btns = ctk.CTkFrame(top, fg_color="transparent")
    btns.pack(side="right")

    ble_badge = ctk.CTkButton(
        btns, text="● BLE: Escuchando", command=trigger_weigh_in,
        fg_color=p["bg_card"], hover_color=p["btn_sec_hover"], text_color=p["text"],
        border_width=1.5, border_color="#3b82f6", corner_radius=14, font=("Segoe UI", 11, "bold"), width=185, height=30
    )
    ble_badge.pack(side="left", padx=(0, 4))

    def open_settings_window():
        global tree_widget, theme_btn
        sw = ctk.CTkToplevel(main_win)
        sw.title("Ajustes e Historial")
        sw.geometry("960x580")
        sw.configure(fg_color="#0b0f17")
        sw.transient(main_win)

        s_top = ctk.CTkFrame(sw, fg_color="#0b0f17")
        s_top.pack(fill="x", padx=16, pady=(14, 10))
        ctk.CTkLabel(s_top, text="Ajustes", font=("Segoe UI", 18, "bold"), text_color="#e6edf7").pack(side="left", padx=(0, 14))

        theme_btn = ctk.CTkButton(
            s_top, text="☀ Modo claro" if current_theme == "dark" else "🌙 Modo oscuro",
            command=toggle_theme, fg_color="#1e293b", hover_color="#334155", text_color="#e6edf7", corner_radius=8, width=120
        )
        theme_btn.pack(side="left", padx=4)
        ctk.CTkButton(s_top, text="Perfiles", command=open_profiles_dialog, fg_color="#1e293b", hover_color="#334155", text_color="#e6edf7", corner_radius=8, width=85).pack(side="left", padx=4)
        ctk.CTkButton(s_top, text="Copiar para WhatsApp", command=copy_for_whatsapp, fg_color="#25d366", hover_color="#128c7e", text_color="#ffffff", corner_radius=8, font=("Segoe UI", 12, "bold"), width=150).pack(side="left", padx=4)
        ctk.CTkButton(s_top, text="Copiar para IA", command=copy_for_ai, fg_color="#10b981", hover_color="#059669", text_color="#ffffff", corner_radius=8, font=("Segoe UI", 12, "bold"), width=120).pack(side="left", padx=4)
        ctk.CTkButton(s_top, text="Carpeta", command=open_data_folder, fg_color="#1e293b", hover_color="#334155", text_color="#e6edf7", corner_radius=8, width=85).pack(side="left", padx=4)

        def delete_selected_rows():
            sel = tree_widget.selection()
            if not sel:
                messagebox.showinfo("Borrar registro", "Seleccioná primero una o más filas en la tabla.")
                return
            if not messagebox.askyesno("Borrar registro", f"¿Eliminar {len(sel)} registro(s) seleccionado(s)?"):
                return
            d = load_data()
            sel_set = set(sel)
            d["records"] = [r for r in d["records"] if r["id"] not in sel_set]
            save_data(d)
            refresh_all_views()

        ctk.CTkButton(s_top, text="Borrar fila(s)", command=delete_selected_rows, fg_color="#ef4444", hover_color="#dc2626", text_color="#ffffff", corner_radius=8, width=105).pack(side="right", padx=(4, 0))
        ctk.CTkButton(s_top, text="Mover fila(s)", command=reassign_selected, fg_color="#1e293b", hover_color="#334155", text_color="#e6edf7", corner_radius=8, width=110).pack(side="right", padx=4)

        hist_card = ctk.CTkFrame(sw, fg_color="#0f172a", corner_radius=12, border_width=1, border_color="#263248")
        hist_card.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        cols = ("fecha", "perfil", "peso", "imp", "imc", "grasa", "musculo", "magra", "agua", "bmr")
        tree_widget = ttk.Treeview(hist_card, columns=cols, show="headings")
        headers = {
            "fecha": "Fecha", "perfil": "Perfil", "peso": "Peso (kg)", "imp": "Imp (Ω)", "imc": "IMC",
            "grasa": "Grasa %", "musculo": "Músculo %", "magra": "Magra (kg)", "agua": "Agua %", "bmr": "BMR"
        }
        widths = {"fecha": 175, "perfil": 80, "peso": 75, "imp": 60, "imc": 55, "grasa": 65, "musculo": 75, "magra": 75, "agua": 65, "bmr": 60}
        for c in cols:
            tree_widget.heading(c, text=headers[c])
            tree_widget.column(c, width=widths[c], anchor="center")
        tree_widget.pack(fill="both", expand=True, padx=8, pady=8)
        refresh_all_views()

    b_gear = ctk.CTkButton(
        btns, text="⚙", command=open_settings_window,
        fg_color=p["btn_sec"], hover_color=p["btn_sec_hover"], text_color=p["btn_sec_text"],
        corner_radius=8, font=("Segoe UI", 15), width=36, height=30
    )
    b_gear.pack(side="left", padx=(6, 0))
    sec_btns.append(b_gear)

    tab_dash = ctk.CTkScrollableFrame(main_win, fg_color=p["bg_app"])
    tab_dash_ref = tab_dash
    dash_scroll_ref = tab_dash
    tab_dash.pack(fill="both", expand=True, padx=14, pady=(0, 12))

    # KPIs
    kpi_frame = ctk.CTkFrame(tab_dash, fg_color="transparent")
    kpi_frame.pack(fill="x", pady=(6, 12))
    kpi_defs = [
        ("weight", "weight_sub", "Peso actual"),
        ("bmi", "bmi_sub", "IMC (OMS)"),
        ("fat", "fat_sub", "Grasa corporal"),
        ("muscle", "muscle_sub", "Músculo"),
        ("water", "water_sub", "Agua / Metabolismo"),
    ]
    for i, (k_val, k_sub, title) in enumerate(kpi_defs):
        kpi_vars[k_val] = tk.StringVar(value="--")
        kpi_vars[k_sub] = tk.StringVar(value="--")
        card = ctk.CTkFrame(kpi_frame, fg_color=p["bg_card"], corner_radius=12, border_width=1, border_color=p["border"])
        card.grid(row=0, column=i, padx=5, sticky="nsew")
        lt = ctk.CTkLabel(card, text=title, text_color=p["muted"], font=("Segoe UI", 12, "bold"))
        lt.pack(anchor="w", padx=14, pady=(10, 0))
        lv = ctk.CTkLabel(card, textvariable=kpi_vars[k_val], text_color=p["text"], font=("Segoe UI", 24, "bold"))
        lv.pack(anchor="w", padx=14, pady=(2, 0))
        ctk.CTkLabel(card, textvariable=kpi_vars[k_sub], text_color="#0284c7", font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=14, pady=(0, 10))
        kpi_cards.append((card, lt, lv))
        kpi_frame.columnconfigure(i, weight=1)

    # Header gráfico
    chart_header = ctk.CTkFrame(tab_dash, fg_color="transparent")
    chart_header.pack(fill="x", padx=4, pady=(2, 6))
    lbl_ev = ctk.CTkLabel(chart_header, text="Evolución Histórica", font=("Segoe UI", 16, "bold"), text_color=p["text"])
    lbl_ev.pack(side="left")
    sec_lbls.append(lbl_ev)

    def reset_chart_view():
        pinned_point_ids.clear()
        if goals_zoom_slider:
            goals_zoom_slider.set(0.0)
        if x_zoom_slider:
            x_zoom_slider.set(0.0)
        redraw_chart_only()
        refresh_silhouette_latest()

    b_rst = ctk.CTkButton(
        chart_header, text="↺ Restablecer", command=reset_chart_view,
        fg_color=p["btn_sec"], hover_color=p["btn_sec_hover"], text_color=p["btn_sec_text"], corner_radius=8, width=105, height=26, font=("Segoe UI", 11, "bold")
    )
    b_rst.pack(side="right", padx=(10, 0))
    sec_btns.append(b_rst)

    show_all_goals_var = tk.BooleanVar(value=False)
    ctk.CTkSwitch(
        chart_header, text="Ver todas las metas", variable=show_all_goals_var,
        command=redraw_chart_only, font=("Segoe UI", 11, "bold")
    ).pack(side="right", padx=(12, 0))

    chart_metric_seg = ctk.CTkSegmentedButton(chart_header, values=["Peso (kg)", "IMC", "Grasa (%)", "Músculo (%)"], command=lambda _: redraw_chart_only())
    chart_metric_seg.set("Peso (kg)")
    chart_metric_seg.pack(side="right")

    dash_body = ctk.CTkFrame(tab_dash, fg_color="transparent", height=420)
    dash_body.pack(fill="x", padx=2)
    dash_body.pack_propagate(False)

    # Panel izquierdo: Silueta + mini-tarjetas del registro seleccionado
    body_card = ctk.CTkFrame(dash_body, fg_color=p["bg_card"], corner_radius=12, border_width=1.5, border_color=p["border"], width=220)
    body_card_ref = body_card
    body_card.pack(side="left", fill="y", padx=(0, 10))
    body_card.pack_propagate(False)
    body_label = ctk.CTkLabel(body_card, text="")
    body_label.pack(pady=(10, 4))
    body_name_lbl = ctk.CTkLabel(body_card, text="", font=("Segoe UI", 15, "bold"), text_color=p["text"])
    body_name_lbl.pack()
    body_cat_lbl = ctk.CTkLabel(body_card, text="", font=("Segoe UI", 12, "bold"))
    body_cat_lbl.pack()
    body_sub_lbl = ctk.CTkLabel(body_card, text="", font=("Segoe UI", 10, "bold"), text_color=p["muted"])
    body_sub_lbl.pack(pady=(2, 6))

    mini_grid = ctk.CTkFrame(body_card, fg_color="transparent", height=1)
    mini_grid.pack(fill="x", padx=10, pady=(0, 8))
    mini_grid.columnconfigure((0, 1), weight=1)
    sel_mini_cards.clear()
    for idx_m, m_title in enumerate(["Peso", "IMC", "Grasa", "Músculo"]):
        mc = ctk.CTkFrame(mini_grid, fg_color=p["bg_sub"], corner_radius=8, border_width=1, border_color=p["border"], height=1)
        mc.grid(row=idx_m // 2, column=idx_m % 2, padx=3, pady=3, sticky="nsew")
        ml_t = ctk.CTkLabel(mc, text=m_title, font=("Segoe UI", 9, "bold"), text_color=p["muted"])
        ml_t.pack(anchor="w", padx=7, pady=(4, 0))
        ml_v = ctk.CTkLabel(mc, text="--", font=("Segoe UI", 11, "bold"), text_color=p["text"])
        ml_v.pack(anchor="w", padx=7, pady=(0, 4))
        sel_mini_cards.append((mc, ml_t, ml_v))

    # Panel derecho: Matplotlib + sliders
    chart_card = ctk.CTkFrame(dash_body, fg_color=p["bg_panel"], corner_radius=12, border_width=1, border_color=p["border"])
    chart_card_ref = chart_card
    chart_card.pack(side="left", fill="both", expand=True)

    chart_top_row = ctk.CTkFrame(chart_card, fg_color="transparent")
    chart_top_row.pack(fill="both", expand=True)

    mpl_fig = Figure(figsize=(6, 3.6), dpi=100, facecolor=p["bg_panel"])
    mpl_ax = mpl_fig.add_subplot(111)
    mpl_canvas = FigureCanvasTkAgg(mpl_fig, master=chart_top_row)
    mpl_widget = mpl_canvas.get_tk_widget()
    mpl_widget.configure(bg=p["bg_panel"])
    mpl_widget.pack(side="left", fill="both", expand=True, padx=(6, 2), pady=(6, 0))
    mpl_canvas.mpl_connect("motion_notify_event", on_mpl_inspect)
    mpl_canvas.mpl_connect("button_press_event", on_mpl_press)
    mpl_canvas.mpl_connect("button_release_event", on_mpl_release)
    mpl_canvas.mpl_connect("scroll_event", on_mpl_scroll)

    tooltip_frame = tk.Frame(mpl_widget, bg=p["bg_card"], highlightbackground="#3b82f6", highlightthickness=1, padx=10, pady=7)
    tooltip_labels = []
    for _ in range(5):
        lbl = tk.Label(tooltip_frame, text="", bg=p["bg_card"], fg=p["text"], font=("Segoe UI", 9, "bold"), anchor="w")
        lbl.pack(anchor="w")
        tooltip_labels.append(lbl)

    pinned_pool.clear()
    for _ in range(8):
        p_card = tk.Frame(mpl_widget, bg=p["bg_card"], highlightbackground="#f97316", highlightthickness=1.5, padx=8, pady=5)
        p_lbls = []
        for _ in range(5):
            pl = tk.Label(p_card, text="", bg=p["bg_card"], fg=p["text"], font=("Segoe UI", 9, "bold"), anchor="w")
            pl.pack(anchor="w")
            p_lbls.append(pl)
        pinned_pool.append((p_card, p_lbls))

    slider_box = ctk.CTkFrame(chart_top_row, fg_color="transparent", width=28)
    slider_box.pack(side="right", fill="y", padx=(0, 6), pady=10)
    ctk.CTkLabel(slider_box, text="▲", font=("Segoe UI", 9), text_color=p["muted"]).pack()
    goals_zoom_slider = ctk.CTkSlider(
        slider_box, from_=1.0, to=0.0, orientation="vertical",
        command=lambda _: redraw_chart_only(), width=16
    )
    goals_zoom_slider.set(0.0)
    goals_zoom_slider.pack(fill="y", expand=True, pady=4)
    ctk.CTkLabel(slider_box, text="⚑", font=("Segoe UI", 10), text_color="#f59e0b").pack()

    h_slider_box = ctk.CTkFrame(chart_card, fg_color="transparent", height=24)
    h_slider_box.pack(fill="x", padx=(14, 38), pady=(0, 6))
    ctk.CTkLabel(h_slider_box, text="Todo", font=("Segoe UI", 10), text_color=p["muted"]).pack(side="left", padx=(0, 6))
    x_zoom_slider = ctk.CTkSlider(
        h_slider_box, from_=0.0, to=1.0, orientation="horizontal",
        command=lambda _: redraw_chart_only(), height=16
    )
    x_zoom_slider.set(0.0)
    x_zoom_slider.pack(side="left", fill="x", expand=True)
    ctk.CTkLabel(h_slider_box, text="Reciente", font=("Segoe UI", 10, "bold"), text_color="#0284c7").pack(side="left", padx=(6, 0))

    # --- SECCIÓN INFERIOR UNIFICADA ---
    bottom_grid = ctk.CTkFrame(tab_dash, fg_color="transparent")
    bottom_grid.pack(fill="x", padx=2, pady=(16, 8))
    bottom_grid.columnconfigure(0, weight=1)
    bottom_grid.columnconfigure(1, weight=1)

    # Columna izquierda: Objetivos
    goals_col = ctk.CTkFrame(bottom_grid, fg_color="transparent")
    goals_col.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
    lbl_obj = ctk.CTkLabel(goals_col, text="Objetivos y Pasos al Peso Ideal", font=("Segoe UI", 16, "bold"), text_color=p["text"])
    lbl_obj.pack(anchor="w", pady=(0, 6))
    sec_lbls.append(lbl_obj)

    goals_summary_var = tk.StringVar(value="--")
    goals_bar = ctk.CTkFrame(goals_col, fg_color=p["bg_card"], corner_radius=10, border_width=1, border_color=p["border"], height=1)
    goals_bar_ref = goals_bar
    goals_bar.pack(fill="x", pady=(0, 8))
    goals_summary_lbl = ctk.CTkLabel(goals_bar, textvariable=goals_summary_var, text_color=p["text"], font=("Segoe UI", 12, "bold"), anchor="w", wraplength=480, justify="left")
    goals_summary_lbl.pack(fill="x", padx=12, pady=8)

    goals_cards_frame = ctk.CTkFrame(goals_col, fg_color="transparent")
    goals_cards_frame.pack(fill="both", expand=True)

    # Columna derecha: Riesgos y Tiempo
    risks_col = ctk.CTkFrame(bottom_grid, fg_color="transparent")
    risks_col.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
    lbl_rsk = ctk.CTkLabel(risks_col, text="Riesgos y Tiempo en cada Categoría", font=("Segoe UI", 16, "bold"), text_color=p["text"])
    lbl_rsk.pack(anchor="w", pady=(0, 6))
    sec_lbls.append(lbl_rsk)

    dur_card = ctk.CTkFrame(risks_col, fg_color=p["bg_panel"], corner_radius=12, border_width=1, border_color=p["border"], height=145)
    dur_card_ref = dur_card
    dur_card.pack(fill="x", pady=(0, 8))
    dur_card.pack_propagate(False)
    duration_canvas = tk.Canvas(dur_card, bg=p["bg_panel"], highlightthickness=0)
    duration_canvas.pack(fill="both", expand=True, padx=6, pady=6)
    duration_canvas.bind("<Configure>", lambda e: refresh_all_views())

    risk_cards_frame = ctk.CTkFrame(risks_col, fg_color="transparent")
    risk_cards_frame.pack(fill="both", expand=True)

    refresh_profile_combo()
    main_win.after(150, refresh_all_views)

    start_background_ble_listener()
    threading.Thread(target=start_tray, daemon=True).start()
    main_win.mainloop()


if __name__ == "__main__":
    main()
