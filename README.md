# Mi Body Composition Scale 2 — Tracker Web (BLE + GitHub Gist)

Aplicación estática (`index.html`) alojada en GitHub Pages para capturar pesajes de la **Xiaomi Mi Body Composition Scale 2** por **Web Bluetooth**, calcular composición corporal localmente, sincronizar el historial entre computadoras mediante un **GitHub Gist privado** y exportarlo listo para analizar con IA.

## Sincronización entre computadoras (GitHub Gist)

1. La app ya viene preconfigurada con el Gist ID privado `be4f8c4523a98401b3a838a9a57f08a9`.
2. En cada computadora donde la abras, pegá un **Personal Access Token** de GitHub con permiso `gist` en la sección **Sincronización Nube**.
3. El token se guarda únicamente en el `localStorage` de ese navegador. Al pesar o abrir la página, se sincronizan los registros automáticamente.

## Modos de conexión Bluetooth

- **Escaneo pasivo BLE (MIBFS)**: lee los anuncios BLE que emite la balanza al pesarte sin emparejarla. En Chrome/Edge de escritorio requiere activar `chrome://flags/#enable-experimental-web-platform-features`.
- **Conectar vía GATT (0x181B)**: usa el selector estándar de Web Bluetooth sin flags experimentales.
