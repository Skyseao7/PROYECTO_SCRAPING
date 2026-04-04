# PROYECTO_SCRAPING

Scraper base para un comparador de apuestas deportivas orientado a la estrategia "Favor-Favor".

## Objetivo del proyecto

Este proyecto busca recolectar cuotas de distintas casas de apuestas para comparar mercados `1X2`, detectar oportunidades de arbitraje o reducir perdidas, y servir como base para una futura interfaz de analisis.

La idea general contempla integrar casas como:

- Apuesta Total
- Betano
- Olimpo.bet
- DoradoBet
- 1XBET
- Atlantic City

## Primera etapa

La etapa actual del proyecto se enfoca en **Olimpo.bet** como primer provider.

El scraper obtiene eventos de futbol desde el endpoint usado por Olimpo, extrae el mercado principal `1X2` y construye un `DataFrame` estandar con columnas pensadas para escalar a multiples casas.

## Estructura del proyecto

```text
PROYECTO_SCRAPING/
|-- data/
|-- src/
|   |-- __init__.py
|   |-- models.py
|   |-- olimpo.py
|-- .gitignore
|-- main.py
|-- README.md
|-- requirements.txt
```

## Tecnologias usadas

- Python
- requests
- pandas

## Instalacion

1. Clona el repositorio:

```powershell
git clone https://github.com/TU_USUARIO/TU_REPOSITORIO.git
cd PROYECTO_SCRAPING
```

2. Crea un entorno virtual:

```powershell
python -m venv envscraping
```

3. Activa el entorno virtual:

```powershell
envscraping\Scripts\Activate.ps1
```

4. Instala las dependencias:

```powershell
pip install -r requirements.txt
```

## Ejecucion

Para correr el scraper actual:

```powershell
python main.py
```

## Salida actual

El script:

- consulta el feed de Olimpo.bet
- guarda el JSON crudo en `data/raw/olimpo/`
- transforma los eventos a un formato tabular estandar
- imprime el `DataFrame` en consola

## Esquema estandar actual

Las columnas base del `DataFrame` son:

- `bookmaker`
- `event_id`
- `home`
- `away`
- `start_at`
- `league`
- `market`
- `odd_home`
- `odd_draw`
- `odd_away`
- `has_pa`
- `scraped_at`

## Proximos pasos

- filtrar solo futbol prematch relevante
- excluir esports y eventos en vivo si aplica
- agregar nuevos scrapers para otras casas
- normalizar nombres de equipos y ligas
- comparar cuotas entre casas
- calcular stakes para una inversion total definida
- construir una interfaz profesional con refresh en tiempo real

## Nota

No se incluye el entorno virtual ni los datos crudos en GitHub, porque esos archivos se excluyen mediante `.gitignore`.
