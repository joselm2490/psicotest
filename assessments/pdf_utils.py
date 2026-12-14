import math
import textwrap

from django.utils import timezone

# Neutral clinical editorial palette (Ink / Alabaster / Paper)
C_SLATE_900 = (0.059, 0.090, 0.165)    # #0F172A (Ink)
C_SLATE_700 = (0.200, 0.255, 0.333)    # #334155
C_SLATE_500 = (0.392, 0.455, 0.545)    # #64748b
C_SLATE_300 = (0.796, 0.835, 0.882)    # #CBD5E1 (Slateborder)
C_SLATE_200 = (0.886, 0.910, 0.941)    # #e2e8f0
C_SLATE_50 = (0.992, 0.988, 0.980)     # #FDFCFA (Paper)
C_WHITE = (1.0, 1.0, 1.0)

# Unified Swiss-editorial clinical palette (Ink + Cobalt + Alabaster + Coral) for all PDFs
_SYS_HEADER = (0.059, 0.090, 0.165)   # #0F172A Ink
_SYS_ACCENT = (0.145, 0.388, 0.922)   # #2563EB Cobalt
_SYS_CORAL = (0.878, 0.478, 0.373)    # #E07A5F Coral
_SYS_SOFT = (0.969, 0.965, 0.949)     # #F7F6F2 Alabaster
_SYS_BORDER = (0.796, 0.835, 0.882)   # #CBD5E1 Slateborder

THEMES = {
    'iq': {
        'header': _SYS_HEADER,
        'accent': _SYS_ACCENT,
        'soft': _SYS_SOFT,
        'border': _SYS_BORDER,
        'subtitle': 'EVALUACIÓN COGNITIVA · COEFICIENTE INTELECTUAL',
        'kpi_label': 'CLASIFICACIÓN COGNITIVA',
    },
    'big_five': {
        'header': _SYS_HEADER,
        'accent': _SYS_ACCENT,
        'soft': _SYS_SOFT,
        'border': _SYS_BORDER,
        'subtitle': 'PERFIL CLÍNICO DE PERSONALIDAD · MODELO MASK-5',
        'kpi_label': 'RASGO PREDOMINANTE',
    },
    'riasec': {
        'header': _SYS_HEADER,
        'accent': _SYS_ACCENT,
        'soft': _SYS_SOFT,
        'border': _SYS_BORDER,
        'subtitle': 'ORIENTACIÓN VOCACIONAL Y PREFERENCIAS · RIASEC / IPP',
        'kpi_label': 'CÓDIGO HOLLAND',
    },
    'disc': {
        'header': _SYS_HEADER,
        'accent': _SYS_ACCENT,
        'soft': _SYS_SOFT,
        'border': _SYS_BORDER,
        'subtitle': 'EVALUACIÓN CONDUCTUAL · MODELO DISC',
        'kpi_label': 'PERFIL CONDUCTUAL',
    },
    'cleaver': {
        'header': _SYS_HEADER,
        'accent': _SYS_ACCENT,
        'soft': _SYS_SOFT,
        'border': _SYS_BORDER,
        'subtitle': 'TÉCNICA CLEAVER · COMPORTAMIENTO LABORAL (T · M · L)',
        'kpi_label': 'PERFIL CLEAVER',
    },
    'pf16': {
        'header': _SYS_HEADER,
        'accent': _SYS_ACCENT,
        'soft': _SYS_SOFT,
        'border': _SYS_BORDER,
        'subtitle': 'CUESTIONARIO FACTORIAL DE PERSONALIDAD · 16PF-5',
        'kpi_label': 'FACTOR PREDOMINANTE',
    },
    'ipv': {
        'header': _SYS_HEADER,
        'accent': _SYS_ACCENT,
        'soft': _SYS_SOFT,
        'border': _SYS_BORDER,
        'subtitle': 'INVENTARIO DE PERSONALIDAD PARA VENDEDORES · IPV',
        'kpi_label': 'DISPOSICIÓN GENERAL (DGV)',
    },
    'cognitive_alt': {
        'header': _SYS_HEADER,
        'accent': _SYS_ACCENT,
        'soft': _SYS_SOFT,
        'border': _SYS_BORDER,
        'subtitle': 'EVALUACIÓN COGNITIVA Y APTITUDES INTELECTUALES',
        'kpi_label': 'CLASIFICACIÓN COGNITIVA',
    },
    'projective': {
        'header': _SYS_HEADER,
        'accent': _SYS_ACCENT,
        'soft': _SYS_SOFT,
        'border': _SYS_BORDER,
        'subtitle': 'EVALUACIÓN PROYECTIVA Y PSICODINÁMICA',
        'kpi_label': 'INDICADOR CLÍNICO',
    },
}
THEMES['raven'] = THEMES['cognitive_alt']
THEMES['domino'] = THEMES['cognitive_alt']
THEMES['wonderlic'] = THEMES['cognitive_alt']
THEMES['terman'] = THEMES['cognitive_alt']
THEMES['luscher'] = THEMES['projective']
THEMES['wartegg'] = THEMES['projective']
THEMES['projective_drawing'] = THEMES['projective']
DEFAULT_THEME = THEMES['big_five']


def _pdf_escape(text: str) -> str:
    """Escape a string for PDF literal string syntax in WinAnsiEncoding (cp1252)."""
    encoded = text.encode('cp1252', errors='replace')
    out = []
    for byte in encoded:
        if byte in (0x28, 0x29, 0x5C):
            out.append(0x5C)
            out.append(byte)
        elif 0x20 <= byte <= 0x7E or byte >= 0xA0:
            out.append(byte)
        else:
            out.append(0x20)
    return bytes(out).decode('latin-1')


def _rgb_fill(color: tuple[float, float, float]) -> str:
    return f'{color[0]:.3f} {color[1]:.3f} {color[2]:.3f} rg'


def _rgb_stroke(color: tuple[float, float, float]) -> str:
    return f'{color[0]:.3f} {color[1]:.3f} {color[2]:.3f} RG'


def _draw_rect(
    cmds: list[str],
    x: float,
    y: float,
    w: float,
    h: float,
    fill: tuple[float, float, float] | None = None,
    stroke: tuple[float, float, float] | None = None,
    line_width: float = 0.75,
) -> None:
    if fill and stroke:
        cmds.append(f'{line_width:.2f} w {_rgb_fill(fill)} {_rgb_stroke(stroke)} {x:.1f} {y:.1f} {w:.1f} {h:.1f} re B')
    elif fill:
        cmds.append(f'{_rgb_fill(fill)} {x:.1f} {y:.1f} {w:.1f} {h:.1f} re f')
    elif stroke:
        cmds.append(f'{line_width:.2f} w {_rgb_stroke(stroke)} {x:.1f} {y:.1f} {w:.1f} {h:.1f} re S')


def _draw_text(
    cmds: list[str],
    x: float,
    y: float,
    text: str,
    size: float = 10,
    bold: bool = False,
    color: tuple[float, float, float] = C_SLATE_900,
) -> None:
    font_ref = '/F2' if bold else '/F1'
    escaped = _pdf_escape(text)
    cmds.append(f'BT {font_ref} {size:.1f} Tf {_rgb_fill(color)} {x:.1f} {y:.1f} Td ({escaped}) Tj ET')


def _draw_brand_badge(cmds: list[str], x: float, y: float, ink: tuple[float, float, float]) -> None:
    """Draw a Swiss-editorial PsicoTest monogram badge at (x, y) of size 22x22."""
    _draw_rect(cmds, x, y, 22, 22, fill=C_SLATE_50)
    _draw_text(cmds, x + 6.5, y + 6.5, 'P', size=13.5, bold=True, color=ink)
    _draw_rect(cmds, x + 16.5, y + 16.5, 3.2, 3.2, fill=_SYS_CORAL)


def _draw_radar_chart(
    cmds: list[str],
    cx: float,
    cy: float,
    radius: float,
    dimensions: list[dict],
    theme: dict,
) -> None:
    """Draw a crisp vector radar polygon chart for personality/behavioral dimensions."""
    n = len(dimensions)
    if n < 3:
        return

    angles = [math.pi / 2.0 - (2.0 * math.pi * i) / n for i in range(n)]

    # Concentric grid polygons (25%, 50%, 75%, 100%)
    for level in (0.25, 0.50, 0.75, 1.0):
        r = radius * level
        pts = [(cx + r * math.cos(a), cy + r * math.sin(a)) for a in angles]
        path = f'{pts[0][0]:.1f} {pts[0][1]:.1f} m ' + ' '.join(
            f'{px:.1f} {py:.1f} l' for px, py in pts[1:]
        ) + ' h S'
        cmds.append(f'0.60 w {_rgb_stroke(C_SLATE_200)} {path}')

    # Radial spokes
    for a in angles:
        px = cx + radius * math.cos(a)
        py = cy + radius * math.sin(a)
        cmds.append(f'0.60 w {_rgb_stroke(C_SLATE_200)} {cx:.1f} {cy:.1f} m {px:.1f} {py:.1f} l S')

    # Data polygon (soft fill + accent stroke)
    data_pts = []
    for i, dim in enumerate(dimensions):
        score = max(0.0, min(100.0, float(dim.get('score', 0) or 0))) / 100.0
        r = radius * max(0.05, score)
        data_pts.append((cx + r * math.cos(angles[i]), cy + r * math.sin(angles[i])))

    poly_path = f'{data_pts[0][0]:.1f} {data_pts[0][1]:.1f} m ' + ' '.join(
        f'{px:.1f} {py:.1f} l' for px, py in data_pts[1:]
    ) + ' h B'
    cmds.append(f'1.60 w {_rgb_fill(theme["soft"])} {_rgb_stroke(theme["accent"])} {poly_path}')

    # Vertex dots + labels
    for i, dim in enumerate(dimensions):
        px, py = data_pts[i]
        _draw_rect(cmds, px - 2.2, py - 2.2, 4.4, 4.4, fill=theme['accent'])
        lbl = str(dim.get('short_label') or dim.get('name') or dim.get('code') or '')[:14]
        lx = cx + (radius + 16.0) * math.cos(angles[i])
        ly = cy + (radius + 13.0) * math.sin(angles[i])
        # Shift left-side labels slightly left for centering
        if math.cos(angles[i]) < -0.25:
            lx -= min(len(lbl) * 3.8, 42.0)
        elif abs(math.cos(angles[i])) <= 0.25:
            lx -= len(lbl) * 2.0
        _draw_text(cmds, lx, ly - 3, lbl, size=7.2, bold=True, color=C_SLATE_700)


def _draw_bell_curve_chart(
    cmds: list[str],
    x: float,
    y: float,
    w: float,
    h: float,
    estimated_iq: float | None,
    theme: dict,
) -> None:
    """Draw a standard normal IQ bell curve (70..145, mean 100, sd 15) with user marker."""
    ticks = [70, 85, 100, 115, 130, 145]
    min_iq, max_iq = 70.0, 145.0
    mu, sigma = 100.0, 15.0

    def norm_y(iq_val: float) -> float:
        z = (iq_val - mu) / sigma
        return math.exp(-0.5 * z * z)

    steps = 40
    curve_pts = []
    for i in range(steps + 1):
        iq_val = min_iq + (max_iq - min_iq) * (i / steps)
        px = x + (i / steps) * w
        py = y + norm_y(iq_val) * (h - 16.0)
        curve_pts.append((px, py))

    # Filled area under curve
    fill_path = (
        f'{x:.1f} {y:.1f} m '
        + ' '.join(f'{px:.1f} {py:.1f} l' for px, py in curve_pts)
        + f' {x + w:.1f} {y:.1f} l h f'
    )
    cmds.append(f'{_rgb_fill(theme["soft"])} {fill_path}')

    # Curve stroke
    stroke_path = f'{curve_pts[0][0]:.1f} {curve_pts[0][1]:.1f} m ' + ' '.join(
        f'{px:.1f} {py:.1f} l' for px, py in curve_pts[1:]
    ) + ' S'
    cmds.append(f'1.60 w {_rgb_stroke(theme["accent"])} {stroke_path}')

    # Baseline & tick labels
    cmds.append(f'0.75 w {_rgb_stroke(C_SLATE_300)} {x:.1f} {y:.1f} m {x + w:.1f} {y:.1f} l S')
    for t in ticks:
        tx = x + ((t - min_iq) / (max_iq - min_iq)) * w
        _draw_text(cmds, tx - 6, y - 11, str(t), size=7.2, color=C_SLATE_500)

    # User IQ marker
    if estimated_iq is not None:
        clamped = max(min_iq, min(max_iq, float(estimated_iq)))
        mx = x + ((clamped - min_iq) / (max_iq - min_iq)) * w
        my = y + norm_y(clamped) * (h - 16.0)
        cmds.append(f'1.00 w {_rgb_stroke(theme["accent"])} {mx:.1f} {y:.1f} m {mx:.1f} {my:.1f} l S')
        _draw_rect(cmds, mx - 3, my - 3, 6, 6, fill=theme['accent'])
        _draw_text(cmds, mx - 14, my + 7, f'CI {int(round(clamped))}', size=7.5, bold=True, color=theme['accent'])


def _build_pdf_from_pages(pages_commands: list[list[str]]) -> bytes:
    """Assemble a valid multi-page PDF 1.4 document with Helvetica & Helvetica-Bold."""
    objects: list[bytes] = []
    font_regular_id = 3
    font_bold_id = 4

    page_ids = []
    content_ids = []
    next_id = 5
    for _ in pages_commands:
        page_ids.append(next_id)
        content_ids.append(next_id + 1)
        next_id += 2

    objects.append(b'<< /Type /Catalog /Pages 2 0 R >>')
    kids_str = ' '.join(f'{pid} 0 R' for pid in page_ids)
    objects.append(f'<< /Type /Pages /Kids [{kids_str}] /Count {len(page_ids)} >>'.encode('ascii'))
    objects.append(b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>')
    objects.append(b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>')

    for pid, cid, cmds in zip(page_ids, content_ids, pages_commands):
        stream_bytes = '\n'.join(cmds).encode('latin-1', errors='replace')
        page_obj = (
            f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] '
            f'/Resources << /Font << /F1 {font_regular_id} 0 R /F2 {font_bold_id} 0 R >> >> '
            f'/Contents {cid} 0 R >>'
        ).encode('ascii')
        content_obj = (
            f'<< /Length {len(stream_bytes)} >>\nstream\n'.encode('ascii')
            + stream_bytes
            + b'\nendstream'
        )
        objects.append(page_obj)
        objects.append(content_obj)

    buffer = bytearray(b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n')
    offsets = [0]
    for idx, obj in enumerate(objects, start=1):
        offsets.append(len(buffer))
        buffer.extend(f'{idx} 0 obj\n'.encode('ascii'))
        buffer.extend(obj)
        buffer.extend(b'\nendobj\n')

    xref_pos = len(buffer)
    buffer.extend(f'xref\n0 {len(objects) + 1}\n'.encode('ascii'))
    buffer.extend(b'0000000000 65535 f \n')
    for off in offsets[1:]:
        buffer.extend(f'{off:010d} 00000 n \n'.encode('ascii'))

    buffer.extend(
        (
            f'trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n'
            f'startxref\n{xref_pos}\n%%EOF\n'
        ).encode('ascii')
    )
    return bytes(buffer)


def _extract_patient_rows(attempt) -> list[tuple[str, str]]:
    """Return structured (label, value) pairs for the clinical patient strip."""
    snap = attempt.patient_snapshot or {}
    rows: list[tuple[str, str]] = []
    if snap:
        rows.append(('Paciente:', str(snap.get('nombre_completo', '—')).upper()))
        if snap.get('cedula'):
            rows.append(('Cédula:', str(snap.get('cedula')).upper()))
        rows.append(('Correo:', snap.get('correo', '—')))
        if snap.get('fecha_nacimiento'):
            rows.append(('Nacimiento:', snap.get('fecha_nacimiento')))
        if snap.get('edad') is not None:
            rows.append(('Edad:', f"{snap.get('edad')} años"))
        if snap.get('genero'):
            rows.append(('Género:', snap.get('genero')))
    elif attempt.user:
        profile = getattr(attempt.user, 'patient_profile', None)
        enterprise = getattr(attempt.user, 'enterprise_profile', None)
        if enterprise:
            rows.append(('Organización:', f'{enterprise.business_name} ({enterprise.rif})'))
        else:
            rows.append(('Paciente:', (attempt.user.get_full_name() or attempt.user.username).upper()))
        if profile and profile.cedula:
            rows.append(('Cédula:', profile.cedula.upper()))
        if attempt.user.email:
            rows.append(('Correo:', attempt.user.email))
        if profile:
            if profile.birth_date:
                rows.append(('Nacimiento:', profile.birth_date.strftime('%d/%m/%Y')))
            rows.append(('Edad:', f'{profile.age} años'))
            rows.append(('Género:', profile.get_gender_display()))
    elif attempt.guest_name:
        rows.append(('Evaluado:', attempt.guest_name))
    return rows


def _draw_decatipo_bar(
    cmds: list[str],
    x: float,
    y: float,
    w: float,
    decatipo: float,
    low_pole: str,
    high_pole: str,
    theme: dict,
) -> None:
    """Draw a bipolar 16PF-5 decatipo bar (1-10) with shaded normative zone (4-7)."""
    pole_w = 128.0
    bar_x = x + pole_w
    bar_w = max(80.0, w - 2 * pole_w)
    bar_h = 7.0

    _draw_text(cmds, x, y + 1.0, low_pole[:24], size=7.6, color=C_SLATE_700)
    _draw_text(cmds, bar_x + bar_w + 8, y + 1.0, high_pole[:24], size=7.6, color=C_SLATE_700)

    _draw_rect(cmds, bar_x, y, bar_w, bar_h, fill=C_SLATE_200)
    norm_x = bar_x + (3.0 / 9.0) * bar_w
    norm_w = (3.0 / 9.0) * bar_w
    _draw_rect(cmds, norm_x, y, norm_w, bar_h, fill=theme['soft'], stroke=theme['border'], line_width=0.5)

    mid_x = bar_x + 0.5 * bar_w
    cmds.append(f'0.60 w {_rgb_stroke(C_SLATE_300)} {mid_x:.1f} {y - 2:.1f} m {mid_x:.1f} {y + bar_h + 2:.1f} l S')

    clamped = max(1.0, min(10.0, float(decatipo)))
    val_x = bar_x + ((clamped - 1.0) / 9.0) * bar_w
    if val_x >= mid_x:
        _draw_rect(cmds, mid_x, y + 1.0, max(2.0, val_x - mid_x), bar_h - 2.0, fill=theme['accent'])
    else:
        _draw_rect(cmds, val_x, y + 1.0, max(2.0, mid_x - val_x), bar_h - 2.0, fill=theme['accent'])
    _draw_rect(cmds, val_x - 3.0, y - 1.5, 6.0, bar_h + 3.0, fill=theme['header'])


def build_attempt_pdf(attempt) -> bytes:
    """Generate a clinical health-system PDF report with a distinct visual design per test type."""
    assessment = attempt.assessment
    test_type = assessment.test_type
    theme = THEMES.get(test_type, DEFAULT_THEME)
    payload = attempt.results_payload or {}

    pages: list[list[str]] = []
    cmds: list[str] = []
    margin_x = 38.0
    content_w = 612.0 - 2 * margin_x  # 536pt

    completed_local = (
        timezone.localtime(attempt.completed_at).strftime('%d/%m/%Y %H:%M')
        if attempt.completed_at
        else 'En progreso'
    )
    dur_text = f'{attempt.duration_seconds} seg' if attempt.duration_seconds is not None else '—'

    def start_page():
        nonlocal cmds
        cmds = []
        # Top Swiss-editorial clinical banner (Ink + Cobalt rule + Coral dot)
        _draw_rect(cmds, 0, 742, 612, 50, fill=theme['header'])
        _draw_rect(cmds, 0, 740, 612, 2, fill=theme['accent'])
        _draw_brand_badge(cmds, margin_x, 756, theme['header'])
        _draw_text(cmds, margin_x + 32, 770, 'PSICOTEST  ·  TALENTO Y PERSONALIDAD', size=10, bold=True, color=C_WHITE)
        _draw_rect(cmds, margin_x + 32, 758, 4.5, 4.5, fill=_SYS_CORAL)
        _draw_text(cmds, margin_x + 41, 757, theme['subtitle'], size=7.8, color=(0.80, 0.85, 0.92))
        _draw_text(cmds, 448, 764, f'Reg. #{str(attempt.id)[:8]}', size=8.5, bold=True, color=C_WHITE)

    def finish_page():
        # Clinical disclaimer & page footer
        _draw_rect(cmds, margin_x, 42, content_w, 26, fill=C_SLATE_50, stroke=C_SLATE_200, line_width=0.6)
        _draw_text(
            cmds,
            margin_x + 8,
            57,
            'Nota clínica: Este informe es generado automáticamente con fines de orientación psicométrica y educativa.',
            size=7.3,
            color=C_SLATE_700,
        )
        _draw_text(
            cmds,
            margin_x + 8,
            47,
            'Sus resultados no constituyen un diagnóstico clínico ni reemplazan la evaluación integral de un profesional de la salud mental.',
            size=7.3,
            color=C_SLATE_500,
        )
        pages.append(cmds)

    start_page()
    y = 724.0

    # --- Report Header & Clinical KPI Card ---
    patient_rows = _extract_patient_rows(attempt)
    row_lines = (len(patient_rows) + 1) // 2
    card_h = 92.0 + max(1, row_lines) * 16.0
    card_bottom = y - card_h

    _draw_rect(cmds, margin_x, card_bottom, content_w, card_h, fill=C_WHITE, stroke=C_SLATE_300, line_width=0.9)
    # Left accent bar on header card
    _draw_rect(cmds, margin_x, card_bottom, 4, card_h, fill=theme['accent'])

    _draw_text(cmds, margin_x + 16, y - 22, assessment.title, size=14, bold=True, color=C_SLATE_900)
    _draw_text(
        cmds,
        margin_x + 16,
        y - 37,
        f'Fecha y hora: {completed_local}   ·   Duración: {dur_text}',
        size=8.5,
        color=C_SLATE_500,
    )
    _draw_text(
        cmds,
        margin_x + 16,
        y - 49,
        f'Tipo: {assessment.get_test_type_display()}',
        size=8.5,
        color=C_SLATE_500,
    )

    # Patient Clinical Strip inside card
    strip_y = y - 60
    _draw_rect(cmds, margin_x + 14, card_bottom + 10, content_w - 196, strip_y - (card_bottom + 10), fill=C_SLATE_50, stroke=C_SLATE_200, line_width=0.6)
    py = strip_y - 14
    for idx in range(0, len(patient_rows), 2):
        lbl1, val1 = patient_rows[idx]
        _draw_text(cmds, margin_x + 22, py, f'{lbl1} {val1}'[:36], size=8.5, bold=False, color=C_SLATE_700)
        if idx + 1 < len(patient_rows):
            lbl2, val2 = patient_rows[idx + 1]
            _draw_text(cmds, margin_x + 195, py, f'{lbl2} {val2}'[:30], size=8.5, bold=False, color=C_SLATE_700)
        py -= 15

    # Right KPI box
    kpi_w = 166.0
    kpi_h = card_h - 20.0
    kpi_x = margin_x + content_w - kpi_w - 12
    kpi_y = card_bottom + 10.0
    _draw_rect(cmds, kpi_x, kpi_y, kpi_w, kpi_h, fill=theme['soft'], stroke=theme['border'], line_width=0.9)
    _draw_text(cmds, kpi_x + 12, kpi_y + kpi_h - 18, theme['kpi_label'], size=7.2, bold=True, color=theme['accent'])

    is_cognitive = assessment.category == 'cognitive' or test_type in ('iq', 'raven', 'domino', 'wonderlic', 'terman')
    if test_type == 'raven' and payload.get('raven_profile'):
        rp = payload['raven_profile']
        _draw_text(cmds, kpi_x + 12, kpi_y + kpi_h - 40, f"Rango {rp.get('rank', '—')} · P{rp.get('percentile', '—')}", size=13.5, bold=True, color=C_SLATE_900)
        _draw_text(cmds, kpi_x + 12, kpi_y + 24, str(rp.get('diagnosis', '—'))[:24], size=8.5, bold=True, color=theme['accent'])
        cons_txt = f"PD {rp.get('score_60', 0)}/60 · Consistente" if rp.get('is_consistent') else f"PD {rp.get('score_60', 0)}/60 · Revisar (+/-2)"
        _draw_text(cmds, kpi_x + 12, kpi_y + 11, cons_txt, size=7.8, color=C_SLATE_700)
    elif test_type == 'domino' and payload.get('domino_profile'):
        dp = payload['domino_profile']
        _draw_text(cmds, kpi_x + 12, kpi_y + kpi_h - 40, f"Rango {dp.get('rank', '—')} · P{dp.get('percentile', '—')}", size=13.5, bold=True, color=C_SLATE_900)
        _draw_text(cmds, kpi_x + 12, kpi_y + 24, str(dp.get('diagnosis', '—'))[:24], size=8.5, bold=True, color=theme['accent'])
        _draw_text(
            cmds,
            kpi_x + 12,
            kpi_y + 11,
            f"Equiv. {dp.get('score_44', 0)}/44 ({dp.get('raw_score', 0)}/{dp.get('total_questions', 24)})",
            size=7.8,
            color=C_SLATE_700,
        )
    elif test_type == 'wonderlic' and payload.get('wonderlic_profile'):
        wp = payload['wonderlic_profile']
        _draw_text(cmds, kpi_x + 12, kpi_y + kpi_h - 40, f"Puntaje {wp.get('corrected_score', 0)}/50", size=14.0, bold=True, color=C_SLATE_900)
        _draw_text(cmds, kpi_x + 12, kpi_y + 24, str(wp.get('diagnosis', '—'))[:24], size=8.8, bold=True, color=theme['accent'])
        _draw_text(
            cmds,
            kpi_x + 12,
            kpi_y + 11,
            f"Aciertos: {wp.get('raw_score', 0)} · Errores: {wp.get('errors_count', 0)}",
            size=7.8,
            color=C_SLATE_700,
        )
    elif test_type == 'terman' and payload.get('terman_profile'):
        tp = payload['terman_profile']
        _draw_text(cmds, kpi_x + 12, kpi_y + kpi_h - 40, f"CI Terman {tp.get('terman_ci', '—')}", size=14.0, bold=True, color=C_SLATE_900)
        _draw_text(cmds, kpi_x + 12, kpi_y + 24, str(tp.get('diagnosis', '—'))[:24], size=8.3, bold=True, color=theme['accent'])
        _draw_text(
            cmds,
            kpi_x + 12,
            kpi_y + 11,
            f"Puntaje {tp.get('score_207', 0)}/207 · Rango {tp.get('rank', '—')}",
            size=7.8,
            color=C_SLATE_700,
        )
    elif is_cognitive and payload.get('estimated_iq'):
        _draw_text(cmds, kpi_x + 12, kpi_y + kpi_h - 42, f"CI {payload['estimated_iq']}", size=17, bold=True, color=C_SLATE_900)
        _draw_text(cmds, kpi_x + 12, kpi_y + 24, attempt.summary_code or '—', size=9.5, bold=True, color=theme['accent'])
        _draw_text(
            cmds,
            kpi_x + 12,
            kpi_y + 11,
            f"{payload.get('correct_count', 0)}/{payload.get('total_questions', 0)} aciertos ({payload.get('accuracy', 0.0)}%)",
            size=8,
            color=C_SLATE_700,
        )
    elif test_type == 'riasec' and payload.get('holland_code'):
        _draw_text(cmds, kpi_x + 12, kpi_y + kpi_h - 42, payload['holland_code'], size=16, bold=True, color=C_SLATE_900)
        _draw_text(cmds, kpi_x + 12, kpi_y + 22, 'Perfil Vocacional', size=8.5, bold=True, color=theme['accent'])
        if attempt.summary_score is not None:
            _draw_text(cmds, kpi_x + 12, kpi_y + 10, f'Afinidad líder: {attempt.summary_score}%', size=8, color=C_SLATE_700)
    elif test_type == 'ipv' and payload.get('ipv_indices'):
        ipv_idx = payload['ipv_indices']
        _draw_text(cmds, kpi_x + 12, kpi_y + kpi_h - 42, f"DGV {ipv_idx.get('dgv', 0)}%", size=16, bold=True, color=C_SLATE_900)
        _draw_text(cmds, kpi_x + 12, kpi_y + 22, f"Receptividad: {ipv_idx.get('receptividad', 0)}%", size=8, bold=True, color=theme['accent'])
        _draw_text(cmds, kpi_x + 12, kpi_y + 10, f"Agresividad: {ipv_idx.get('agresividad', 0)}%", size=8, color=C_SLATE_700)
    elif test_type == 'cleaver' and payload.get('cleaver_profile'):
        cp = payload['cleaver_profile']
        combo = cp.get('combination')
        main_lbl = combo['name'] if combo else (payload.get('profile_code') or 'Cleaver')
        _draw_text(cmds, kpi_x + 12, kpi_y + kpi_h - 40, main_lbl[:18], size=14, bold=True, color=C_SLATE_900)
        _draw_text(cmds, kpi_x + 12, kpi_y + 22, f"Par: {combo['pair'] if combo else payload.get('profile_code', '—')}", size=8.5, bold=True, color=theme['accent'])
        val_txt = f"Válido (ST={cp.get('sum_t', 0)})" if cp.get('is_valid') else f"Revisar (ST={cp.get('sum_t', 0)})"
        _draw_text(cmds, kpi_x + 12, kpi_y + 10, val_txt, size=8, color=C_SLATE_700)
    elif test_type == 'pf16':
        pf16 = payload.get('pf16_profile') or {}
        _draw_text(cmds, kpi_x + 12, kpi_y + kpi_h - 40, (attempt.summary_code or 'Perfil 16PF-5')[:24], size=11.5, bold=True, color=C_SLATE_900)
        val_txt = 'Estilos: Protocolo Válido' if pf16.get('is_valid', True) else 'Estilos: Revisar Validez'
        _draw_text(cmds, kpi_x + 12, kpi_y + 22, val_txt, size=8.5, bold=True, color=theme['accent'])
        _draw_text(cmds, kpi_x + 12, kpi_y + 10, 'Escala: Decatipos (1-10)', size=8, color=C_SLATE_700)
    elif test_type == 'ipv':
        ipv = payload.get('ipv_indices') or {}
        dgv_dec = ipv.get('dgv_decatipo', '—')
        dgv_pct = ipv.get('dgv', 0)
        _draw_text(cmds, kpi_x + 12, kpi_y + kpi_h - 40, f'DGV: DE {dgv_dec}/10 ({dgv_pct}%)', size=12.0, bold=True, color=C_SLATE_900)
        _draw_text(cmds, kpi_x + 12, kpi_y + 22, f"Receptividad (R): DE {ipv.get('r_decatipo', '—')}/10", size=8.5, bold=True, color=theme['accent'])
        _draw_text(cmds, kpi_x + 12, kpi_y + 10, f"Agresividad (A): DE {ipv.get('a_decatipo', '—')}/10", size=8.5, color=C_SLATE_700)
    else:
        _draw_text(cmds, kpi_x + 12, kpi_y + kpi_h - 40, (attempt.summary_code or '—')[:20], size=12.5, bold=True, color=C_SLATE_900)

    y = card_bottom - 16

    # --- Visual Chart Card (Radar for Personality, Bell Curve for Cognitive) ---
    dimensions = payload.get('dimensions') or []
    if dimensions and len(dimensions) >= 3:
        chart_h = 165.0
        chart_bottom = y - chart_h
        _draw_rect(cmds, margin_x, chart_bottom, content_w, chart_h, fill=C_WHITE, stroke=C_SLATE_200, line_width=0.75)
        if is_cognitive:
            _draw_text(cmds, margin_x + 14, y - 18, 'DISTRIBUCIÓN ESTÁNDAR CI (CURVA NORMAL)', size=9, bold=True, color=theme['header'])
            _draw_bell_curve_chart(
                cmds,
                x=margin_x + 36,
                y=chart_bottom + 24,
                w=content_w - 72,
                h=chart_h - 48,
                estimated_iq=payload.get('estimated_iq'),
                theme=theme,
            )
        else:
            pf16_globals = (payload.get('pf16_profile') or {}).get('global_dimensions') if test_type == 'pf16' else None
            chart_title = (
                'PERFIL DE DIMENSIONES GLOBALES (16PF-5 · DECATIPOS)'
                if pf16_globals
                else 'GRÁFICO DE PERFIL PSICOMÉTRICO'
            )
            _draw_text(cmds, margin_x + 14, y - 18, chart_title, size=9, bold=True, color=theme['header'])
            _draw_radar_chart(
                cmds,
                cx=margin_x + content_w / 2.0,
                cy=chart_bottom + (chart_h - 14.0) / 2.0,
                radius=52.0,
                dimensions=pf16_globals or dimensions,
                theme=theme,
            )
        y = chart_bottom - 16

    # --- Body Layout per Test Type ---

    if test_type == 'raven' and payload.get('raven_profile'):
        rp = payload['raven_profile']
        disc_rows = rp.get('discrepancy_rows') or []

        # 1. Análisis Cuantitativo y Diagnóstico Oficial (Protocolo Raven p. 7-8)
        quant_h = 84.0
        if y - quant_h < 82:
            finish_page()
            start_page()
            y = 724.0
        q_bottom = y - quant_h
        _draw_rect(cmds, margin_x, q_bottom, content_w, quant_h, fill=theme['soft'], stroke=theme['border'], line_width=0.8)
        _draw_rect(cmds, margin_x, q_bottom, 3.5, quant_h, fill=theme['header'])
        _draw_text(cmds, margin_x + 14, y - 16, '1. PROTOCOLO OFICIAL RAVEN · ANÁLISIS CUANTITATIVO Y DIAGNÓSTICO', size=9, bold=True, color=theme['accent'])
        _draw_text(cmds, margin_x + 14, y - 32, f"Puntaje Directo: {rp.get('raw_score', 0)}/{rp.get('total_questions', 20)} (Equiv. {rp.get('score_60', 0)}/60)", size=8.5, bold=True, color=C_SLATE_900)
        _draw_text(cmds, margin_x + 250, y - 32, f"Percentil: P{rp.get('percentile', '—')}   ·   Rango: {rp.get('rank', '—')}", size=8.5, bold=True, color=C_SLATE_900)
        _draw_text(cmds, margin_x + 14, y - 47, f"Diagnóstico de Capacidad Intelectual: {str(rp.get('diagnosis', '')).upper()}", size=8.8, bold=True, color=theme['header'])
        _draw_text(cmds, margin_x + 350, y - 47, f"CI Estimado: {payload.get('estimated_iq', '—')}", size=8.5, bold=True, color=C_SLATE_700)
        cons_color = theme['accent'] if rp.get('is_consistent') else (0.706, 0.325, 0.035)
        _draw_text(cmds, margin_x + 14, y - 63, str(rp.get('consistency_note', ''))[:94], size=8.1, bold=True, color=cons_color)
        _draw_text(cmds, margin_x + 14, y - 75, str(rp.get('baremo_note', ''))[:94], size=7.5, color=C_SLATE_500)
        y = q_bottom - 12

        # 2. Tabla de Consistencia y Discrepancia por Serie (A-E: PS - PE = D)
        if disc_rows:
            row_h = 16.0
            t_h = 36.0 + len(disc_rows) * row_h
            if y - t_h < 82:
                finish_page()
                start_page()
                y = 724.0
            t_bottom = y - t_h
            _draw_rect(cmds, margin_x, t_bottom, content_w, t_h, fill=C_WHITE, stroke=C_SLATE_200, line_width=0.75)
            _draw_text(cmds, margin_x + 14, y - 15, '2. TABLA DE DISCREPANCIA Y CONSISTENCIA POR SERIE (PS - PE = D · LÍMITE +/-2)', size=8.8, bold=True, color=theme['header'])
            hy = y - 29
            _draw_text(cmds, margin_x + 14, hy, 'Serie', size=7.8, bold=True, color=C_SLATE_500)
            _draw_text(cmds, margin_x + 215, hy, 'Aciertos', size=7.8, bold=True, color=C_SLATE_500)
            _draw_text(cmds, margin_x + 280, hy, 'PS (/12)', size=7.8, bold=True, color=C_SLATE_500)
            _draw_text(cmds, margin_x + 335, hy, 'PE (Esp.)', size=7.8, bold=True, color=C_SLATE_500)
            _draw_text(cmds, margin_x + 395, hy, 'D (PS-PE)', size=7.8, bold=True, color=C_SLATE_500)
            _draw_text(cmds, margin_x + 455, hy, 'Estado', size=7.8, bold=True, color=C_SLATE_500)
            ry = hy - 14
            for dr in disc_rows:
                diff = dr.get('discrepancy', 0)
                diff_str = f'+{diff}' if diff > 0 else str(diff)
                st_ok = dr.get('is_valid', True)
                _draw_text(cmds, margin_x + 14, ry, str(dr.get('name', dr.get('series', '')))[:34], size=8.0, color=C_SLATE_900)
                _draw_text(cmds, margin_x + 220, ry, f"{dr.get('correct', 0)}/{dr.get('total', 0)}", size=8.0, color=C_SLATE_700)
                _draw_text(cmds, margin_x + 288, ry, str(dr.get('ps', 0)), size=8.0, bold=True, color=C_SLATE_900)
                _draw_text(cmds, margin_x + 345, ry, str(dr.get('pe', 0)), size=8.0, color=C_SLATE_700)
                _draw_text(cmds, margin_x + 405, ry, diff_str, size=8.0, bold=True, color=theme['accent'] if st_ok else (0.706, 0.325, 0.035))
                _draw_text(cmds, margin_x + 455, ry, 'Aceptable' if st_ok else 'Revisar', size=8.0, bold=True, color=theme['accent'] if st_ok else (0.706, 0.325, 0.035))
                ry -= row_h
            y = t_bottom - 12

        # 3. Análisis Cualitativo por Serie (Educción de relaciones y correlatos)
        _draw_text(cmds, margin_x, y, '3. ANÁLISIS CUALITATIVO POR SERIE (SERIES A - E)', size=9.5, bold=True, color=theme['header'])
        y -= 12
        for d in dimensions:
            name = str(d.get('name', ''))
            score = float(d.get('score', 0) or 0)
            interp = str(d.get('interpretation') or '')
            wrapped = textwrap.wrap(interp, width=88) if interp else []
            box_h = 48.0 + len(wrapped) * 11.5
            if y - box_h < 82:
                finish_page()
                start_page()
                y = 724.0
            box_bottom = y - box_h
            _draw_rect(cmds, margin_x, box_bottom, content_w, box_h, fill=C_WHITE, stroke=C_SLATE_200, line_width=0.75)
            _draw_rect(cmds, margin_x, box_bottom, 3.5, box_h, fill=theme['accent'])
            _draw_text(cmds, margin_x + 14, y - 17, name, size=9.8, bold=True, color=C_SLATE_900)
            _draw_text(cmds, margin_x + content_w - 135, y - 17, f"{d.get('correct', 0)}/{d.get('total', 0)} aciertos · {score:.0f}%", size=8.5, bold=True, color=theme['accent'])
            bar_w = content_w - 28
            _draw_rect(cmds, margin_x + 14, y - 30, bar_w, 5.5, fill=C_SLATE_200)
            fill_w = max(0.0, min(1.0, score / 100.0)) * bar_w
            if fill_w > 0:
                _draw_rect(cmds, margin_x + 14, y - 30, fill_w, 5.5, fill=theme['accent'])
            ty = y - 44
            for wl in wrapped:
                _draw_text(cmds, margin_x + 14, ty, wl, size=8.3, color=C_SLATE_700)
                ty -= 11.5
            y = box_bottom - 8

    elif test_type == 'domino' and payload.get('domino_profile'):
        dp = payload['domino_profile']
        dom_h = 84.0
        if y - dom_h < 82:
            finish_page()
            start_page()
            y = 724.0
        d_bottom = y - dom_h
        _draw_rect(cmds, margin_x, d_bottom, content_w, dom_h, fill=theme['soft'], stroke=theme['border'], line_width=0.8)
        _draw_rect(cmds, margin_x, d_bottom, 3.5, dom_h, fill=theme['header'])
        _draw_text(cmds, margin_x + 14, y - 16, '1. PROTOCOLO OFICIAL DOMINÓ (D-48 / D-70) · FACTOR G Y DIAGNÓSTICO', size=9, bold=True, color=theme['accent'])
        _draw_text(cmds, margin_x + 14, y - 32, f"Puntaje Directo: {dp.get('raw_score', 0)}/{dp.get('total_questions', 24)} (Equiv. {dp.get('score_44', 0)}/44)", size=8.5, bold=True, color=C_SLATE_900)
        _draw_text(cmds, margin_x + 255, y - 32, f"Percentil: Pc {dp.get('percentile', '—')}   ·   Rango: {dp.get('rank', '—')}", size=8.5, bold=True, color=C_SLATE_900)
        _draw_text(cmds, margin_x + 14, y - 47, f"Diagnóstico de Capacidad Intelectual: {str(dp.get('diagnosis', '')).upper()}", size=8.8, bold=True, color=theme['header'])
        _draw_text(cmds, margin_x + 350, y - 47, f"CI Estimado: {payload.get('estimated_iq', '—')}", size=8.5, bold=True, color=C_SLATE_700)
        _draw_text(cmds, margin_x + 14, y - 62, str(dp.get('principles_note', ''))[:94], size=8.1, color=C_SLATE_700)
        _draw_text(cmds, margin_x + 14, y - 75, str(dp.get('baremo_note', ''))[:94], size=7.5, color=C_SLATE_500)
        y = d_bottom - 14

        _draw_text(cmds, margin_x, y, '2. ANÁLISIS POR PRINCIPIO LÓGICO (PROGRESIÓN · SIMETRÍA · MATRICES)', size=9.5, bold=True, color=theme['header'])
        y -= 12
        for d in dimensions:
            name = str(d.get('name', ''))
            score = float(d.get('score', 0) or 0)
            interp = str(d.get('interpretation') or '')
            wrapped = textwrap.wrap(interp, width=88) if interp else []
            box_h = 48.0 + len(wrapped) * 11.5
            if y - box_h < 82:
                finish_page()
                start_page()
                y = 724.0
            box_bottom = y - box_h
            _draw_rect(cmds, margin_x, box_bottom, content_w, box_h, fill=C_WHITE, stroke=C_SLATE_200, line_width=0.75)
            _draw_rect(cmds, margin_x, box_bottom, 3.5, box_h, fill=theme['accent'])
            _draw_text(cmds, margin_x + 14, y - 17, name, size=9.8, bold=True, color=C_SLATE_900)
            _draw_text(cmds, margin_x + content_w - 135, y - 17, f"{d.get('correct', 0)}/{d.get('total', 0)} aciertos · {score:.0f}%", size=8.5, bold=True, color=theme['accent'])
            bar_w = content_w - 28
            _draw_rect(cmds, margin_x + 14, y - 30, bar_w, 5.5, fill=C_SLATE_200)
            fill_w = max(0.0, min(1.0, score / 100.0)) * bar_w
            if fill_w > 0:
                _draw_rect(cmds, margin_x + 14, y - 30, fill_w, 5.5, fill=theme['accent'])
            ty = y - 44
            for wl in wrapped:
                _draw_text(cmds, margin_x + 14, ty, wl, size=8.3, color=C_SLATE_700)
                ty -= 11.5
            y = box_bottom - 8

    elif test_type == 'wonderlic' and payload.get('wonderlic_profile'):
        wp = payload['wonderlic_profile']
        interp_lines = textwrap.wrap(str(wp.get('interpretation') or ''), width=90)
        w_h = 74.0 + len(interp_lines) * 11.0
        if y - w_h < 82:
            finish_page()
            start_page()
            y = 724.0
        w_bottom = y - w_h
        _draw_rect(cmds, margin_x, w_bottom, content_w, w_h, fill=theme['soft'], stroke=theme['border'], line_width=0.8)
        _draw_rect(cmds, margin_x, w_bottom, 3.5, w_h, fill=theme['header'])
        _draw_text(cmds, margin_x + 14, y - 16, '1. PROTOCOLO OFICIAL WONDERLIC (FORMA A · HOJA DE RESULTADOS)', size=9, bold=True, color=theme['accent'])
        _draw_text(cmds, margin_x + 14, y - 32, f"Aciertos: {wp.get('raw_score', 0)}/{wp.get('total_questions', 30)}   ·   Errores: {wp.get('errors_count', 0)}", size=8.5, bold=True, color=C_SLATE_900)
        _draw_text(cmds, margin_x + 255, y - 32, f"Proyección /50: {wp.get('score_50', 0)}   ·   Ajuste edad: {wp.get('age_band', '')}", size=8.3, color=C_SLATE_700)
        _draw_text(cmds, margin_x + 14, y - 47, f"Calificación Corregida: {wp.get('corrected_score', 0)}/50   ·   Diagnóstico (Tabla 3): {str(wp.get('diagnosis', '')).upper()}", size=8.8, bold=True, color=theme['header'])
        wy = y - 62
        for wl in interp_lines:
            _draw_text(cmds, margin_x + 14, wy, wl, size=8.2, color=C_SLATE_700)
            wy -= 11.0
        _draw_text(cmds, margin_x + 14, w_bottom + 8, str(wp.get('baremo_note', ''))[:94], size=7.5, color=C_SLATE_500)
        y = w_bottom - 14

        _draw_text(cmds, margin_x, y, '2. ANÁLISIS POR FACTOR COGNITIVO (LÓGICO · MATEMÁTICO · VERBAL · ATENCIÓN)', size=9.5, bold=True, color=theme['header'])
        y -= 12
        for d in dimensions:
            name = str(d.get('name', ''))
            score = float(d.get('score', 0) or 0)
            interp = str(d.get('interpretation') or '')
            wrapped = textwrap.wrap(interp, width=88) if interp else []
            box_h = 48.0 + len(wrapped) * 11.5
            if y - box_h < 82:
                finish_page()
                start_page()
                y = 724.0
            box_bottom = y - box_h
            _draw_rect(cmds, margin_x, box_bottom, content_w, box_h, fill=C_WHITE, stroke=C_SLATE_200, line_width=0.75)
            _draw_rect(cmds, margin_x, box_bottom, 3.5, box_h, fill=theme['accent'])
            _draw_text(cmds, margin_x + 14, y - 17, name, size=9.8, bold=True, color=C_SLATE_900)
            _draw_text(cmds, margin_x + content_w - 135, y - 17, f"{d.get('correct', 0)}/{d.get('total', 0)} aciertos · {score:.0f}%", size=8.5, bold=True, color=theme['accent'])
            bar_w = content_w - 28
            _draw_rect(cmds, margin_x + 14, y - 30, bar_w, 5.5, fill=C_SLATE_200)
            fill_w = max(0.0, min(1.0, score / 100.0)) * bar_w
            if fill_w > 0:
                _draw_rect(cmds, margin_x + 14, y - 30, fill_w, 5.5, fill=theme['accent'])
            ty = y - 44
            for wl in wrapped:
                _draw_text(cmds, margin_x + 14, ty, wl, size=8.3, color=C_SLATE_700)
                ty -= 11.5
            y = box_bottom - 8

    elif test_type == 'terman' and payload.get('terman_profile'):
        tp = payload['terman_profile']
        series_rows = tp.get('series_rows') or []

        # 1. Protocolo Oficial Terman-Merrill (CI, Rango, Diagnóstico y Capacidad de Aprendizaje)
        t_h = 80.0
        if y - t_h < 82:
            finish_page()
            start_page()
            y = 724.0
        t_bottom = y - t_h
        _draw_rect(cmds, margin_x, t_bottom, content_w, t_h, fill=theme['soft'], stroke=theme['border'], line_width=0.8)
        _draw_rect(cmds, margin_x, t_bottom, 3.5, t_h, fill=theme['header'])
        _draw_text(cmds, margin_x + 14, y - 16, '1. PROTOCOLO OFICIAL TERMAN-MERRILL · CI Y DIAGNÓSTICO', size=9, bold=True, color=theme['accent'])
        _draw_text(cmds, margin_x + 14, y - 32, f"Puntaje: {tp.get('raw_score', 0)}/{tp.get('total_questions', 40)} (Equiv. {tp.get('score_207', 0)}/207)", size=8.5, bold=True, color=C_SLATE_900)
        _draw_text(cmds, margin_x + 255, y - 32, f"CI Terman: {tp.get('terman_ci', '—')}   ·   Rango: {tp.get('rank', '—')}", size=8.5, bold=True, color=C_SLATE_900)
        _draw_text(cmds, margin_x + 14, y - 47, f"Diagnóstico: {str(tp.get('diagnosis', '')).upper()}", size=8.8, bold=True, color=theme['header'])
        _draw_text(cmds, margin_x + 255, y - 47, f"Capacidad de aprendizaje: {tp.get('learning_capacity', '—')}", size=8.4, bold=True, color=C_SLATE_700)
        _draw_text(cmds, margin_x + 14, t_bottom + 9, str(tp.get('baremo_note', ''))[:94], size=7.5, color=C_SLATE_500)
        y = t_bottom - 12

        # 2. Gráfica de Rendimiento Individual (10 Series: M.B. a M.A.)
        if series_rows:
            row_h = 15.0
            g_h = 38.0 + len(series_rows) * row_h
            if y - g_h < 82:
                finish_page()
                start_page()
                y = 724.0
            g_bottom = y - g_h
            _draw_rect(cmds, margin_x, g_bottom, content_w, g_h, fill=C_WHITE, stroke=C_SLATE_200, line_width=0.75)
            _draw_text(cmds, margin_x + 14, y - 16, '2. GRÁFICA DE RENDIMIENTO INDIVIDUAL (10 SERIES · M.B. A M.A.)', size=9, bold=True, color=theme['header'])
            col_ac_x = margin_x + 180
            col_nv_x = margin_x + 230
            grid_x = margin_x + 280
            grid_w = content_w - 294
            hy = y - 30
            _draw_text(cmds, margin_x + 14, hy, 'Serie', size=7.8, bold=True, color=C_SLATE_500)
            _draw_text(cmds, col_ac_x, hy, 'Aciertos', size=7.8, bold=True, color=C_SLATE_500)
            _draw_text(cmds, col_nv_x, hy, 'Nivel', size=7.8, bold=True, color=C_SLATE_500)

            tier_labels = ['M.B.', 'B', 'P.B.', 'P', 'P.A.', 'A', 'M.A.']
            # Shade average zone P.B. .. P.A.
            norm_gx = grid_x + (2.0 / 6.0) * grid_w
            norm_gw = (2.0 / 6.0) * grid_w
            _draw_rect(cmds, norm_gx, g_bottom + 6, norm_gw, g_h - 38, fill=theme['soft'])
            for t_idx, t_lbl in enumerate(tier_labels):
                tx = grid_x + (t_idx / 6.0) * grid_w
                _draw_text(cmds, tx - 6, hy, t_lbl, size=7.3, bold=True, color=C_SLATE_500)
                cmds.append(f'0.35 w {_rgb_stroke(C_SLATE_200)} {tx:.1f} {g_bottom + 6:.1f} m {tx:.1f} {hy - 3:.1f} l S')

            pts = []
            ry = hy - 14
            for sr in series_rows:
                _draw_text(cmds, margin_x + 14, ry, str(sr.get('name', ''))[:28], size=8.0, color=C_SLATE_900)
                _draw_text(cmds, col_ac_x, ry, f"{sr.get('correct', 0)}/{sr.get('total', 0)}", size=7.8, color=C_SLATE_700)
                _draw_text(cmds, col_nv_x, ry, str(sr.get('level_code', 'P')), size=8.0, bold=True, color=theme['accent'])
                lvl_idx = max(1, min(7, int(sr.get('level_index', 4))))
                px = grid_x + ((lvl_idx - 1) / 6.0) * grid_w
                py = ry + 3.0
                pts.append((px, py))
                ry -= row_h

            if len(pts) >= 2:
                path_cmds = [f'{pts[0][0]:.1f} {pts[0][1]:.1f} m'] + [f'{px:.1f} {py:.1f} l' for px, py in pts[1:]]
                cmds.append(f'1.30 w {_rgb_stroke(theme["accent"])} ' + ' '.join(path_cmds) + ' S')
            for px, py in pts:
                _draw_rect(cmds, px - 2.5, py - 2.5, 5.0, 5.0, fill=theme['header'])

            y = g_bottom - 14

        # 3. Interpretación por Series (I - X)
        _draw_text(cmds, margin_x, y, '3. INTERPRETACIÓN POR SERIES (I - X)', size=9.5, bold=True, color=theme['header'])
        y -= 12
        for d in dimensions:
            name = str(d.get('name', ''))
            score = float(d.get('score', 0) or 0)
            lvl_code = str(d.get('terman_level') or '')
            lvl_name = str(d.get('terman_level_name') or '')
            interp = str(d.get('interpretation') or '')
            wrapped = textwrap.wrap(interp, width=88) if interp else []
            box_h = 48.0 + len(wrapped) * 11.5
            if y - box_h < 82:
                finish_page()
                start_page()
                y = 724.0
            box_bottom = y - box_h
            _draw_rect(cmds, margin_x, box_bottom, content_w, box_h, fill=C_WHITE, stroke=C_SLATE_200, line_width=0.75)
            _draw_rect(cmds, margin_x, box_bottom, 3.5, box_h, fill=theme['accent'])
            _draw_text(cmds, margin_x + 14, y - 17, name, size=9.8, bold=True, color=C_SLATE_900)
            _draw_text(cmds, margin_x + content_w - 155, y - 17, f"{lvl_code} ({lvl_name}) · {score:.0f}%", size=8.3, bold=True, color=theme['accent'])
            bar_w = content_w - 28
            _draw_rect(cmds, margin_x + 14, y - 30, bar_w, 5.5, fill=C_SLATE_200)
            fill_w = max(0.0, min(1.0, score / 100.0)) * bar_w
            if fill_w > 0:
                _draw_rect(cmds, margin_x + 14, y - 30, fill_w, 5.5, fill=theme['accent'])
            ty = y - 44
            for wl in wrapped:
                _draw_text(cmds, margin_x + 14, ty, wl, size=8.3, color=C_SLATE_700)
                ty -= 11.5
            y = box_bottom - 8

    elif is_cognitive and dimensions:
        # 2-column Cognitive Grid Design for CI / Raven / Dominó / Wonderlic / Terman
        _draw_text(cmds, margin_x, y, 'PERFIL POR ÁREA COGNITIVA', size=9.5, bold=True, color=theme['header'])
        y -= 12
        col_gap = 12.0
        col_w = (content_w - col_gap) / 2.0

        for idx in range(0, len(dimensions), 2):
            pair = dimensions[idx:idx + 2]
            row_heights = []
            wrapped_list = []
            for d in pair:
                wlines = textwrap.wrap(str(d.get('interpretation') or ''), width=42)
                wrapped_list.append(wlines)
                row_heights.append(54.0 + len(wlines) * 11.5)
            box_h = max(row_heights)

            if y - box_h < 82:
                finish_page()
                start_page()
                y = 724.0

            box_bottom = y - box_h
            for col_idx, d in enumerate(pair):
                bx = margin_x + col_idx * (col_w + col_gap)
                score = float(d.get('score', 0) or 0)
                _draw_rect(cmds, bx, box_bottom, col_w, box_h, fill=C_WHITE, stroke=C_SLATE_200, line_width=0.75)
                _draw_rect(cmds, bx, y - 3, col_w, 3, fill=theme['accent'])
                _draw_text(cmds, bx + 12, y - 20, str(d.get('name', ''))[:30], size=9.5, bold=True, color=C_SLATE_900)
                _draw_text(cmds, bx + col_w - 64, y - 20, f'{score:.1f}%', size=10, bold=True, color=theme['accent'])

                bar_w = col_w - 24
                _draw_rect(cmds, bx + 12, y - 33, bar_w, 5.5, fill=C_SLATE_200)
                fill_w = max(0.0, min(1.0, score / 100.0)) * bar_w
                if fill_w > 0:
                    _draw_rect(cmds, bx + 12, y - 33, fill_w, 5.5, fill=theme['accent'])

                ty = y - 47
                for wl in wrapped_list[col_idx]:
                    _draw_text(cmds, bx + 12, ty, wl, size=8.2, color=C_SLATE_700)
                    ty -= 11.5

            y = box_bottom - 12

    elif test_type == 'cleaver' and dimensions:
        # Cleaver-specific T (Diario), M (Motivación), L (Bajo Presión), Validez y Combinación
        cp = payload.get('cleaver_profile') or {}
        combo = cp.get('combination')
        meta_lines = []
        if combo:
            meta_lines.append(f"Combinación Básica: {combo['name']} ({combo['pair']}) — {combo['description']}")
        if cp.get('red_flag'):
            meta_lines.append(cp['red_flag'])
        if cp.get('masks'):
            meta_lines.append('Máscaras adaptativas (M vs L >= 20%): ' + ' · '.join(cp['masks']))

        if meta_lines:
            wrapped_meta = []
            for ml in meta_lines:
                wrapped_meta.extend(textwrap.wrap(ml, width=88))
            m_box_h = 28.0 + len(wrapped_meta) * 11.5
            if y - m_box_h < 82:
                finish_page()
                start_page()
                y = 724.0
            m_bottom = y - m_box_h
            _draw_rect(cmds, margin_x, m_bottom, content_w, m_box_h, fill=theme['soft'], stroke=theme['border'], line_width=0.8)
            _draw_text(cmds, margin_x + 14, y - 16, 'DIAGNÓSTICO TÉCNICO CLEAVER (T · M · L)', size=9, bold=True, color=theme['accent'])
            my = y - 30
            for wl in wrapped_meta:
                _draw_text(cmds, margin_x + 14, my, wl, size=8.3, color=C_SLATE_900)
                my -= 11.5
            y = m_bottom - 12

        _draw_text(cmds, margin_x, y, 'PERFIL POR FACTOR (DIARIO T · MOTIVACIÓN M · BAJO PRESIÓN L)', size=9.5, bold=True, color=theme['header'])
        y -= 12
        for d in dimensions:
            name = str(d.get('name', ''))
            score = float(d.get('score', 0) or 0)
            interp = str(d.get('interpretation') or '')
            wrapped = textwrap.wrap(interp, width=88) if interp else []
            box_h = 58.0 + len(wrapped) * 11.5
            if y - box_h < 82:
                finish_page()
                start_page()
                y = 724.0
            box_bottom = y - box_h
            _draw_rect(cmds, margin_x, box_bottom, content_w, box_h, fill=C_WHITE, stroke=C_SLATE_200, line_width=0.75)
            _draw_rect(cmds, margin_x, box_bottom, 3.5, box_h, fill=theme['accent'])
            _draw_text(cmds, margin_x + 14, y - 18, name, size=10, bold=True, color=C_SLATE_900)
            _draw_text(
                cmds,
                margin_x + content_w - 230,
                y - 18,
                f"T: {score:.1f}%   M: {d.get('m_pct', 0)}% ({d.get('most', 0)}+)   L: {d.get('l_pct', 0)}% ({d.get('least', 0)}-)",
                size=8.2,
                bold=True,
                color=theme['accent'],
            )
            bar_w = content_w - 28
            _draw_rect(cmds, margin_x + 14, y - 30, bar_w, 6, fill=C_SLATE_200)
            fill_w = max(0.0, min(1.0, score / 100.0)) * bar_w
            if fill_w > 0:
                _draw_rect(cmds, margin_x + 14, y - 30, fill_w, 6, fill=theme['accent'])
            ty = y - 45
            for wl in wrapped:
                _draw_text(cmds, margin_x + 14, ty, wl, size=8.4, color=C_SLATE_700)
                ty -= 11.5
            y = box_bottom - 9

    elif test_type == 'pf16' and dimensions:
        pf16 = payload.get('pf16_profile') or {}
        response_styles = pf16.get('response_styles') or []
        global_dims = pf16.get('global_dimensions') or []

        # 1. Estilos de respuesta (MI, IN, AQ) - Orden recomendado por el COP
        if response_styles:
            style_lines = []
            for st in response_styles:
                style_lines.append((
                    f"{st['code']} · {st['name']}: DE {st['decatipo']}/10 — {st['level']}",
                    textwrap.wrap(str(st.get('interpretation') or ''), width=86),
                    st.get('status') == 'warning',
                ))
            rs_h = 26.0 + sum(14.0 + len(w) * 10.5 for _, w, _ in style_lines)
            if y - rs_h < 82:
                finish_page()
                start_page()
                y = 724.0
            rs_bottom = y - rs_h
            _draw_rect(cmds, margin_x, rs_bottom, content_w, rs_h, fill=theme['soft'], stroke=theme['border'], line_width=0.8)
            _draw_text(cmds, margin_x + 14, y - 16, '1. ESTILOS DE RESPUESTA (VALIDEZ DEL PROTOCOLO · MI / IN / AQ)', size=9, bold=True, color=theme['accent'])
            sy = y - 31
            for hdr, wlines, is_warn in style_lines:
                _draw_text(cmds, margin_x + 14, sy, hdr, size=8.6, bold=True, color=(0.706, 0.325, 0.035) if is_warn else C_SLATE_900)
                sy -= 12.0
                for wl in wlines:
                    _draw_text(cmds, margin_x + 22, sy, wl, size=8.1, color=C_SLATE_700)
                    sy -= 10.5
                sy -= 2.0
            y = rs_bottom - 14

        # 2. Dimensiones globales (Factores de segundo orden)
        if global_dims:
            _draw_text(cmds, margin_x, y, '2. DIMENSIONES GLOBALES (FACTORES DE SEGUNDO ORDEN · DECATIPOS 1-10)', size=9.5, bold=True, color=theme['header'])
            y -= 12
            for gd in global_dims:
                dec = gd.get('decatipo', 5)
                interp = str(gd.get('interpretation') or '')
                wrapped = textwrap.wrap(interp, width=88) if interp else []
                box_h = 52.0 + len(wrapped) * 11.5
                if y - box_h < 82:
                    finish_page()
                    start_page()
                    y = 724.0
                box_bottom = y - box_h
                _draw_rect(cmds, margin_x, box_bottom, content_w, box_h, fill=C_WHITE, stroke=C_SLATE_200, line_width=0.75)
                _draw_rect(cmds, margin_x, box_bottom, 3.5, box_h, fill=theme['header'])
                _draw_text(cmds, margin_x + 14, y - 17, f"{gd.get('code', '')} · {gd.get('name', '')}", size=10, bold=True, color=C_SLATE_900)
                _draw_text(cmds, margin_x + content_w - 145, y - 17, f"DE {dec}/10  ·  {gd.get('level', '')}", size=8.6, bold=True, color=theme['accent'])
                _draw_decatipo_bar(
                    cmds,
                    x=margin_x + 14,
                    y=y - 33,
                    w=content_w - 28,
                    decatipo=gd.get('decatipo_exact', dec),
                    low_pole=str(gd.get('low_pole', '')),
                    high_pole=str(gd.get('high_pole', '')),
                    theme=theme,
                )
                ty = y - 47
                for wl in wrapped:
                    _draw_text(cmds, margin_x + 14, ty, wl, size=8.4, color=C_SLATE_700)
                    ty -= 11.5
                y = box_bottom - 9
            y -= 5

        # 3. 16 Rasgos de primer orden (Escalas primarias)
        _draw_text(cmds, margin_x, y, '3. RASGOS DE PRIMER ORDEN (16 ESCALAS PRIMARIAS · DECATIPOS 1-10)', size=9.5, bold=True, color=theme['header'])
        y -= 12
        for d in dimensions:
            code = str(d.get('code', ''))
            name = str(d.get('name', ''))
            dec = d.get('decatipo', 5)
            level = str(d.get('level', ''))
            interp = str(d.get('interpretation') or '')
            wrapped = textwrap.wrap(interp, width=88) if interp else []
            box_h = 52.0 + len(wrapped) * 11.5
            if y - box_h < 82:
                finish_page()
                start_page()
                y = 724.0
            box_bottom = y - box_h
            _draw_rect(cmds, margin_x, box_bottom, content_w, box_h, fill=C_WHITE, stroke=C_SLATE_200, line_width=0.75)
            _draw_rect(cmds, margin_x, box_bottom, 3.5, box_h, fill=theme['accent'])
            _draw_text(cmds, margin_x + 14, y - 17, f'{code} · {name}', size=9.8, bold=True, color=C_SLATE_900)
            _draw_text(cmds, margin_x + content_w - 145, y - 17, f'DE {dec}/10  ·  {level}', size=8.5, bold=True, color=theme['accent'])
            _draw_decatipo_bar(
                cmds,
                x=margin_x + 14,
                y=y - 33,
                w=content_w - 28,
                decatipo=d.get('decatipo_exact', dec),
                low_pole=str(d.get('low_pole', '')),
                high_pole=str(d.get('high_pole', '')),
                theme=theme,
            )
            ty = y - 47
            for wl in wrapped:
                _draw_text(cmds, margin_x + 14, ty, wl, size=8.3, color=C_SLATE_700)
                ty -= 11.5
            y = box_bottom - 8

        # Nota psicométrica de baremación (COP / TEA Ediciones)
        note_lines = textwrap.wrap(
            'Referencia psicométrica: 16PF-5 (R. B. Cattell, A. K. S. Cattell y H. E. P. Cattell; adapt. española '
            'N. Seisdedos Cubero, TEA Ediciones). Escala normalizada en decatipos (media = 5,5; DT = 2,0; '
            'rango medio: 4-7; apuntamientos: 1-3 y 8-10).',
            width=92,
        )
        n_h = 18.0 + len(note_lines) * 10.5
        if y - n_h < 82:
            finish_page()
            start_page()
            y = 724.0
        n_bottom = y - n_h
        _draw_rect(cmds, margin_x, n_bottom, content_w, n_h, fill=C_SLATE_50, stroke=C_SLATE_200, line_width=0.6)
        ny = y - 13
        for nl in note_lines:
            _draw_text(cmds, margin_x + 12, ny, nl, size=7.8, color=C_SLATE_500)
            ny -= 10.5

    elif test_type == 'ipv' and dimensions:
        ipv = payload.get('ipv_indices') or {}
        gen_dims = ipv.get('general_dimensions') or []

        # 1. Dimensiones generales (DGV, R, A) - Orden oficial del manual IPV
        if gen_dims:
            _draw_text(cmds, margin_x, y, '1. DIMENSIONES GENERALES (DGV · RECEPTIVIDAD R · AGRESIVIDAD A)', size=9.5, bold=True, color=theme['header'])
            y -= 12
            for gd in gen_dims:
                dec = gd.get('decatipo', 5)
                score = float(gd.get('score', 0) or 0)
                interp = str(gd.get('interpretation') or '')
                wrapped = textwrap.wrap(interp, width=88) if interp else []
                box_h = 52.0 + len(wrapped) * 11.5
                if y - box_h < 82:
                    finish_page()
                    start_page()
                    y = 724.0
                box_bottom = y - box_h
                _draw_rect(cmds, margin_x, box_bottom, content_w, box_h, fill=theme['soft'], stroke=theme['border'], line_width=0.8)
                _draw_rect(cmds, margin_x, box_bottom, 3.5, box_h, fill=theme['header'])
                _draw_text(cmds, margin_x + 14, y - 17, f"{gd.get('code', '')} · {gd.get('name', '')}", size=10, bold=True, color=C_SLATE_900)
                _draw_text(cmds, margin_x + content_w - 175, y - 17, f"DE {dec}/10  ·  PN {score:.1f}%  ·  {gd.get('level', '')}", size=8.3, bold=True, color=theme['accent'])
                _draw_decatipo_bar(
                    cmds,
                    x=margin_x + 14,
                    y=y - 33,
                    w=content_w - 28,
                    decatipo=gd.get('decatipo_exact', dec),
                    low_pole=str(gd.get('formula', 'DE 1 (Bajo)')),
                    high_pole='DE 10 (Alto)',
                    theme=theme,
                )
                ty = y - 47
                for wl in wrapped:
                    _draw_text(cmds, margin_x + 14, ty, wl, size=8.4, color=C_SLATE_700)
                    ty -= 11.5
                y = box_bottom - 9
            y -= 4

        # 2. Gráfica del Perfil de Resultados (Hoja oficial IPV: DGV, R, A + I-IX en Decatipos 1-10)
        profile_rows = [
            {'label': f"{gd.get('code', '')} · {gd.get('name', '')}"[:28], 'pn': gd.get('score', 0), 'pe': gd.get('decatipo', 5)}
            for gd in gen_dims
        ] + [
            {'label': str(d.get('name', ''))[:28], 'pn': d.get('score', 0), 'pe': d.get('decatipo', 5)}
            for d in dimensions
        ]
        row_h = 15.0
        tbl_h = 38.0 + len(profile_rows) * row_h
        if y - tbl_h < 82:
            finish_page()
            start_page()
            y = 724.0
        tbl_bottom = y - tbl_h
        _draw_rect(cmds, margin_x, tbl_bottom, content_w, tbl_h, fill=C_WHITE, stroke=C_SLATE_200, line_width=0.75)
        _draw_text(cmds, margin_x + 14, y - 16, '2. GRÁFICA DEL PERFIL DE RESULTADOS (PN % · PE EN DECATIPOS 1-10)', size=9, bold=True, color=theme['header'])
        col_pn_x = margin_x + 178
        col_pe_x = margin_x + 225
        grid_x = margin_x + 270
        grid_w = content_w - 284
        # Header row 1..10
        hy = y - 30
        _draw_text(cmds, margin_x + 14, hy, 'Escala', size=7.8, bold=True, color=C_SLATE_500)
        _draw_text(cmds, col_pn_x, hy, 'PN', size=7.8, bold=True, color=C_SLATE_500)
        _draw_text(cmds, col_pe_x, hy, 'PE', size=7.8, bold=True, color=C_SLATE_500)
        # Shaded normative zone (4..7)
        norm_gx = grid_x + (3.0 / 9.0) * grid_w
        norm_gw = (3.0 / 9.0) * grid_w
        _draw_rect(cmds, norm_gx, tbl_bottom + 6, norm_gw, tbl_h - 38, fill=theme['soft'])
        for dec_tick in range(1, 11):
            tx = grid_x + ((dec_tick - 1) / 9.0) * grid_w
            _draw_text(cmds, tx - 3, hy, str(dec_tick), size=7.5, bold=True, color=C_SLATE_500)
            cmds.append(f'0.35 w {_rgb_stroke(C_SLATE_200)} {tx:.1f} {tbl_bottom + 6:.1f} m {tx:.1f} {hy - 3:.1f} l S')

        pts = []
        ry = hy - 14
        for idx_r, pr in enumerate(profile_rows):
            if idx_r == len(gen_dims):
                cmds.append(f'0.65 w {_rgb_stroke(theme["border"])} {margin_x + 10:.1f} {ry + 10:.1f} m {margin_x + content_w - 10:.1f} {ry + 10:.1f} l S')
            _draw_text(cmds, margin_x + 14, ry, pr['label'], size=8.0, bold=(idx_r < len(gen_dims)), color=C_SLATE_900)
            _draw_text(cmds, col_pn_x, ry, f"{float(pr['pn']):.0f}%", size=7.8, color=C_SLATE_700)
            _draw_text(cmds, col_pe_x, ry, f"{int(pr['pe'])}", size=8.0, bold=True, color=theme['accent'])
            px = grid_x + ((max(1, min(10, int(pr['pe']))) - 1) / 9.0) * grid_w
            py = ry + 3.0
            pts.append((px, py))
            ry -= row_h

        # Connect profile points with line
        if len(pts) >= 2:
            path_cmds = [f'{pts[0][0]:.1f} {pts[0][1]:.1f} m'] + [f'{px:.1f} {py:.1f} l' for px, py in pts[1:]]
            cmds.append(f'1.30 w {_rgb_stroke(theme["accent"])} ' + ' '.join(path_cmds) + ' S')
        for px, py in pts:
            _draw_rect(cmds, px - 2.5, py - 2.5, 5.0, 5.0, fill=theme['header'])

        y = tbl_bottom - 14

        # 3. Detalle de los 9 rasgos de personalidad (I - IX)
        _draw_text(cmds, margin_x, y, '3. DETALLE DE LOS 9 RASGOS DE PERSONALIDAD (ESCALAS I - IX)', size=9.5, bold=True, color=theme['header'])
        y -= 12
        for d in dimensions:
            name = str(d.get('name', ''))
            group_lbl = str(d.get('short_label', ''))
            dec = d.get('decatipo', 5)
            score = float(d.get('score', 0) or 0)
            level = str(d.get('level', ''))
            interp = str(d.get('interpretation') or '')
            wrapped = textwrap.wrap(interp, width=88) if interp else []
            box_h = 50.0 + len(wrapped) * 11.5
            if y - box_h < 82:
                finish_page()
                start_page()
                y = 724.0
            box_bottom = y - box_h
            _draw_rect(cmds, margin_x, box_bottom, content_w, box_h, fill=C_WHITE, stroke=C_SLATE_200, line_width=0.75)
            _draw_rect(cmds, margin_x, box_bottom, 3.5, box_h, fill=theme['accent'])
            _draw_text(cmds, margin_x + 14, y - 17, f'{name}   ({group_lbl})', size=9.6, bold=True, color=C_SLATE_900)
            _draw_text(cmds, margin_x + content_w - 155, y - 17, f'DE {dec}/10  ·  {score:.0f}%  ·  {level}', size=8.3, bold=True, color=theme['accent'])
            bar_w = content_w - 28
            _draw_rect(cmds, margin_x + 14, y - 30, bar_w, 5.5, fill=C_SLATE_200)
            fill_w = max(0.0, min(1.0, score / 100.0)) * bar_w
            if fill_w > 0:
                _draw_rect(cmds, margin_x + 14, y - 30, fill_w, 5.5, fill=theme['accent'])
            ty = y - 44
            for wl in wrapped:
                _draw_text(cmds, margin_x + 14, ty, wl, size=8.3, color=C_SLATE_700)
                ty -= 11.5
            y = box_bottom - 8

        # Nota técnica IPV
        note_lines = textwrap.wrap(
            'Referencia psicométrica: IPV - Inventario de Personalidad para Vendedores (Les Editions du Centre de '
            'Psychologie Appliquée, 1977; adapt. TEA Ediciones y Manual Moderno, 2001). Escala estándar (PE) en '
            'decatipos (1-10; media = 5,5; D.E. = 2,0; rango promedio: 4-7).',
            width=92,
        )
        n_h = 18.0 + len(note_lines) * 10.5
        if y - n_h < 82:
            finish_page()
            start_page()
            y = 724.0
        n_bottom = y - n_h
        _draw_rect(cmds, margin_x, n_bottom, content_w, n_h, fill=C_SLATE_50, stroke=C_SLATE_200, line_width=0.6)
        ny = y - 13
        for nl in note_lines:
            _draw_text(cmds, margin_x + 12, ny, nl, size=7.8, color=C_SLATE_500)
            ny -= 10.5

    elif dimensions:
        section_titles = {
            'big_five': 'DIMENSIONES, FACETAS Y VALIDEZ (MASK-5 / BIG FIVE)',
            'riasec': 'INTERESES VOCACIONALES (MODELO RIASEC / IPP)',
            'disc': 'CUADRANTES CONDUCTUALES (MODELO DISC)',
            'pf16': 'FACTORES PRIMARIOS DE PERSONALIDAD (16PF-5)',
            'ipv': 'PERFIL COMERCIAL Y DIMENSIONES (IPV)',
        }
        section_title = section_titles.get(test_type, 'DIMENSIONES EVALUADAS')
        _draw_text(cmds, margin_x, y, section_title, size=9.5, bold=True, color=theme['header'])
        y -= 12

        for rank, d in enumerate(dimensions, start=1):
            name = str(d.get('name', ''))
            score = float(d.get('score', 0) or 0)
            level = str(d.get('level', ''))
            interp = str(d.get('interpretation') or '')
            wrapped = textwrap.wrap(interp, width=88) if interp else []

            box_h = 48.0 + len(wrapped) * 11.5
            if y - box_h < 82:
                finish_page()
                start_page()
                y = 724.0

            box_bottom = y - box_h
            _draw_rect(cmds, margin_x, box_bottom, content_w, box_h, fill=C_WHITE, stroke=C_SLATE_200, line_width=0.75)
            # Left clinical stripe
            _draw_rect(cmds, margin_x, box_bottom, 3.5, box_h, fill=theme['accent'])

            title_prefix = f'#{rank}  ' if test_type == 'riasec' else ''
            right_label = (
                f"M:{d.get('most', 0)}+ / L:{d.get('least', 0)}- · {score:.1f}%"
                if test_type == 'disc'
                else f'{level}  ·  {score:.1f}%'
            )
            _draw_text(cmds, margin_x + 14, y - 18, f'{title_prefix}{name}', size=10, bold=True, color=C_SLATE_900)
            _draw_text(cmds, margin_x + content_w - 130, y - 18, right_label, size=8.8, bold=True, color=theme['accent'])

            bar_w = content_w - 28
            _draw_rect(cmds, margin_x + 14, y - 30, bar_w, 6, fill=C_SLATE_200)
            fill_w = max(0.0, min(1.0, score / 100.0)) * bar_w
            if fill_w > 0:
                _draw_rect(cmds, margin_x + 14, y - 30, fill_w, 6, fill=theme['accent'])

            ty = y - 44
            for wl in wrapped:
                _draw_text(cmds, margin_x + 14, ty, wl, size=8.5, color=C_SLATE_700)
                ty -= 11.5

            y = box_bottom - 9

    # Recommended careers panel (RIASEC)
    careers = payload.get('recommended_careers') or []
    if careers:
        career_lines = textwrap.wrap(', '.join(str(c) for c in careers), width=86)
        c_box_h = 34.0 + len(career_lines) * 12.0
        if y - c_box_h < 82:
            finish_page()
            start_page()
            y = 724.0
        c_bottom = y - c_box_h
        _draw_rect(cmds, margin_x, c_bottom, content_w, c_box_h, fill=theme['soft'], stroke=theme['border'], line_width=0.8)
        _draw_text(cmds, margin_x + 14, y - 16, 'ÁREAS PROFESIONALES RECOMENDADAS', size=9, bold=True, color=theme['accent'])
        cy = y - 30
        for cl in career_lines:
            _draw_text(cmds, margin_x + 14, cy, cl, size=8.8, color=C_SLATE_900)
            cy -= 12

    finish_page()

    # Add page numbers ("Página X de Y")
    total_pages = len(pages)
    for page_idx, page_cmds in enumerate(pages, start=1):
        _draw_text(page_cmds, 515, 28, f'Página {page_idx} de {total_pages}', size=7.8, color=C_SLATE_500)

    return _build_pdf_from_pages(pages)
