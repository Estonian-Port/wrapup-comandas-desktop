# wrapup-comandas

Aplicación de escritorio en **Python + PyQt6** para formatear pedidos copiados desde **WhatsApp Web** e imprimir comandas térmicas (con logo en formato raster y comandos **ESC/POS**) en una terminal **Sunmi V2 Pro** a través de la red local.

## Características

- **Formateo automático de pedidos:** Detecta el texto crudo del catálogo de WhatsApp Web (en español o japonés), elimina símbolos problemáticos (`•`, tildes, `¡`, `¿`) para evitar caracteres corruptos en la impresora y resalta cantidades, productos y total en negrita/doble altura.
- **Impresión de logo raster:** Convierte `logo.png` (incluyendo logos con transparencia o colores claros) a bitmap 1-bit y lo envía mediante comandos ESC/POS (`GS v 0`).
- **Comunicación directa por red:** Envío de trabajos ESC/POS vía TCP al puerto `9100` a la aplicación WrapUp Comandas instalada en la terminal.
- **Ejecutable autónomo para Linux:** Empaquetado con PyInstaller (`--onefile`), con soporte de ícono en la barra de tareas y lanzador `.desktop` para el escritorio.
- **Datos de entrega:** Incluye el nombre del cliente y el número de pedido de plataformas externas en el ticket y el historial.
- **Catálogo de productos:** Permite agregar productos y, al hacer clic en un badge, editar o quitar productos. Sus abreviaturas actualizadas quedan disponibles para nuevos pedidos.

## Formatos de pedido aceptados

En **Detalle del Pedido** se puede pegar el texto copiado de WhatsApp o escribir los productos manualmente. El parser admite estos formatos:

### Pedido copiado de WhatsApp

Reconoce el nombre del producto, su precio, `Cantidad:` y `Total estimado:`. Por ejemplo:

```text
19:40, 27/12/2026
Wrap de Pollo Suave
ARS 18,500.00
Cantidad: 2
Fresh Vegano
ARS 20,400.00
Cantidad: 1
Total estimado: ARS 66,900.00
```

La cantidad se imprime junto al producto (por ejemplo, `2x Pollo Suave`). En el ticket se omite el prefijo `Wrap de`; el pedido original se conserva en el historial.

### Abreviaturas, tamaño y precio

Se aceptan el precio en la misma línea del producto:

```text
1 x CS ME $4.800
1 x S XL $5.000
1 x V ME $4.000
1 x FG ME $4.000
```

O en la línea siguiente:

```text
1 x CS ME
$4.800
1 x S XL
$5.000
```

También se pueden escribir cantidades mayores, como `3 x CP XL`. Las abreviaturas del catálogo son: `CS` Carne Suave, `CP` Carne Picante, `PS` Pollo Suave, `PM` Pollo Mostaza, `S` Soja, `CB` Cerdo BBQ, `T` Tofu, `V` Vegetales, `FV` Fresh Vegetariano, `FG` Fresh Vegano y `FP` Fresh Original Pollo. Los tamaños reconocidos son `ME` y `XL`.

### Nombres completos

También se puede escribir el nombre completo del producto y poner el precio en la línea siguiente:

```text
3 x Fresh Original Pollo
$4.700
1 x Tofu
$4.000
1 x Cerdo BBQ
$5.000
```

Los precios se interpretan como precio unitario; el total se calcula multiplicando por la cantidad cuando el pedido no incluye un total. Si el texto trae `Total estimado`, ese importe se conserva como total del pedido.

Para instrucciones de uso de la ventana principal, impresión, configuración e historial, consultar el [Manual de Usuario](docs/manual_usuario.pdf).

## Requisitos

- Python 3.10+ (probado en Python 3.13 / Debian 13)
- Terminal **Sunmi V2 Pro** en la misma red Wi-Fi con la aplicación **WrapUp Comandas** abierta y disponible en el puerto TCP `9100`

Dependencias de Python:
- `PyQt6`
- `Pillow`
- `pyinstaller` (solo para compilar)

## Instalación y ejecución desde código

1. Clonar el repositorio y crear el entorno virtual:
   ```bash
   git clone https://github.com/TU_USUARIO/wrapup-comandas.git
   cd wrapup-comandas
   python3 -m venv venv
   source venv/bin/activate
   pip install PyQt6 Pillow pyinstaller
   ```

2. Asegurarse de que `logo.png` esté en la misma carpeta que `app_wrapup.py`.

3. Ejecutar la aplicación:
   ```bash
   python app_wrapup.py
   ```

## Estructura del proyecto

La aplicación está organizada en paquetes con responsabilidades separadas:

- `wrapup/core`: rutas, utilidades de texto y parsing de pedidos.
- `wrapup/database`: acceso a SQLite y persistencia.
- `wrapup/printer`: generación de la imagen y el buffer ESC/POS.
- `wrapup/ui`: ventana principal, configuración e historial.
- `wrapup/main.py`: inicialización de la aplicación PyQt.

`app_wrapup.py` permanece como punto de entrada compatible con el lanzador y PyInstaller.

## Compilar ejecutable (Linux)

Para generar un único binario autónomo que incluya el logo adentro:

```bash
./venv/bin/python -m PyInstaller --noconfirm --onefile --windowed --add-data "logo.png:." --add-data "arrow_down.svg:." app_wrapup.py
```

El ejecutable quedará generado en `dist/app_wrapup`.

## Crear acceso directo con ícono en Linux (`.desktop`)

En Linux, los binarios compilados por PyInstaller no guardan un ícono visual en el propio archivo. Para verlo con tu logo en el escritorio y ejecutarlo directo desde `dist/`:

1. Copiar el logo a la carpeta de íconos del usuario:
   ```bash
   mkdir -p ~/.local/share/icons
   cp ~/venv/logo.png ~/.local/share/icons/wrapup.png
   ```

2. Crear el archivo `.desktop` en el Escritorio (ajustá `notebook` por tu usuario si cambia):
   ```bash
   cat << 'EOF' > ~/Escritorio/WrapUp.desktop
   [Desktop Entry]
   Version=1.0
   Type=Application
   Name=Wrap Up Comandas
   Comment=Gestor de comandas para Sunmi V2 Pro
   Exec=/home/notebook/venv/dist/app_wrapup
   Icon=/home/notebook/.local/share/icons/wrapup.png
   Terminal=false
   Categories=Utility;
   StartupWMClass=app_wrapup
   EOF
   ```

3. Dar permisos de ejecución:
   ```bash
   chmod +x ~/Escritorio/WrapUp.desktop
   ```

La primera vez que hagas doble clic en el escritorio, seleccioná **"Confiar y lanzar"** (o *Allow Launching*). Cada vez que recompiles con PyInstaller, el acceso directo abrirá automáticamente la última versión de `dist/app_wrapup`.

## Tip para WhatsApp Web

Como WhatsApp Web bloquea la selección de los nombres de los productos en la tarjeta de pedido (`user-select: none`), podés crear un marcador (**bookmarklet**) en la barra de favoritos de tu navegador para desbloquearlo con un clic:

1. Creá un favorito nuevo en Chrome/Firefox y nombralo `Desbloquear WPP` (o `Copiar Pedido`).
2. En el campo **URL**, pegá exactamente esto:
   ```javascript
   javascript:(function(){document.querySelectorAll('*').forEach(el=>el.style.userSelect='text');alert('Listo, ya podés seleccionar el pedido');})();
   ```

Cada vez que recargues WhatsApp Web, hacé clic una vez en ese marcador y ya vas a poder arrastrar el mouse para copiar el pedido completo (nombres, precios, cantidades y fecha) y pegarlo en **Wrap Up Comandas**.

*(Alternativa rápida: abrir la consola con `F12` -> **Console**, pegar `document.querySelectorAll('*').forEach(el => el.style.userSelect = 'text');` y presionar Enter).*
