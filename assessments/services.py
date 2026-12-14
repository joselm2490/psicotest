from collections import defaultdict

from django.utils import timezone

from .models import Answer, Assessment, TestAttempt


def _band_for_percentage(score: float) -> str:
    if score >= 70:
        return 'Alto'
    if score >= 40:
        return 'Moderado'
    return 'Bajo'


def _pick_interpretation(dimension, score: float) -> str:
    if score >= 70:
        return dimension.high_interpretation or dimension.description
    if score >= 40:
        return dimension.mid_interpretation or dimension.description
    return dimension.low_interpretation or dimension.description


def _iq_band(iq_score: int) -> tuple[str, str]:
    if iq_score >= 130:
        return (
            'Muy superior',
            'Tu desempeño refleja una capacidad sobresaliente para identificar patrones abstractos, resolver problemas complejos y razonar con rapidez.',
        )
    if iq_score >= 115:
        return (
            'Superior al promedio',
            'Demuestras una sólida agilidad analítica y lógica por encima de la media en secuencias, deducción y razonamiento verbal.',
        )
    if iq_score >= 95:
        return (
            'Promedio',
            'Tu rendimiento se ubica dentro del rango típico esperado, con un equilibrio funcional entre análisis lógico y comprensión verbal.',
        )
    return (
        'En desarrollo',
        'Algunos reactivos lógicos o numéricos presentaron mayor dificultad; practicar secuencias y deducción puede potenciar rápidamente tu puntaje.',
    )


def score_attempt(attempt: TestAttempt, duration_seconds: int | None = None) -> TestAttempt:
    """Compute dimension scores, summary metrics, and interpretations for a TestAttempt."""
    assessment = attempt.assessment
    answers = list(
        attempt.answers.select_related('question', 'question__dimension', 'selected_choice')
        .order_by('question__order')
    )
    dimensions = list(assessment.dimensions.all())

    cognitive_types = {
        Assessment.TestType.IQ,
        Assessment.TestType.RAVEN,
        Assessment.TestType.DOMINO,
        Assessment.TestType.WONDERLIC,
        Assessment.TestType.TERMAN,
    }
    if assessment.test_type in cognitive_types:
        candidate_age = None
        if attempt.user_id:
            profile = getattr(attempt.user, 'profile', None)
            birth_date = getattr(profile, 'birth_date', None) if profile else None
            if birth_date:
                today = timezone.localdate()
                candidate_age = today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))
        payload, summary_score, summary_code = _score_iq(
            dimensions,
            answers,
            is_raven=(assessment.test_type == Assessment.TestType.RAVEN),
            is_domino=(assessment.test_type == Assessment.TestType.DOMINO),
            is_wonderlic=(assessment.test_type == Assessment.TestType.WONDERLIC),
            is_terman=(assessment.test_type == Assessment.TestType.TERMAN),
            candidate_age=candidate_age,
        )
    elif assessment.test_type == Assessment.TestType.BIG_FIVE:
        payload, summary_score, summary_code = _score_likert_profile(
            dimensions, answers, is_riasec=False
        )
    elif assessment.test_type == Assessment.TestType.RIASEC:
        payload, summary_score, summary_code = _score_likert_profile(
            dimensions, answers, is_riasec=True
        )
    elif assessment.test_type in (Assessment.TestType.PF16, Assessment.TestType.IPV):
        payload, summary_score, summary_code = _score_trichotomous(
            dimensions,
            answers,
            is_ipv=(assessment.test_type == Assessment.TestType.IPV),
            is_pf16=(assessment.test_type == Assessment.TestType.PF16),
        )
    elif assessment.test_type in (Assessment.TestType.DISC, Assessment.TestType.CLEAVER):
        payload, summary_score, summary_code = _score_forced_choice_disc(
            dimensions, answers, is_cleaver=(assessment.test_type == Assessment.TestType.CLEAVER)
        )
    elif assessment.test_type == Assessment.TestType.LUSCHER:
        payload, summary_score, summary_code = _score_luscher(dimensions, answers)
    else:
        payload, summary_score, summary_code = _score_projective(dimensions, answers, assessment)

    attempt.completed_at = timezone.now()
    if duration_seconds is not None:
        attempt.duration_seconds = max(0, duration_seconds)
    attempt.summary_score = summary_score
    attempt.summary_code = summary_code
    attempt.results_payload = payload
    attempt.save()
    return attempt


# Tabla de Discrepancia oficial del Manual Raven (p. 5)
_RAVEN_DISCREPANCY_TABLE = {
    10: {'A': 6, 'B': 2, 'C': 1, 'D': 1, 'E': 0},
    15: {'A': 8, 'B': 4, 'C': 2, 'D': 1, 'E': 0},
    20: {'A': 9, 'B': 6, 'C': 3, 'D': 2, 'E': 0},
    25: {'A': 10, 'B': 7, 'C': 4, 'D': 3, 'E': 1},
    30: {'A': 10, 'B': 8, 'C': 7, 'D': 4, 'E': 2},
    35: {'A': 10, 'B': 8, 'C': 8, 'D': 7, 'E': 3},
    40: {'A': 10, 'B': 9, 'C': 8, 'D': 9, 'E': 4},
    45: {'A': 11, 'B': 10, 'C': 10, 'D': 9, 'E': 5},
    50: {'A': 12, 'B': 11, 'C': 10, 'D': 10, 'E': 7},
    55: {'A': 12, 'B': 11, 'C': 11, 'D': 11, 'E': 10},
}


def _build_raven_profile(
    correct_count: int,
    total_questions: int,
    dimension_results: list[dict],
) -> dict:
    """Compute official Raven Standard Progressive Matrices percentile, rank (I-V), diagnosis, and discrepancy."""
    score_60 = round((correct_count / total_questions) * 60) if total_questions else 0

    # Baremo de Montevideo (Adultos 22-65 años, Tabla VII) + Tabla de Diagnóstico (p. 6-7)
    if score_60 >= 59:
        percentile, rank, diagnosis = 99, 'I', 'Superior'
    elif score_60 >= 58:
        percentile, rank, diagnosis = 95, 'I', 'Superior'
    elif score_60 >= 55:
        percentile, rank, diagnosis = 90, 'II+', 'Superior al término medio'
    elif score_60 >= 52:
        percentile, rank, diagnosis = 75, 'II', 'Superior al término medio'
    elif score_60 >= 49:
        percentile, rank, diagnosis = 60, 'III+', 'Término medio'
    elif score_60 == 48:
        percentile, rank, diagnosis = 50, 'III', 'Término medio'
    elif score_60 >= 44:
        percentile, rank, diagnosis = 25, 'III-', 'Término medio'
    elif score_60 >= 38:
        percentile, rank, diagnosis = 10, 'IV', 'Inferior al término medio'
    elif score_60 >= 31:
        percentile, rank, diagnosis = 5, 'IV', 'Inferior al término medio'
    else:
        percentile, rank, diagnosis = 1, 'V', 'Deficiente'

    # Escalón más cercano en la Tabla de Discrepancia (10..55; para >=58 usar 55 o proporcional)
    if score_60 >= 58:
        expected_map = {'A': 12, 'B': 12, 'C': 12, 'D': 12, 'E': 12} if score_60 == 60 else {'A': 12, 'B': 12, 'C': 11, 'D': 11, 'E': 11}
    else:
        nearest_key = min(_RAVEN_DISCREPANCY_TABLE.keys(), key=lambda k: abs(k - score_60))
        expected_map = _RAVEN_DISCREPANCY_TABLE[nearest_key]

    discrepancy_rows = []
    for d in dimension_results:
        code = d['code']
        dim_total = d.get('total', 0) or 0
        dim_correct = d.get('correct', 0) or 0
        ps = round((dim_correct / dim_total) * 12) if dim_total else 0
        pe = expected_map.get(code, round(score_60 / 5))
        diff = ps - pe
        ok = -2 <= diff <= 2
        discrepancy_rows.append(
            {
                'series': code,
                'name': d['name'],
                'correct': dim_correct,
                'total': dim_total,
                'ps': ps,
                'pe': pe,
                'discrepancy': diff,
                'is_valid': ok,
            }
        )

    is_consistent = all(r['is_valid'] for r in discrepancy_rows)
    return {
        'raw_score': correct_count,
        'total_questions': total_questions,
        'score_60': score_60,
        'percentile': percentile,
        'rank': rank,
        'diagnosis': diagnosis,
        'is_consistent': is_consistent,
        'consistency_note': (
            'Protocolo consistente: todas las series se mantienen dentro del límite oficial de discrepancia (+/-2).'
            if is_consistent
            else 'Discrepancia fuera de tolerancia (+/-2) en alguna serie; se recomienda revisar comprensión de instrucciones o fatiga.'
        ),
        'discrepancy_rows': discrepancy_rows,
        'baremo_note': 'Baremo de Montevideo (Adultos 22-65 años, Tabla VII) · Factor G (Spearman) · Tolerancia PS - PE = D entre +2 y -2',
    }


def _build_domino_profile(
    correct_count: int,
    total_questions: int,
    dimension_results: list[dict],
) -> dict:
    """Compute official D-48 / D-70 Dominó 44-item equivalent score, percentile, rank (I-V), and diagnosis."""
    score_44 = round((correct_count / total_questions) * 44) if total_questions else 0

    if score_44 >= 42:
        percentile, rank, diagnosis = 99, 'I', 'Superior'
    elif score_44 >= 39:
        percentile, rank, diagnosis = 95, 'I', 'Superior'
    elif score_44 >= 35:
        percentile, rank, diagnosis = 90, 'II+', 'Superior al término medio'
    elif score_44 >= 32:
        percentile, rank, diagnosis = 75, 'II', 'Superior al término medio'
    elif score_44 >= 26:
        percentile, rank, diagnosis = 50, 'III', 'Término medio'
    elif score_44 >= 20:
        percentile, rank, diagnosis = 25, 'IV+', 'Inferior al término medio'
    elif score_44 >= 17:
        percentile, rank, diagnosis = 10, 'IV', 'Inferior al término medio'
    else:
        percentile, rank, diagnosis = 5, 'V', 'Deficiente'

    sorted_dims = sorted(dimension_results, key=lambda d: d['score'], reverse=True)
    strongest = sorted_dims[0] if sorted_dims else None
    weakest = sorted_dims[-1] if sorted_dims else None
    if strongest and weakest and strongest['code'] != weakest['code']:
        principles_note = (
            f"Mayor dominio en {strongest['name']} ({strongest['score']:.0f}%); "
            f"menor rendimiento relativo en {weakest['name']} ({weakest['score']:.0f}%)."
        )
    elif strongest:
        principles_note = f"Desempeño uniforme en los principios evaluados ({strongest['score']:.0f}%)."
    else:
        principles_note = ''

    return {
        'raw_score': correct_count,
        'total_questions': total_questions,
        'score_44': score_44,
        'percentile': percentile,
        'rank': rank,
        'diagnosis': diagnosis,
        'principles_note': principles_note,
        'baremo_note': 'Baremo estándar D-48 / D-70 (Edgar Anstey / Kowrousky & Rennes · Escala /44 · Factor G, sin penalización por error)',
    }


def _wonderlic_age_adjustment(age: int | None) -> tuple[int, str]:
    """Return Wonderlic Table 2 age adjustment points and age-band label."""
    if age is None or age < 30:
        return 0, '15-29 años (+0 pts)'
    if age <= 39:
        return 1, '30-39 años (+1 pt)'
    if age <= 49:
        return 2, '40-49 años (+2 pts)'
    if age <= 54:
        return 3, '50-54 años (+3 pts)'
    if age <= 59:
        return 4, '55-59 años (+4 pts)'
    return 5, '60+ años (+5 pts)'


def _build_wonderlic_profile(
    correct_count: int,
    total_questions: int,
    candidate_age: int | None = None,
) -> dict:
    """Compute official Wonderlic Forma A /50 score, Table 2 age adjustment, and Table 3 diagnosis."""
    errors_count = max(0, total_questions - correct_count)
    score_50 = round((correct_count / total_questions) * 50) if total_questions else 0
    age_adj, age_band = _wonderlic_age_adjustment(candidate_age)
    corrected_score = min(50, score_50 + age_adj)

    if corrected_score >= 42:
        diagnosis, interp = 'Muy Superior', 'Capacidad intelectual y agilidad mental excepcional para puestos directivos o de alta complejidad.'
    elif corrected_score >= 38:
        diagnosis, interp = 'Superior', 'Rendimiento intelectual sobresaliente con gran rapidez de análisis y resolución.'
    elif corrected_score >= 34:
        diagnosis, interp = 'Superior al T.M.', 'Agilidad mental por encima del promedio profesional para toma de decisiones rápidas.'
    elif corrected_score >= 29:
        diagnosis, interp = 'T.M.A.', 'Término Medio Alto: desempeño sólido y ágil en tareas lógicas, verbales y numéricas.'
    elif corrected_score >= 24:
        diagnosis, interp = 'T.M.', 'Término Medio: capacidad intelectual normativa acorde al promedio profesional.'
    elif corrected_score >= 20:
        diagnosis, interp = 'T.M.B.', 'Término Medio Bajo: rendimiento funcional en tareas estructuradas con tiempo suficiente.'
    elif corrected_score >= 15:
        diagnosis, interp = 'I.T.M.', 'Inferior al Término Medio: requiere mayor tiempo o apoyo metodológico en problemas complejos.'
    elif corrected_score >= 11:
        diagnosis, interp = 'Inferior', 'Rendimiento por debajo del estándar profesional bajo presión de tiempo.'
    else:
        diagnosis, interp = 'Deficiente', 'Dificultad marcada para resolver problemas lógicos y aritméticos en tiempo limitado.'

    return {
        'raw_score': correct_count,
        'errors_count': errors_count,
        'total_questions': total_questions,
        'score_50': score_50,
        'age_adjustment': age_adj,
        'age_band': age_band,
        'corrected_score': corrected_score,
        'diagnosis': diagnosis,
        'interpretation': interp,
        'baremo_note': 'Wonderlic Forma A (Otis / Wonderlic, 1981) · Ajuste por edad (Tabla 2) · Baremo Profesionistas (Tabla 3, límite 12 min)',
    }


def _terman_series_level(score_pct: float) -> tuple[str, str, int]:
    """Map series percentage to official Terman-Merrill 7-tier scale (M.B. to M.A.)."""
    if score_pct >= 90:
        return 'M.A.', 'Muy Alto', 7
    if score_pct >= 80:
        return 'A', 'Alto', 6
    if score_pct >= 70:
        return 'P.A.', 'Promedio Alto', 5
    if score_pct >= 50:
        return 'P', 'Promedio', 4
    if score_pct >= 35:
        return 'P.B.', 'Promedio Bajo', 3
    if score_pct >= 20:
        return 'B', 'Bajo', 2
    return 'M.B.', 'Muy Bajo', 1


def _terman_ci_from_score_207(score_207: int) -> int:
    """Interpolate Terman-Merrill CI from official total score table (67->80 .. 186->120 .. 207->130)."""
    if score_207 <= 0:
        return 50
    anchors = [
        (0, 50),
        (67, 80),
        (100, 92),
        (124, 100),
        (145, 106),
        (160, 110),
        (174, 115),
        (186, 120),
        (207, 130),
    ]
    for idx in range(len(anchors) - 1):
        x0, y0 = anchors[idx]
        x1, y1 = anchors[idx + 1]
        if x0 <= score_207 <= x1:
            ratio = (score_207 - x0) / (x1 - x0)
            return round(y0 + ratio * (y1 - y0))
    return 130


def _build_terman_profile(
    correct_count: int,
    total_questions: int,
    dimension_results: list[dict],
) -> dict:
    """Compute official Terman-Merrill /207 score, CI, diagnosis, learning capacity, and 10-series levels."""
    score_207 = round((correct_count / total_questions) * 207) if total_questions else 0
    terman_ci = _terman_ci_from_score_207(score_207)

    if terman_ci >= 121:
        diagnosis, rank = 'Inteligencia Sobresaliente', 'I'
    elif terman_ci >= 111:
        diagnosis, rank = 'Inteligencia Superior', 'II+'
    elif terman_ci >= 90:
        diagnosis, rank = 'Inteligencia Normal', 'III'
    elif terman_ci >= 80:
        diagnosis, rank = 'Inteligencia Limítrofe', 'IV'
    elif terman_ci >= 70:
        diagnosis, rank = 'Debilidad Mental Superficial', 'V'
    else:
        diagnosis, rank = 'Debilidad Mental Media / Profunda', 'V'

    series_rows = []
    score_by_code = {}
    for d in dimension_results:
        pct = float(d.get('score', 0) or 0)
        lvl_code, lvl_name, lvl_idx = _terman_series_level(pct)
        score_by_code[d['code']] = pct
        d['terman_level'] = lvl_code
        d['terman_level_name'] = lvl_name
        series_rows.append(
            {
                'code': d['code'],
                'name': d['name'],
                'correct': d.get('correct', 0),
                'total': d.get('total', 0),
                'score': pct,
                'level_code': lvl_code,
                'level_name': lvl_name,
                'level_index': lvl_idx,
            }
        )

    learn_codes = ('S4', 'S5', 'S7', 'S8')
    learn_vals = [score_by_code[c] for c in learn_codes if c in score_by_code]
    learn_avg = (sum(learn_vals) / len(learn_vals)) if learn_vals else 0.0
    if learn_avg >= 85:
        learning_capacity = 'Superior'
    elif learn_avg >= 70:
        learning_capacity = 'Superior al Término Medio'
    elif learn_avg >= 50:
        learning_capacity = 'Término Medio'
    elif learn_avg >= 30:
        learning_capacity = 'Inferior al Término Medio'
    else:
        learning_capacity = 'Deficiente'

    return {
        'raw_score': correct_count,
        'total_questions': total_questions,
        'score_207': score_207,
        'terman_ci': terman_ci,
        'rank': rank,
        'diagnosis': diagnosis,
        'learning_capacity': learning_capacity,
        'series_rows': series_rows,
        'baremo_note': 'Prueba Psicométrica Terman-Merrill (10 Series · Escala /207 · Niveles M.B. a M.A. · Diagnóstico CI oficial)',
    }


def _score_iq(
    dimensions,
    answers: list[Answer],
    is_raven: bool = False,
    is_domino: bool = False,
    is_wonderlic: bool = False,
    is_terman: bool = False,
    candidate_age: int | None = None,
) -> tuple[dict, float, str]:
    total_questions = len(answers)
    correct_count = sum(1 for a in answers if a.is_correct)
    accuracy = round((correct_count / total_questions) * 100, 1) if total_questions else 0.0
    # Map accuracy (0..100%) onto an estimated IQ scale (75..140) centered around 100 at ~55%
    estimated_iq = round(75 + (accuracy / 100.0) * 65)
    band_label, band_summary = _iq_band(estimated_iq)

    by_dim = defaultdict(list)
    for answer in answers:
        by_dim[answer.question.dimension_id].append(answer)

    dimension_results = []
    for dim in dimensions:
        dim_answers = by_dim.get(dim.id, [])
        dim_total = len(dim_answers)
        dim_correct = sum(1 for a in dim_answers if a.is_correct)
        dim_pct = round((dim_correct / dim_total) * 100, 1) if dim_total else 0.0
        dimension_results.append(
            {
                'code': dim.code,
                'name': dim.name,
                'short_label': dim.short_label or dim.name,
                'score': dim_pct,
                'correct': dim_correct,
                'total': dim_total,
                'level': _band_for_percentage(dim_pct),
                'interpretation': _pick_interpretation(dim, dim_pct),
            }
        )

    review_items = []
    for answer in answers:
        q = answer.question
        correct_choice = next((c for c in q.choices.all() if c.is_correct), None)
        review_items.append(
            {
                'order': q.order,
                'dimension': q.dimension.name,
                'question': q.text,
                'selected': f'{answer.selected_choice.label}) {answer.selected_choice.text}'
                if answer.selected_choice
                else 'Sin respuesta',
                'correct': f'{correct_choice.label}) {correct_choice.text}'
                if correct_choice
                else '',
                'is_correct': bool(answer.is_correct),
                'explanation': q.explanation,
            }
        )

    payload = {
        'chart_type': 'bar',
        'estimated_iq': estimated_iq,
        'correct_count': correct_count,
        'total_questions': total_questions,
        'accuracy': accuracy,
        'band_label': band_label,
        'band_summary': band_summary,
        'dimensions': dimension_results,
        'review_items': review_items,
    }
    if is_raven:
        raven_profile = _build_raven_profile(correct_count, total_questions, dimension_results)
        payload['raven_profile'] = raven_profile
        band_label = f"Rango {raven_profile['rank']} · P{raven_profile['percentile']} ({raven_profile['diagnosis']})"
    elif is_domino:
        domino_profile = _build_domino_profile(correct_count, total_questions, dimension_results)
        payload['domino_profile'] = domino_profile
        band_label = f"Rango {domino_profile['rank']} · P{domino_profile['percentile']} ({domino_profile['diagnosis']})"
    elif is_wonderlic:
        wonderlic_profile = _build_wonderlic_profile(correct_count, total_questions, candidate_age)
        payload['wonderlic_profile'] = wonderlic_profile
        band_label = f"{wonderlic_profile['corrected_score']}/50 · {wonderlic_profile['diagnosis']}"
    elif is_terman:
        terman_profile = _build_terman_profile(correct_count, total_questions, dimension_results)
        payload['terman_profile'] = terman_profile
        band_label = f"CI {terman_profile['terman_ci']} · {terman_profile['diagnosis']}"
    return payload, float(estimated_iq), band_label


def _score_likert_profile(dimensions, answers: list[Answer], is_riasec: bool) -> tuple[dict, float, str]:
    by_dim = defaultdict(list)
    for answer in answers:
        if answer.likert_value is None:
            continue
        raw = int(answer.likert_value)
        effective = (6 - raw) if answer.question.is_reversed else raw
        by_dim[answer.question.dimension_id].append(effective)

    dimension_results = []
    for dim in dimensions:
        vals = by_dim.get(dim.id, [])
        avg = (sum(vals) / len(vals)) if vals else 3.0
        pct = round(((avg - 1.0) / 4.0) * 100.0, 1)
        dimension_results.append(
            {
                'code': dim.code,
                'name': dim.name,
                'short_label': dim.short_label or dim.name,
                'score': pct,
                'average': round(avg, 2),
                'level': _band_for_percentage(pct),
                'description': dim.description,
                'interpretation': _pick_interpretation(dim, pct),
                'recommended_careers': dim.recommended_careers or [],
            }
        )

    ranked = sorted(dimension_results, key=lambda d: d['score'], reverse=True)
    top_dim = ranked[0] if ranked else None

    if is_riasec:
        top_three = ranked[:3]
        holland_code = '-'.join(d['code'] for d in top_three)
        careers = []
        seen = set()
        for dim in top_three:
            for career in dim['recommended_careers']:
                if career not in seen:
                    seen.add(career)
                    careers.append(career)

        payload = {
            'chart_type': 'radar',
            'holland_code': holland_code,
            'top_dimensions': top_three,
            'recommended_careers': careers[:9],
            'dimensions': dimension_results,
        }
        summary_score = top_dim['score'] if top_dim else 0.0
        return payload, summary_score, f'Código {holland_code}'

    avg_overall = (
        round(sum(d['score'] for d in dimension_results) / len(dimension_results), 1)
        if dimension_results
        else 0.0
    )
    dominant_label = top_dim['name'] if top_dim else 'Equilibrado'
    payload = {
        'chart_type': 'radar',
        'dominant_trait': top_dim,
        'dimensions': dimension_results,
    }
    return payload, avg_overall, dominant_label


def _decatipo_level(decatipo: int) -> str:
    if decatipo >= 8:
        return 'Polo alto (+)'
    if decatipo <= 3:
        return 'Polo bajo (-)'
    return 'Rango medio'


def _pick_16pf_interpretation(dimension, decatipo: int) -> str:
    if decatipo >= 8:
        return dimension.high_interpretation or dimension.description
    if decatipo <= 3:
        return dimension.low_interpretation or dimension.description
    return dimension.mid_interpretation or dimension.description


def _split_bipolar_label(short_label: str, fallback_name: str) -> tuple[str, str]:
    if '<->' in short_label:
        left, right = short_label.split('<->', 1)
        return left.strip(), right.strip()
    return f'{fallback_name} (-)', f'{fallback_name} (+)'


_PF16_GLOBAL_SPEC = [
    (
        'Ext',
        'Extraversión',
        'Introvertida / Reservada',
        'Extravertida / Participativa',
        [('A', 1), ('F', 1), ('H', 1), ('N', -1), ('Q2', -1)],
        (
            'Orientación hacia la introspección, autonomía relacional y preferencia por entornos tranquilos o trabajo individual.',
            'Equilibrio entre sociabilidad activa y necesidad de espacios propios de concentración.',
            'Marcada orientación social, espontaneidad, apertura al contacto interpersonal y búsqueda de estimulación grupal.',
        ),
    ),
    (
        'Ans',
        'Ansiedad',
        'Ajustada / Serena',
        'Ansiosa / Inquieta',
        [('C', -1), ('L', 1), ('O', 1), ('Q4', 1)],
        (
            'Alto ajuste emocional, serenidad ante imprevistos y baja vulnerabilidad al estrés cotidiano.',
            'Nivel normativo de activación y preocupación adaptativa frente a las demandas del entorno.',
            'Elevada sensibilidad al estrés, tendencia a la preocupación, autocrítica intensa e inquietud ante presiones.',
        ),
    ),
    (
        'Dur',
        'Dureza',
        'Receptiva / Intuitiva',
        'Mentalidad dura / Práctica',
        [('A', -1), ('I', -1), ('M', -1), ('Q1', -1)],
        (
            'Alta receptividad emocional, apertura estética, sensibilidad interpersonal y disposición a nuevas ideas.',
            'Balance entre pragmatismo operativo y sensibilidad hacia matices humanos o conceptuales.',
            'Enfoque objetivo, pragmático, resolutivo y orientado a hechos concretos por encima de lo emocional.',
        ),
    ),
    (
        'Ind',
        'Independencia',
        'Acomodaticia / Conciliadora',
        'Independiente / Firme',
        [('E', 1), ('H', 1), ('L', 1), ('Q1', 1)],
        (
            'Estilo cooperativo, deferente y orientado al consenso grupal antes que a la confrontación.',
            'Capacidad para negociar y adaptarse al grupo defendiendo criterios propios cuando es necesario.',
            'Firmeza personal, iniciativa, pensamiento crítico autónomo y disposición para liderar o cuestionar lo establecido.',
        ),
    ),
    (
        'AuC',
        'Autocontrol',
        'Desinhibida / Espontánea',
        'Autocontrolada / Normativa',
        [('F', -1), ('G', 1), ('M', -1), ('Q3', 1)],
        (
            'Espontaneidad, flexibilidad ante normas y preferencia por actuar según el impulso o la situación inmediata.',
            'Regulación conductual equilibrada entre cumplimiento de deberes y flexibilidad práctica.',
            'Fuerte autodisciplina, apego a normas, planificación meticulosa e inhibición consciente de impulsos.',
        ),
    ),
]


def _build_16pf_profile(dimension_results: list[dict], answers: list[Answer]) -> dict:
    """Compute COP 16PF-5 response styles (MI, IN, AQ) and 5 global dimensions in decatipos (1-10)."""
    dec_by_code = {d['code']: float(d['decatipo_exact']) for d in dimension_results}

    # 1. Response styles (Estilos de respuesta: MI, IN, AQ)
    valid_answers = [a for a in answers if a.likert_value is not None]
    total_ans = len(valid_answers)

    # MI (Manipulación de la imagen / deseabilidad social)
    mi_terms = []
    for code, sign in (('A', 1), ('C', 1), ('G', 1), ('Q3', 1), ('O', -1), ('Q4', -1)):
        if code in dec_by_code:
            val = dec_by_code[code] if sign > 0 else (11.0 - dec_by_code[code])
            mi_terms.append(val)
    mi_exact = (sum(mi_terms) / len(mi_terms)) if mi_terms else 5.5
    mi_dec = max(1, min(10, round(mi_exact)))
    if mi_dec >= 8:
        mi_status, mi_level = 'warning', 'Elevado (posible deseabilidad social)'
        mi_interp = 'Tendencia a proyectar una imagen socialmente muy favorable; conviene contrastar con entrevista.'
    elif mi_dec <= 2:
        mi_status, mi_level = 'warning', 'Bajo (autocrítica marcada)'
        mi_interp = 'Tendencia a enfatizar rasgos poco favorables o autocrítica intensa en sus respuestas.'
    else:
        mi_status, mi_level = 'ok', 'Normal'
        mi_interp = 'Nivel adecuado de sinceridad y ajuste en la autopresentación sin sesgo significativo.'

    # IN (Infrecuencia / indecisión o inconsistencia intra-escala)
    mid_count = sum(1 for a in valid_answers if int(a.likert_value) == 2)
    mid_rate = (mid_count / total_ans) if total_ans else 0.0
    by_dim_polarity = defaultdict(lambda: {'direct': [], 'reversed': []})
    for a in valid_answers:
        key = 'reversed' if a.question.is_reversed else 'direct'
        effective = (4 - int(a.likert_value)) if a.question.is_reversed else int(a.likert_value)
        by_dim_polarity[a.question.dimension.code][key].append(effective)
    inconsistencies = []
    for pol in by_dim_polarity.values():
        if pol['direct'] and pol['reversed']:
            d_avg = sum(pol['direct']) / len(pol['direct'])
            r_avg = sum(pol['reversed']) / len(pol['reversed'])
            inconsistencies.append(abs(d_avg - r_avg) / 2.0)
    incons_rate = (sum(inconsistencies) / len(inconsistencies)) if inconsistencies else 0.0
    in_raw = min(1.0, (mid_rate * 0.65) + (incons_rate * 0.35))
    in_dec = max(1, min(10, round(1.0 + in_raw * 9.0)))
    if in_dec >= 8:
        in_status, in_level = 'warning', 'Elevado (indecisión o inconsistencia)'
        in_interp = 'Uso frecuente de la opción intermedia (?) o respuestas contradictorias entre ítems directos e inversos.'
    else:
        in_status, in_level = 'ok', 'Normal'
        in_interp = 'Patrón de respuesta coherente y definido, con baja proporción de respuestas atípicas.'

    # AQ (Aquiescencia: tendencia a responder "Sí" sin atender al contenido)
    yes_count = sum(1 for a in valid_answers if int(a.likert_value) == 3)
    yes_rate = (yes_count / total_ans) if total_ans else 0.5
    aq_dec = max(1, min(10, round(1.0 + yes_rate * 9.0)))
    if yes_rate >= 0.75:
        aq_status, aq_level = 'warning', 'Alto (tendencia a asentir)'
        aq_interp = 'Proporción elevada de respuestas "Sí" independientemente de la polaridad del reactivo.'
    elif yes_rate <= 0.25:
        aq_status, aq_level = 'warning', 'Bajo (tendencia a disentir)'
        aq_interp = 'Proporción elevada de respuestas "No" independientemente de la polaridad del reactivo.'
    else:
        aq_status, aq_level = 'ok', 'Normal'
        aq_interp = 'Balance adecuado entre respuestas afirmativas y negativas a lo largo del cuestionario.'

    response_styles = [
        {
            'code': 'MI',
            'name': 'Manipulación de la imagen',
            'decatipo': mi_dec,
            'pct': round(((mi_exact - 1.0) / 9.0) * 100.0, 1),
            'status': mi_status,
            'level': mi_level,
            'interpretation': mi_interp,
        },
        {
            'code': 'IN',
            'name': 'Infrecuencia',
            'decatipo': in_dec,
            'pct': round(in_raw * 100.0, 1),
            'status': in_status,
            'level': in_level,
            'interpretation': in_interp,
        },
        {
            'code': 'AQ',
            'name': 'Aquiescencia',
            'decatipo': aq_dec,
            'pct': round(yes_rate * 100.0, 1),
            'status': aq_status,
            'level': aq_level,
            'interpretation': aq_interp,
        },
    ]

    # 2. Five Global Dimensions (Dimensiones globales / segundo orden)
    global_dimensions = []
    for code, name, low_pole, high_pole, weights, (low_t, mid_t, high_t) in _PF16_GLOBAL_SPEC:
        terms = []
        for p_code, sign in weights:
            if p_code in dec_by_code:
                val = dec_by_code[p_code] if sign > 0 else (11.0 - dec_by_code[p_code])
                terms.append(val)
        g_exact = round((sum(terms) / len(terms)) if terms else 5.5, 1)
        g_dec = max(1, min(10, round(g_exact)))
        g_pct = round(((g_exact - 1.0) / 9.0) * 100.0, 1)
        if g_dec >= 8:
            g_interp = high_t
        elif g_dec <= 3:
            g_interp = low_t
        else:
            g_interp = mid_t
        global_dimensions.append(
            {
                'code': code,
                'name': name,
                'low_pole': low_pole,
                'high_pole': high_pole,
                'decatipo': g_dec,
                'decatipo_exact': g_exact,
                'score': g_pct,
                'level': _decatipo_level(g_dec),
                'interpretation': g_interp,
            }
        )

    return {
        'scale_note': 'Escala en decatipos (1-10) · Media = 5,5 · DT = 2,0 · Rango medio: 4-7 · Apuntamientos: 1-3 y 8-10',
        'is_valid': all(s['status'] == 'ok' for s in response_styles),
        'response_styles': response_styles,
        'global_dimensions': global_dimensions,
    }


def _ipv_decatipo_level(decatipo: int) -> str:
    if decatipo >= 8:
        return 'Alto (DE 8-10)'
    if decatipo <= 3:
        return 'Bajo (DE 1-3)'
    return 'Promedio (DE 4-7)'


def _build_ipv_indices(
    dimension_results: list[dict],
    score_by_code: dict[str, float],
    avg_overall: float,
) -> dict:
    """Compute official IPV general dimensions (DGV, R, A) in decatipos (1-10)."""
    receptivity_codes = ('COM', 'ADA', 'CON', 'TOL')
    aggressiveness_codes = ('CMB', 'DOM', 'SEG', 'ACT')
    r_vals = [score_by_code[c] for c in receptivity_codes if c in score_by_code]
    a_vals = [score_by_code[c] for c in aggressiveness_codes if c in score_by_code]
    r_score = round(sum(r_vals) / len(r_vals), 1) if r_vals else avg_overall
    a_score = round(sum(a_vals) / len(a_vals), 1) if a_vals else avg_overall
    dgv_score = round((avg_overall * 0.6) + (score_by_code.get('SOC', avg_overall) * 0.4), 1)

    def to_dec(pct_val: float) -> tuple[int, float]:
        exact = round(1.0 + (pct_val / 100.0) * 9.0, 1)
        return max(1, min(10, round(exact))), exact

    dgv_dec, dgv_exact = to_dec(dgv_score)
    r_dec, r_exact = to_dec(r_score)
    a_dec, a_exact = to_dec(a_score)

    def pick_text(dec: int, low_t: str, mid_t: str, high_t: str) -> str:
        if dec >= 8:
            return high_t
        if dec <= 3:
            return low_t
        return mid_t

    general_dimensions = [
        {
            'code': 'DGV',
            'name': 'Disposición General para la Venta',
            'formula': 'Perfil global comercial + IX Sociabilidad',
            'score': dgv_score,
            'decatipo': dgv_dec,
            'decatipo_exact': dgv_exact,
            'level': _ipv_decatipo_level(dgv_dec),
            'interpretation': pick_text(
                dgv_dec,
                'Disposición comercial en desarrollo: requiere acompañamiento estructurado en técnica de ventas, manejo de objeciones y prospección.',
                'Disposición comercial funcional: cuenta con base equilibrada para roles de asesoría y venta consultiva con metas claras.',
                'Alta facilidad para establecer relaciones en la venta con matiz de combatividad persuasiva y moderado control de sí mismo.',
            ),
        },
        {
            'code': 'R',
            'name': 'Receptividad',
            'formula': 'Escalas I-IV (COM + ADA + CON + TOL)',
            'score': r_score,
            'decatipo': r_dec,
            'decatipo_exact': r_exact,
            'level': _ipv_decatipo_level(r_dec),
            'interpretation': pick_text(
                r_dec,
                'Receptividad baja: tiende a priorizar su propio discurso antes que la escucha empática, adaptación o manejo de frustración.',
                'Receptividad promedio: combina capacidad adecuada de escucha y adaptación con tolerancia funcional ante objeciones.',
                'Alta receptividad: integra comprensión empática, flexibilidad relacional, control de sí mismo y sólida resistencia a la frustración.',
            ),
        },
        {
            'code': 'A',
            'name': 'Agresividad Comercial',
            'formula': 'Escalas V-VIII (CMB + DOM + SEG + ACT)',
            'score': a_score,
            'decatipo': a_dec,
            'decatipo_exact': a_exact,
            'level': _ipv_decatipo_level(a_dec),
            'interpretation': pick_text(
                a_dec,
                'Agresividad comercial baja: perfil conciliador que evita el conflicto y requiere apoyo para impulsar cierres directivos.',
                'Agresividad comercial promedio: equilibra persuasión y actividad constante sin resultar invasivo para el comprador.',
                'Alta agresividad comercial: firmeza para afrontar objeciones, voluntad de dominio, seguridad, dinamismo y fuerza interna para cerrar.',
            ),
        },
    ]

    return {
        'dgv': dgv_score,
        'receptividad': r_score,
        'agresividad': a_score,
        'dgv_decatipo': dgv_dec,
        'r_decatipo': r_dec,
        'a_decatipo': a_dec,
        'scale_note': 'Escala estándar (PE) en decatipos (1-10) · Media = 5,5 · D.E. = 2,0 · Rango promedio: 4-7',
        'general_dimensions': general_dimensions,
    }


def _score_trichotomous(
    dimensions,
    answers: list[Answer],
    is_ipv: bool = False,
    is_pf16: bool = False,
) -> tuple[dict, float, str]:
    """Score 3-point scales (Sí=3, Término medio=2, No=1) for 16PF and IPV."""
    by_dim = defaultdict(list)
    for answer in answers:
        if answer.question.question_type == 'multiple_choice':
            # Objective Factor B items in 16PF-5: correct = 3, incorrect = 1
            if answer.selected_choice_id is not None:
                by_dim[answer.question.dimension_id].append(3 if answer.is_correct else 1)
            continue
        if answer.likert_value is None:
            continue
        raw = int(answer.likert_value)
        effective = (4 - raw) if answer.question.is_reversed else raw
        by_dim[answer.question.dimension_id].append(effective)

    dimension_results = []
    score_by_code = {}
    for dim in dimensions:
        vals = by_dim.get(dim.id, [])
        avg = (sum(vals) / len(vals)) if vals else 2.0
        pct = round(((avg - 1.0) / 2.0) * 100.0, 1)
        score_by_code[dim.code] = pct
        if is_pf16 or is_ipv:
            dec_exact = round(1.0 + (pct / 100.0) * 9.0, 1)
            dec = max(1, min(10, round(dec_exact)))
            if is_pf16:
                low_pole, high_pole = _split_bipolar_label(dim.short_label or '', dim.name)
                level = _decatipo_level(dec)
            else:
                low_pole, high_pole = '', ''
                level = _ipv_decatipo_level(dec)
            dimension_results.append(
                {
                    'code': dim.code,
                    'name': dim.name,
                    'short_label': dim.short_label or dim.name,
                    'low_pole': low_pole,
                    'high_pole': high_pole,
                    'score': pct,
                    'decatipo': dec,
                    'decatipo_exact': dec_exact,
                    'average': round(avg, 2),
                    'level': level,
                    'description': dim.description,
                    'interpretation': _pick_16pf_interpretation(dim, dec),
                }
            )
        else:
            dimension_results.append(
                {
                    'code': dim.code,
                    'name': dim.name,
                    'short_label': dim.short_label or dim.name,
                    'score': pct,
                    'average': round(avg, 2),
                    'level': _band_for_percentage(pct),
                    'description': dim.description,
                    'interpretation': _pick_interpretation(dim, pct),
                }
            )

    ranked = sorted(dimension_results, key=lambda d: d['score'], reverse=True)
    top_dim = ranked[0] if ranked else None
    avg_overall = (
        round(sum(d['score'] for d in dimension_results) / len(dimension_results), 1)
        if dimension_results
        else 0.0
    )

    extra = {}
    if is_ipv and score_by_code:
        ipv_indices = _build_ipv_indices(dimension_results, score_by_code, avg_overall)
        extra['ipv_indices'] = ipv_indices
        dgv_score = ipv_indices['dgv']
        dgv_dec = ipv_indices['dgv_decatipo']
        summary_code = f'DGV DE {dgv_dec}/10 ({dgv_score}%) · R:{ipv_indices["r_decatipo"]} / A:{ipv_indices["a_decatipo"]}'
        avg_overall = dgv_score
    elif is_pf16:
        pf16_profile = _build_16pf_profile(dimension_results, answers)
        extra['pf16_profile'] = pf16_profile
        # Highlight the most salient primary factor (furthest from decatipo 5.5)
        salient = max(
            dimension_results,
            key=lambda d: abs(d['decatipo_exact'] - 5.5),
            default=top_dim,
        )
        summary_code = (
            f'Factor {salient["code"]} · {salient["name"]} (DE {salient["decatipo"]})'
            if salient
            else 'Perfil 16PF-5'
        )
    else:
        summary_code = f'Factor {top_dim["code"]} · {top_dim["name"]}' if top_dim else 'Perfil 16PF'

    payload = {
        'chart_type': 'bar',
        'dominant_trait': top_dim,
        'dimensions': dimension_results,
        **extra,
    }
    return payload, avg_overall, summary_code


CLEAVER_COMBINATIONS = {
    ('D', 'S'): ('Empuje', 'Responde a los retos con prontitud, es flexible, tiende a ser iniciador y responde rápidamente a la competencia.'),
    ('I', 'D'): ('Buena voluntad', 'Equilibrado y cordial; establece relaciones armoniosas y constructivas desde el primer contacto.'),
    ('I', 'C'): ('Confianza en sí mismo', 'Se percibe capaz de actuar exitosamente en cualquier situación, combinando persuasión y firmeza personal.'),
    ('S', 'I'): ('Reflexión o concentración', 'Controlado, paciente y moderado; piensa con premeditación y mantiene gran concentración.'),
    ('C', 'D'): ('Adaptabilidad', 'Cuidadoso y conservador; seguidor ejemplar de políticas que valora la armonía y ambientes favorables.'),
    ('C', 'S'): ('Sensibilidad', 'Evita riesgos y problemas conscientemente; busca respaldo y certeza en sus decisiones bajo presión.'),
    ('C', 'I'): ('Perfeccionista', 'Apegado al orden, los métodos y los hechos verificados; se ajusta meticulosamente a estándares.'),
    ('S', 'C'): ('Persistente', 'Cuando decide un objetivo no se desvía hasta lograrlo; mantiene su propio ritmo de trabajo constante.'),
    ('S', 'D'): ('Paciente', 'Prefiere profundizar en tareas especializadas, estabilizar su entorno y conservar ecuanimidad bajo presión.'),
    ('I', 'S'): ('Habilidad de contacto', 'Abierto, optimista y con chispa; se gana a las personas mediante persuasión y cercanía emotiva.'),
    ('D', 'C'): ('Individualista', 'Actúa con firmeza ante la oposición, toma postura directa y asume riesgos con independencia.'),
    ('D', 'I'): ('Creativo', 'Crítico, incisivo y lógico; orientado a retos que demandan análisis riguroso y originalidad.'),
}


def _score_forced_choice_disc(dimensions, answers: list[Answer], is_cleaver: bool = False) -> tuple[dict, float, str]:
    """Score forced-choice Most/Least blocks for DISC and Cleaver (T, M, L)."""
    most_counts = defaultdict(int)
    least_counts = defaultdict(int)
    total_blocks = max(1, len(answers))

    for answer in answers:
        data = answer.response_data or {}
        most_code = data.get('most')
        least_code = data.get('least')
        if most_code:
            most_counts[most_code] += 1
        if least_code:
            least_counts[least_code] += 1

    dimension_results = []
    by_code = {}
    for dim in dimensions:
        m = most_counts[dim.code]
        l = least_counts[dim.code]
        net = m - l
        # Comportamiento Diario (T = M - L) normalized to [0, 100]
        pct = round(((net + total_blocks) / (2 * total_blocks)) * 100.0, 1)
        m_pct = round((m / total_blocks) * 100.0, 1)
        # In Cleaver, fewer 'Menos' (L) selections correspond to a higher percentile under pressure
        l_pct = round(((total_blocks - l) / total_blocks) * 100.0, 1)
        entry = {
            'code': dim.code,
            'name': dim.name,
            'short_label': dim.short_label or dim.name,
            'score': pct,
            'most': m,
            'least': l,
            'net': net,
            'm_pct': m_pct,
            'l_pct': l_pct,
            'level': _band_for_percentage(pct),
            'description': dim.description,
            'interpretation': _pick_interpretation(dim, pct),
        }
        dimension_results.append(entry)
        by_code[dim.code] = entry

    ranked = sorted(dimension_results, key=lambda d: d['score'], reverse=True)
    primary = ranked[0] if ranked else None
    secondary = ranked[1] if len(ranked) > 1 else None
    lowest = ranked[-1] if ranked else None
    profile_code = (
        f'{primary["code"]}/{secondary["code"]}'
        if primary and secondary
        else (primary['code'] if primary else 'DISC')
    )
    summary_label = (
        f'Perfil {profile_code} · {primary["name"]}'
        if primary
        else 'Perfil Conductual'
    )

    cleaver_profile = None
    if is_cleaver and primary:
        sum_t = sum(d['net'] for d in dimension_results)
        is_valid = -3 <= sum_t <= 3
        is_flat = all(40.0 <= d['score'] <= 60.0 for d in dimension_results)
        combination = None
        if lowest and (primary['score'] - lowest['score']) >= 30.0:
            combo = CLEAVER_COMBINATIONS.get((primary['code'], lowest['code']))
            if combo:
                combination = {
                    'pair': f'{primary["code"]}/{lowest["code"]}',
                    'name': combo[0],
                    'description': combo[1],
                }
        d_score = by_code.get('D', {}).get('score', 50.0)
        c_score = by_code.get('C', {}).get('score', 50.0)
        red_flag = None
        if d_score >= 70.0 and c_score >= 70.0:
            red_flag = 'Bandera roja alta (D y C elevados): busca cumplir objetivos y normas con igual intensidad, pudiendo generar tensión o perfeccionismo excesivo.'
        elif d_score <= 30.0 and c_score <= 30.0:
            red_flag = 'Bandera roja baja (D y C bajos): prefiere trabajar de forma independiente evitando restricciones, pero puede requerir mayor iniciativa.'

        masks = [
            f'{d["code"]} (M: {d["m_pct"]}% vs L: {d["l_pct"]}%)'
            for d in dimension_results
            if abs(d['m_pct'] - d['l_pct']) >= 20.0
        ]
        cleaver_profile = {
            'sum_t': sum_t,
            'is_valid': is_valid,
            'is_flat': is_flat,
            'combination': combination,
            'red_flag': red_flag,
            'masks': masks,
        }
        summary_label = (
            f'Cleaver {combination["name"]} ({combination["pair"]})'
            if combination
            else f'Cleaver {profile_code} · {primary["name"]}'
        )

    payload = {
        'chart_type': 'bar',
        'profile_code': profile_code,
        'dominant_trait': primary,
        'dimensions': dimension_results,
        'is_cleaver': is_cleaver,
        'cleaver_profile': cleaver_profile,
    }
    return payload, (primary['score'] if primary else 50.0), summary_label


LUSCHER_COLORS = {
    '1': ('Azul oscuro', 'Necesidad de calma, estabilidad emocional, satisfacción y vínculo armónico.'),
    '2': ('Verde', 'Autoafirmación, perseverancia, constancia, control y defensa del propio criterio.'),
    '3': ('Rojo', 'Energía vital, iniciativa, impulso de acción, dinamismo y orientación al logro.'),
    '4': ('Amarillo', 'Optimismo, apertura al cambio, espontaneidad y proyección hacia el futuro.'),
    '5': ('Violeta', 'Sensibilidad estética, empatía, intuición y búsqueda de armonía interpersonal.'),
    '6': ('Marrón', 'Necesidad de bienestar físico, seguridad material y comodidad sensorial.'),
    '7': ('Gris', 'Neutralidad, distancia emocional defensiva, cautela o fatiga situacional.'),
    '8': ('Negro', 'Oposición, rechazo a restricciones, tensión o necesidad de ruptura frente a presión.'),
}


def _score_luscher(dimensions, answers: list[Answer]) -> tuple[dict, float, str]:
    """Score 2-round Lüscher 8-color ranking test."""
    rounds = []
    for answer in answers:
        order = (answer.response_data or {}).get('order') or []
        rounds.append([str(c) for c in order])

    r1 = rounds[0] if len(rounds) >= 1 else list(LUSCHER_COLORS.keys())
    r2 = rounds[1] if len(rounds) >= 2 else r1

    # Stability between Round 1 and Round 2
    matches = sum(1 for a, b in zip(r1, r2) if a == b)
    stability_pct = round((matches / 8.0) * 100.0, 1)

    # Functional pairs from Round 2 (structural tendency)
    plus_pair = [LUSCHER_COLORS.get(c, (c, ''))[0] for c in r2[:2]]
    mult_pair = [LUSCHER_COLORS.get(c, (c, ''))[0] for c in r2[2:4]]
    eq_pair = [LUSCHER_COLORS.get(c, (c, ''))[0] for c in r2[4:6]]
    minus_pair = [LUSCHER_COLORS.get(c, (c, ''))[0] for c in r2[6:8]]

    alerts = []
    for code in r2[6:8]:
        if code in ('1', '2', '3', '4'):
            cname = LUSCHER_COLORS[code][0]
            alerts.append(f'Rechazo del color fundamental {cname} (-): posible desgaste o necesidad insatisfecha en esa área.')
    for code in r2[:2]:
        if code in ('6', '7', '8'):
            cname = LUSCHER_COLORS[code][0]
            alerts.append(f'Priorización del color auxiliar {cname} (+): posible sobrecarga de estrés, fatiga o actitud defensiva.')

    # Build dimension breakdown for charts/PDF
    dimension_results = []
    for dim in dimensions:
        code = dim.code
        pos_r1 = (r1.index(code) + 1) if code in r1 else 4
        pos_r2 = (r2.index(code) + 1) if code in r2 else 4
        avg_pos = (pos_r1 + pos_r2) / 2.0
        # Rank 1 -> 100%, Rank 8 -> 12.5%
        pct = round(((9.0 - avg_pos) / 8.0) * 100.0, 1)
        color_name, color_desc = LUSCHER_COLORS.get(code, (dim.name, dim.description))
        dimension_results.append(
            {
                'code': code,
                'name': color_name,
                'short_label': color_name,
                'score': pct,
                'level': 'Objetivo (+)' if pos_r2 <= 2 else ('Situación (×)' if pos_r2 <= 4 else ('Neutral (=)' if pos_r2 <= 6 else 'Rechazo (-)')),
                'interpretation': f'Ronda 1: puesto #{pos_r1} · Ronda 2: puesto #{pos_r2}. {color_desc}',
            }
        )

    summary_code = f'Estabilidad {stability_pct}% · +{"/".join(plus_pair)}'
    payload = {
        'chart_type': 'bar',
        'luscher_rounds': {
            'r1': [LUSCHER_COLORS.get(c, (c, ''))[0] for c in r1],
            'r2': [LUSCHER_COLORS.get(c, (c, ''))[0] for c in r2],
            'plus': plus_pair,
            'mult': mult_pair,
            'eq': eq_pair,
            'minus': minus_pair,
            'alerts': alerts,
            'stability_pct': stability_pct,
        },
        'dimensions': dimension_results,
    }
    return payload, stability_pct, summary_code


def _score_projective(dimensions, answers: list[Answer], assessment: Assessment) -> tuple[dict, float, str]:
    """Store projective drawings/titles and build structured clinical hypothesis cards."""
    projective_items = []
    by_dim = {}
    for answer in answers:
        q = answer.question
        data = answer.response_data or {}
        by_dim[q.dimension_id] = answer
        projective_items.append(
            {
                'order': q.order,
                'title': q.dimension.name,
                'prompt': q.text,
                'user_title': answer.text_response or 'Sin título',
                'image_data': data.get('image_data', ''),
                'clinical_notes': q.dimension.description,
            }
        )

    dimension_results = []
    completed_count = 0
    for dim in dimensions:
        ans = by_dim.get(dim.id)
        has_drawing = bool(ans and (ans.response_data or {}).get('image_data'))
        if has_drawing or (ans and ans.text_response):
            completed_count += 1
            pct = 100.0
            level = 'Completado'
        else:
            pct = 0.0
            level = 'Pendiente'
        dimension_results.append(
            {
                'code': dim.code,
                'name': dim.name,
                'short_label': dim.short_label or dim.name,
                'score': pct,
                'level': level,
                'interpretation': (
                    f'Título/asociación registrada: "{ans.text_response}". {dim.description}'
                    if ans and ans.text_response
                    else dim.description
                ),
            }
        )

    completion_pct = round((completed_count / len(dimensions)) * 100.0, 1) if dimensions else 100.0
    payload = {
        'chart_type': 'bar',
        'projective_items': projective_items,
        'dimensions': dimension_results,
    }
    return payload, completion_pct, f'Protocolo Gráfico ({completed_count}/{len(dimensions)})'
