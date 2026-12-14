# Mi Body Composition Scale 2 — Tracker Desktop & Web (BLE)

![Mi Scale 2 Desktop App](desktop/assets/screenshot.png)

Aplicación de escritorio en Python (`desktop/app.py`) para Windows 11 con escucha Bluetooth Low Energy (BLE) continua, multi-perfil, gráficos interactivos, metas automáticas, análisis de riesgos y exportación para WhatsApp / IA. Ver documentación técnica completa en [desktop/NOTAS_TECNICAS.md](desktop/NOTAS_TECNICAS.md).

## Sincronización entre computadoras (GitHub Gist)

1. Creá un Gist privado en GitHub y copiá su ID.
2. En cada computadora donde la abras, pegá un **Personal Access Token** de GitHub con permiso `gist` en la sección **Sincronización Nube**.
3. El token se guarda únicamente en el `localStorage` de ese navegador. Al pesar o abrir la página, se sincronizan los registros automáticamente.

## Modos de conexión Bluetooth

- **Escaneo pasivo BLE (MIBFS)**: lee los anuncios BLE que emite la balanza al pesarte sin emparejarla. En Chrome/Edge de escritorio requiere activar `chrome://flags/#enable-experimental-web-platform-features`.
- **Conectar vía GATT (0x181B)**: usa el selector estándar de Web Bluetooth sin flags experimentales.
