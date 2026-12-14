# Mi Body Composition Scale 2 — Notas Técnicas y Registro de Implementación

![Mi Scale 2 Desktop App](assets/screenshot.png)

Documentación técnica de todo lo que se resolvió e implementó para que la app de escritorio (`app.py`) funcione de manera estable en Windows 11 con la balanza **Xiaomi Mi Body Composition Scale 2 (`XMTZC05HM`)**.

---

## 1. Requisitos y Ejecución

- **Python:** 3.12+
- **Dependencias (`requirements.txt`):**
  ```bash
  python -m pip install -r requirements.txt
  ```
  Incluye: `bleak`, `pystray`, `pillow`, `customtkinter`, `matplotlib`.
- **Ejecución sin consola:**
  ```powershell
  pythonw.exe app.py
  ```
- **Acceso directo en escritorio:** `Mi Scale 2.lnk` apunta a `pythonw.exe` ejecutando `app.py` en segundo plano. Al cerrar la ventana (`X`), la app queda minimizada en la bandeja del sistema (System Tray) al lado del reloj.

---

## 2. Bluetooth Low Energy (BLE) en Windows + Balanza `XMTZC05HM`

### Formato del paquete BLE (`0x181B` / `MIBFS`)
La balanza emite paquetes pasivos de 13 bytes en `adv.service_data` bajo el UUID `0000181b-0000-1000-8000-00805f9b34fb` (sin necesidad de emparejamiento):
- **Byte 1 (`flags`):**
  - Bit 5 (`1 << 5`): `isStabilized` (peso estabilizado).
  - Bit 7 (`1 << 7`): `weightRemoved` (persona bajándose / lectura final).
- **Bytes 9–10 (little-endian):** Impedancia bioeléctrica en Ohmios (`Ω`).
- **Bytes 11–12 (little-endian):** Peso crudo dividido `200.0` (en `kg`).

### Problemas reales resueltos en Windows
1. **Caché BLE de Windows WinRT (`BluetoothLEAdvertisementWatcher`):**
   - Windows cachea los anuncios por dirección MAC (`50:FB:19:1C:26:EA`) y deja de entregar paquetes nuevos si el escáner queda abierto indefinidamente.
   - **Solución:** `start_background_ble_listener()` cierra y reinicia `BleakScanner` cada **12 segundos** automáticamente para limpiar la caché de Windows.
2. **Paquete fantasma de expiración (`rssi = -127`):**
   - A los ~60 segundos de terminar un pesaje, Windows dispara un evento con `rssi = -127` reenviando el último paquete cacheado.
   - **Solución:** se descarta cualquier paquete con `rssi <= -120`.
3. **Códigos de impedancia inválidos (`0xFFFD` = 65533, `0xFFFE` = 65534):**
   - Cuando la balanza todavía está midiendo impedancia (o la persona tiene medias), envía valores sentinela como `65533` o `65534`. Si se usan en la fórmula, tiran grasa al tope y músculo al mínimo.
   - **Solución:** se ignora toda impedancia `<= 100` o `>= 3000` Ω; si llega un peso estabilizado sin impedancia válida, se espera hasta 3 segundos por el paquete con impedancia antes de guardar solo el peso.
4. **Anti-duplicados persistente:**
   - La balanza sigue anunciando el último pesaje mientras está despierta. `save_ble_reading()` verifica contra el último registro en `pesajes.json` para no duplicar el mismo `(weightKg, impedance)` dentro de una ventana de **15 minutos**, incluso si se reinicia la app.
5. **Concurrencia con celulares (Zepp Life):**
   - Si un teléfono cercano tiene Bluetooth encendido y Zepp Life se conecta a la balanza, esta deja de emitir anuncios BLE hacia la PC.
6. **Thread-safety con Tkinter:**
   - El hilo BLE en segundo plano no debe leer variables `tk.BooleanVar` ni tocar widgets directamente; usa `auto_listen_enabled` (bool puro) y despacha cambios de UI con `main_win.after(0, ...)`.

---

## 3. Fórmulas de Composición Corporal (Xiaomi / Zepp Life)

Se implementaron las fórmulas de `Xiaomi_Scale_Body_Metrics` (`compute_metrics`):
- **`LBM` (Lean Body Mass):**
  `lbm = (h * 9.058 / 100) * (h / 100) + w * 0.32 + 12.226 - imp * 0.0068 - age * 0.0542`
- **`Grasa (%)`:** usa `const` (`9.25` / `7.25` mujer según edad, `0.8` hombre) y coeficientes por peso/altura.
- **`Masa Ósea (kg)`:** derivada de `LBM` (`base - LBM * 0.05158`, invertida y ajustada `±0.1`).
- **`Masa Muscular (kg)`:** `peso - (peso * grasa/100) - masa_osea` (importante restar masa ósea para coincidir con Zepp Life).
- **`Agua (%)` y `BMR (kcal)`:** ecuaciones estándar de Xiaomi.

---

## 4. Interfaz Gráfica (`CustomTkinter` + `matplotlib` + `Pillow`)

- **Modo Claro por defecto + Modo Oscuro:** definido en `THEMES["light"]` y `THEMES["dark"]`, con cambio en vivo desde **⚙ Ajustes** (la ventana de **Ajustes** permanece siempre en modo oscuro).
- **Formato argentino:** `fmt_num()` usa coma decimal (`,`) en toda la interfaz, gráficos y tooltips.
- **Trampas de `CustomTkinter` / `Tkinter` resueltas:**
  - `CTkFrame` tiene `height=200` por defecto: hay que pasar `height=1` en tarjetas y filas dinámicas para que se ajusten a su contenido.
  - `tk.Label` exige tamaño de fuente **entero** (ej. `9`, nunca `8.5`).
  - Redibujar `matplotlib` en cada movimiento del mouse genera lag y parpadeo blanco: el tooltip hover y las tarjetas fijadas (`pinned_pool`) usan `tk.Frame` pre-alocados sobre el widget, y el arrastre limita redibujos a ~30 fps.
- **Controles del gráfico:**
  - `Ctrl + Ruedita`: zoom in / out (rueda sola desplaza la ventana principal).
  - `Clic izquierdo y arrastrar`: paneo libre dentro de los límites de los datos (`clamp_limits`).
  - `Clic izquierdo` en un punto: fija/desfija su tarjeta multicolor completa y actualiza la silueta corporal.
  - `Clic derecho` en un punto: menú contextual para eliminar o mover el registro a otro perfil.
  - `Doble clic` o `↺ Restablecer`: limpia puntos fijados y restablece zoom.
  - **Sliders:** vertical para incluir metas futuras en el eje Y; horizontal para enfocar los últimos registros (`Todo` ↔ `Reciente`).
- **Ilustraciones corporales (`assets/`):** 8 imágenes (`body_male*.png` y `body_female*.png`) para Normal (`IMC < 25`), Sobrepeso (`25–29,9`), Obesidad I (`30–34,9`) y Obesidad II+ (`>= 35`), con recorte redondeado en `152×152` px.
- **Exportación:** botón verde **`💬 Copiar para WhatsApp`** en la barra principal (y en el Tray), y **`Copiar para IA`** dentro de **⚙ Ajustes**.

---

## 5. Archivos de Datos Locales (no versionados en Git)

- `pesajes.json`: perfiles (`Ian`, `Florencia`, etc., con altura, edad, sexo y rango `minKg`–`maxKg` para auto-detección) + historial completo.
- `pesajes.csv`: copia CSV actualizada automáticamente en cada guardado.
- `ble_debug.log`: registro técnico de paquetes BLE recibidos.
