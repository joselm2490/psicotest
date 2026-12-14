# PsicoTest Studio · Plataforma de Evaluación Psicológica en Django

Aplicación web de tests psicométricos desarrollada en **Python + Django**, diseñada como proyecto de portafolio para [José López](https://jose-lopez-m.vercel.app/). Permite realizar evaluaciones de forma inmediata en **modo invitado** (sin registro obligatorio) y visualizar resultados detallados con gráficos interactivos.

## Tests incluidos

1. **Test de Coeficiente Intelectual (CI)** (`slug: ci`)
   - 12 preguntas de razonamiento numérico, lógico, verbal y analítico.
   - Cálculo de puntaje estimado de CI, banda cognitiva, desglose por área y revisión de respuestas con explicación.
2. **Test de Personalidad — Big Five (OCEAN)** (`slug: personalidad`)
   - 20 afirmaciones en escala Likert (1–5) con ítems directos e inversos.
   - Gráfico de radar para Apertura, Responsabilidad, Extraversión, Amabilidad y Estabilidad Emocional.
3. **Test de Orientación Profesional — RIASEC (Holland)** (`slug: orientacion-profesional`)
   - 18 afirmaciones vocacionales en escala Likert (1–5).
   - Generación de **Código Holland** de 3 letras y sugerencias de carreras afines.

## Stack técnico

- **Backend:** Python 3.14, Django 6.1, SQLite, WhiteNoise, Gunicorn
- **Frontend:** Django Templates, Tailwind CSS (CDN), Chart.js 4 (CDN)
- **Sesiones:** Historial reciente por sesión de navegador sin fricción de login

## Ejecución local

```bash
source .venv/bin/activate
python manage.py migrate
python manage.py seed_assessments
python manage.py runserver
```

## Pruebas automatizadas

```bash
python manage.py test
```
