# Operación de Factory Guardian en Cloudflare y Streamlit

## Enlaces y responsabilidades

| Acceso | Responsabilidad |
| --- | --- |
| [`factory-guardian.ruben-estrada.workers.dev`](https://factory-guardian.ruben-estrada.workers.dev/) | Dirección fija publicada con Cloudflare Workers. Responde con una redirección HTTP 302 a Streamlit. |
| [`factory-guardian-rubenstrada.streamlit.app`](https://factory-guardian-rubenstrada.streamlit.app/) | Aplicación alojada. Ejecuta Streamlit, Flask con Waitress y los modelos de la instalación base. |
| Quick Tunnel de Cloudflare | Acceso temporal al Streamlit que se ejecuta en el equipo local, útil para verificar esa instalación. |

El Worker se publicó en la cuenta con el subdominio `ruben-estrada.workers.dev`. Su [código](../../deploy/cloudflare/worker.mjs) envía al visitante a una URL fija. La inferencia y la disponibilidad de la aplicación dependen de Streamlit Cloud. El equipo local queda fuera del recorrido del enlace fijo. [Subdominios `workers.dev`](https://developers.cloudflare.com/workers/configuration/routing/workers-dev/)

El Quick Tunnel anterior dejó de resolver y el puerto del origen local dejó de responder. Al levantar Streamlit y `cloudflared` se generó una dirección temporal nueva. El conector debe permanecer activo y el equipo debe conservar conexión mientras se utiliza esa dirección. [Verificación del 6 de diciembre de 2026](../../artifacts/proyecto_final/cloudflare_2026-12-06.json) · [Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)

## Comprobar el enlace fijo

```powershell
curl.exe -I https://factory-guardian.ruben-estrada.workers.dev/
curl.exe -IL https://factory-guardian.ruben-estrada.workers.dev/
```

La primera comprobación debe mostrar `302` y `Location: https://factory-guardian-rubenstrada.streamlit.app/`. La segunda sigue el enlace hasta la aplicación. Completa la verificación en el navegador con una consulta del chat y una inspección de referencia.

Si cambia la dirección alojada, actualiza `deploy/cloudflare/worker.mjs` y publica el mismo cambio en Cloudflare, en **Workers & Pages → factory-guardian → Edit code → Deploy**. Comprueba el encabezado `Location` y la inferencia antes de compartir el enlace.

Streamlit Community Cloud puede suspender una app por inactividad. Si aparece la pantalla de reposo, un visitante con acceso puede reactivarla desde esa pantalla. La dirección del Worker se conserva durante la reactivación. [Administrar la aplicación en Streamlit](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app#app-hibernation)

## Levantar un Quick Tunnel

En la raíz del repositorio, inicia Streamlit en una terminal.

```powershell
python -m streamlit run streamlit_app.py --server.address 127.0.0.1 --server.port 8504 --server.headless true
```

En otra terminal, verifica el origen y crea el puente con el binario de Cloudflare instalado.

```powershell
Invoke-RestMethod http://127.0.0.1:8504/_stcore/health
cloudflared tunnel --url http://127.0.0.1:8504
```

Usa la nueva URL `trycloudflare.com` que aparece en la terminal. Agrega `/_stcore/health` para comprobar que responde `ok`. Después abre la app y ejecuta una consulta con la imagen de referencia.

| Hallazgo | Comprobación |
| --- | --- |
| La URL temporal dejó de resolver | Comprueba que `cloudflared` siga ejecutándose y lee la URL impresa por esa ejecución. |
| Cloudflare indica 1033 | Comprueba que exista un conector activo y registrado. |
| El puente responde 502 | Comprueba el servicio de origen, el puerto y la URL configurada en el túnel. |
| El enlace fijo redirige y la aplicación queda indisponible | Revisa el estado de Streamlit Community Cloud y sus registros. |

Para publicar una instalación propia con un túnel nombrado y un hostname fijo se requiere un dominio activo en la cuenta y un servidor que mantenga el origen y el conector en ejecución. En esa modalidad, el token pertenece al servidor. [Configurar Cloudflare Tunnel](https://developers.cloudflare.com/tunnel/get-started/) · [Diagnóstico de Cloudflare](https://developers.cloudflare.com/tunnel/troubleshooting/)
