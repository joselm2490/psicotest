from assessments.models import Assessment
from .real_tests_seed import upsert_assessment, upsert_dimensions, upsert_mc_questions


def seed_cognitive_tests() -> None:
    _seed_raven()
    _seed_domino()
    _seed_wonderlic()
    _seed_terman()


def _seed_raven():
    a = upsert_assessment(
        'raven',
        {
            'title': 'Test de Matrices Progresivas de Raven (Escala General)',
            'subtitle': '20 matrices progresivas (Series A–E) con baremo en percentiles, rango I–V y discrepancia.',
            'description': (
                'Basado en el Test de Matrices Progresivas de J. C. Raven (Escala General para Adultos, 12 a 65 años) '
                'y la Teoría Bifactorial de Charles Spearman (Factor G general innato y leyes neogenéticas de '
                'educción de relaciones y correlatos). Evalúa las 5 series progresivas (A, B, C, D, E) con cálculo '
                'de percentil, rango diagnóstico (I–V) y verificación de consistencia por discrepancia (PS - PE = D, '
                'tolerancia +/-2). Versión digital abreviada de 20 reactivos (4 por serie; escala completa: 60 matrices).'
            ),
            'instructions': 'Vea cada figura a la cual le falta una parte y seleccione la pieza que completa correctamente la matriz lógica.',
            'category': Assessment.Category.COGNITIVE,
            'test_type': Assessment.TestType.RAVEN,
            'estimated_minutes': 15,
            'accent_color': 'sky',
            'is_active': True,
            'order': 8,
        },
    )
    # Limpiar dimensiones previas si tenían códigos antiguos (SER/ANA/LOG)
    a.dimensions.exclude(code__in=['A', 'B', 'C', 'D', 'E']).delete()
    dims = upsert_dimensions(
        a,
        [
            {'code': 'A', 'name': 'Serie A · Percepción y Discriminación', 'description': 'Educción de relaciones simples y percepción gestáltica de patrones continuos.', 'high': 'Excelente precisión perceptiva y discriminación de formas continuas.', 'mid': 'Buena capacidad para identificar patrones visuales básicos.', 'low': 'Conviene reforzar la observación sistemática de detalles y continuidad.'},
            {'code': 'B', 'name': 'Serie B · Analogías y Simetría', 'description': 'Educción de relaciones por analogía, simetría y cambios de orientación 2x2.', 'high': 'Alta capacidad para abstraer analogías y transformaciones simétricas.', 'mid': 'Desempeño adecuado en analogías figurales directas.', 'low': 'Dificultad al comparar transformaciones simultáneas entre pares.'},
            {'code': 'C', 'name': 'Serie C · Progresión y Alteración', 'description': 'Cambios progresivos en cantidad, tamaño, superposición y alteración del modelo.', 'high': 'Sólido manejo de progresiones múltiples y síntesis figural.', 'mid': 'Comprensión funcional de secuencias progresivas.', 'low': 'Requiere análisis más metódico al combinar dos reglas progresivas.'},
            {'code': 'D', 'name': 'Serie D · Permutaciones Lógicas', 'description': 'Reestructuración lógica y permutación de atributos por fila y columna (3x3).', 'high': 'Sobresaliente flexibilidad cognitiva y pensamiento analítico 3x3.', 'mid': 'Capacidad lógica adecuada para resolver permutaciones regulares.', 'low': 'Mayor dificultad para rastrear múltiples atributos por fila y columna.'},
            {'code': 'E', 'name': 'Serie E · Abstracción y Correlatos', 'description': 'Educción de correlatos complejos: operaciones lógicas, cancelación XOR y síntesis.', 'high': 'Razonamiento abstracto superior (alta saturación de Factor G).', 'mid': 'Buen desempeño en relaciones abstractas de complejidad media-alta.', 'low': 'Las operaciones abstractas de síntesis matricial presentan mayor reto.'},
        ],
    )
    items = [
        ('A', '[Serie A1] Fila 1: [○, ○○, ○○○] | Fila 2: [△, △△, △△△] | Fila 3: [□, □□, ?]', ['□', '□□□', '□□□□', '△△'], 1, 'Cada fila incrementa en 1 la cantidad del mismo símbolo: sigue □□□.'),
        ('A', '[Serie A2] Secuencia de rotación horaria: [↑, →, ↓, ←, ↑, ?]', ['→', '↓', '←', '↖'], 0, 'La flecha gira 90° en sentido horario en cada paso; después de ↑ sigue →.'),
        ('A', '[Serie A3] Matriz Fila 1: [●, ○, ●] | Fila 2: [■, □, ■] | Fila 3: [▲, △, ?]', ['○', '▲', '△', '■'], 1, 'Cada fila alterna relleno sólido, vacío y sólido manteniendo la figura: sigue ▲.'),
        ('A', '[Serie A4] Rotación antihoraria 45°: [↑, ↖, ←, ↙, ?]', ['↓', '↘', '→', '↖'], 0, 'Gira 45° en sentido antihorario en cada paso: tras ↙ sigue ↓.'),

        ('B', '[Serie B1] Fila 1: [◇◇◇◇, ◇◇◇, ◇◇] | Fila 2: [★★★★, ★★★, ★★] | Fila 3: [●●●●, ●●●, ?]', ['●', '●●', '●●●', '○'], 1, 'Cada fila disminuye en 1 elemento por columna: 4, 3, 2 → ●●.'),
        ('B', '[Serie B2] Fila 1: [A1, A2, A3] | Fila 2: [B2, B4, B6] | Fila 3: [C3, C6, ?]', ['C8', 'C9', 'C12', 'D9'], 1, 'Múltiplos por fila: ×1 (1,2,3), ×2 (2,4,6), ×3 (3,6,9) → C9.'),
        ('B', '[Serie B3] Analogía: [△] es a [▲] como [□] es a [?]', ['■', '○', '△', '◇'], 0, 'La transformación invierte contorno vacío a figura sólida manteniendo el cuadrado: ■.'),
        ('B', '[Serie B4] Matriz 2×2: Fila 1 [◐ → ◑] | Fila 2 [◒ → ?]', ['◓', '●', '○', '◐'], 0, 'El semicírculo gira 180° en cada fila; opuesto a ◒ es ◓.'),

        ('C', '[Serie C1] Suma de trazos: Fila 1 [|, ||, |||] | Fila 2 [+, ++, +++] | Fila 3 [×, ××, ?]', ['××', '×××', '+++', '|'], 1, 'La tercera columna suma los elementos de las columnas 1 y 2: ×××.'),
        ('C', '[Serie C2] Combinación de figuras: Fila 1 [○, +, ⊕] | Fila 2 [□, ×, ☒] | Fila 3 [△, •, ?]', ['△ con punto interior', '○ con cruz', '□ vacío', '▲ sólido'], 0, 'Columna 3 superpone Columna 1 y Columna 2: triángulo con punto interior.'),
        ('C', '[Serie C3] Progresión de lados: Fila 1 [Triángulo, Cuadrado, Pentágono] | Fila 2 [Cuadrado, Pentágono, Hexágono] | Fila 3 [Pentágono, Hexágono, ?]', ['Heptágono (7 lados)', 'Cuadrado', 'Círculo', 'Triángulo'], 0, 'Cada paso suma 1 lado: 5, 6 → Heptágono (7 lados).'),
        ('C', '[Serie C4] Tamaño y relleno: Fila 1 [▲ pequeño, △ mediano, △ grande] | Fila 2 [■ pequeño, □ mediano, □ grande] | Fila 3 [● pequeño, ○ mediano, ?]', ['○ grande', '● grande', '○ pequeño', '▲ grande'], 0, 'Cambia de relleno sólido a vacío y progresa en tamaño: ○ grande.'),

        ('D', '[Serie D1] Cada fila contiene {○, △, □}: Fila 1 [○, △, □] | Fila 2 [△, □, ○] | Fila 3 [□, ○, ?]', ['□', '○', '△', '◇'], 2, 'En la fila 3 falta △ para completar el conjunto {○, △, □}.'),
        ('D', '[Serie D2] Forma por fila + relleno por columna: Fila 1 [○, ◐, ●] | Fila 2 [△, ◬, ▲] | Fila 3 [□, ◧, ?]', ['■', '□', '●', '▲'], 0, 'Fila 3 usa cuadrados y la columna 3 usa relleno sólido: ■.'),
        ('D', '[Serie D3] Resta de elementos: Fila 1 [••••, ••, ••] | Fila 2 [•••, •, ••] | Fila 3 [•••••, ••, ?]', ['••', '•••', '••••', '•'], 1, 'Columna 1 menos Columna 2 = Columna 3: 5 - 2 = 3 puntos (•••).'),
        ('D', '[Serie D4] Permutación cíclica: Fila 1 [↑, →, ↓] | Fila 2 [→, ↓, ←] | Fila 3 [↓, ←, ?]', ['↑', '→', '↓', '←'], 0, 'Cada fila rota 90° en sentido horario respecto a la anterior: tras ← sigue ↑.'),

        ('E', '[Serie E1] Cancelación XOR (se eliminan trazos repetidos): Fila 1 [|+-, - , |+] | Fila 2 [×○, ○, ×] | Fila 3 [△□•, △•, ?]', ['□', '△', '•', '△□'], 0, 'La tercera columna conserva solo los elementos que aparecen en una sola de las dos primeras columnas: □.'),
        ('E', '[Serie E2] Suma de diagonales: Fila 1 [1, 3, 4] | Fila 2 [2, 5, 7] | Fila 3 [3, 7, ?]', ['9', '10', '11', '12'], 1, 'Columna 1 + Columna 2 = Columna 3 (3 + 7 = 10).'),
        ('E', '[Serie E3] Conteo neto (blancos +1, negros -1): Fila 1 [○○, ●, ○] | Fila 2 [○○○, ●●, ○] | Fila 3 [○○○○, ●, ?]', ['○○○', '○○', '○', '●●●'], 0, '4 blancos - 1 negro = 3 blancos (○○○).'),
        ('E', '[Serie E4] Triple regla (forma, cantidad, orientación): Fila 1 [1↑, 2→, 3↓] | Fila 2 [1→, 2↓, 3←] | Fila 3 [1↓, 2←, ?]', ['3↑', '3↓', '2↑', '4↑'], 0, 'Cantidad en columna 3 es 3; orientación tras ← es ↑: 3↑.'),
    ]
    upsert_mc_questions(a, dims, items)


def _seed_domino():
    a = upsert_assessment(
        'domino',
        {
            'title': 'Test de Dominó (D-48 / D-70)',
            'subtitle': '24 problemas de Factor G con baremo D-48/D-70 en percentiles y rango I–V.',
            'description': (
                'Basado en el Test de Dominó D-48 de Edgar Anstey (1944) y su versión paralela D-70 (F. Kowrousky y '
                'P. Rennes). Evalúa la inteligencia general (Factor G de Spearman) mediante razonamiento sistemático, '
                'inducción de leyes lógicas y aritmética modular (0–6) sin componente verbal ni cultural, sin penalización '
                'por errores u omisiones. Versión digital de 24 reactivos (escala estándar oficial: 44 ítems).'
            ),
            'instructions': 'Analiza las fichas [Superior|Inferior] y selecciona la ficha que completa la ley lógica. Recuerda que los valores son cíclicos del 0 al 6 (después del 6 sigue el 0).',
            'category': Assessment.Category.COGNITIVE,
            'test_type': Assessment.TestType.DOMINO,
            'estimated_minutes': 15,
            'accent_color': 'sky',
            'is_active': True,
            'order': 9,
        },
    )
    dims = upsert_dimensions(
        a,
        [
            {'code': 'PROG', 'name': 'Progresión Lineal y Cíclica', 'description': 'Series ascendentes, descendentes y aritmética modular 0-6.', 'high': 'Excelente agilidad numérica y detección de ciclos.', 'mid': 'Buen manejo de progresiones lineales.', 'low': 'Conviene practicar aritmética modular de 0 a 6.'},
            {'code': 'SIM', 'name': 'Simetría y Alternancia', 'description': 'Patrones en espejo, inversiones y series alternas.', 'high': 'Alta precisión para relaciones espaciales y simétricas.', 'mid': 'Comprensión adecuada de simetrías simples.', 'low': 'Dificultad en patrones alternos entre mitades.'},
            {'code': 'MAT', 'name': 'Matrices y Operaciones', 'description': 'Sumas, restas y relaciones cruzadas entre filas y columnas.', 'high': 'Excelente síntesis cuantitativa y lógica.', 'mid': 'Buen desempeño en operaciones directas.', 'low': 'Requiere mayor verificación de operaciones cruzadas.'},
        ],
    )
    items = [
        ('PROG', 'Serie ascendente: [1|2] → [2|3] → [3|4] → [4|5] → [?|?]', ['[5|6]', '[6|5]', '[4|6]', '[5|5]'], 0, 'Arriba y abajo suman +1 en cada ficha: [5|6].'),
        ('PROG', 'Serie cíclica (0 al 6): [4|1] → [5|2] → [6|3] → [0|4] → [?|?]', ['[1|5]', '[0|5]', '[2|5]', '[6|5]'], 0, 'Arriba suma +1 mod 7 (4,5,6,0 → 1) y abajo suma +1 (1,2,3,4 → 5): [1|5].'),
        ('PROG', 'Serie descendente: [6|5] → [5|4] → [4|3] → [3|2] → [?|?]', ['[2|1]', '[1|2]', '[2|0]', '[3|1]'], 0, 'Arriba y abajo restan 1 en cada paso: [2|1].'),
        ('PROG', 'Serie opuesta (suma constante 6): [6|0] → [5|1] → [4|2] → [3|3] → [?|?]', ['[2|4]', '[4|2]', '[2|3]', '[1|5]'], 0, 'Arriba resta 1 y abajo suma 1: [2|4].'),
        ('PROG', 'Saltos (+2 arriba, -1 abajo): [0|6] → [2|5] → [4|4] → [6|3] → [?|?]', ['[1|2]', '[0|2]', '[2|2]', '[1|3]'], 0, 'Arriba: 0,2,4,6 → +2 mod 7 = 1. Abajo: 6,5,4,3 → 2: [1|2].'),
        ('PROG', 'Diferencias crecientes (+1, +2, +3): [1|1] → [2|2] → [4|4] → [?|?]', ['[0|0]', '[6|6]', '[5|5]', '[1|1]'], 0, '1+1=2, 2+2=4, 4+3=7 ≡ 0 (mod 7): [0|0].'),
        ('PROG', 'Doble ciclo (-2 arriba, +3 abajo): [6|0] → [4|3] → [2|6] → [0|2] → [?|?]', ['[5|5]', '[5|4]', '[4|5]', '[6|5]'], 0, 'Arriba: 6,4,2,0 → -2 mod 7 = 5. Abajo: 0,3,6,2 → +3 mod 7 = 5: [5|5].'),
        ('PROG', 'Serie de paso +3 arriba y +1 abajo: [1|0] → [4|1] → [0|2] → [3|3] → [?|?]', ['[6|4]', '[5|4]', '[6|5]', '[0|4]'], 0, 'Arriba: 1,4,0,3 → +3 = 6. Abajo: 0,1,2,3 → 4: [6|4].'),

        ('SIM', 'Simetría en espejo: [2|5] · [3|4] · [4|3] · [?|?]', ['[5|2]', '[2|5]', '[4|4]', '[6|1]'], 0, 'Los extremos forman pares invertidos ([2|5] con [5|2]): [5|2].'),
        ('SIM', 'Alternancia invertida: [1|6] → [6|1] → [2|5] → [5|2] → [3|4] → [?|?]', ['[4|3]', '[3|4]', '[4|4]', '[2|3]'], 0, 'Cada par invierte la ficha anterior; tras [3|4] sigue [4|3].'),
        ('SIM', 'Constante arriba y salto alterno abajo (+1, +2): [3|1] → [3|2] → [3|4] → [3|5] → [?|?]', ['[3|0]', '[3|6]', '[4|6]', '[2|6]'], 0, 'Arriba es 3; abajo avanza +1,+2,+1,+2 (5+2=7 ≡ 0): [3|0].'),
        ('SIM', 'Serie cruzada (inferior pasa a superior): [2|5] → [5|1] → [1|4] → [4|0] → [?|?]', ['[0|3]', '[3|0]', '[0|4]', '[1|3]'], 0, 'Inferior (0) pasa arriba; abajo resta 1 mod 7 (5,1,4,0 → 3? No: 5→1(-4/+3), 1→4(+3), 4→0(+3), 0+3=3): [0|3].'),
        ('SIM', 'Pares repetidos ascendentes: [1|1] → [1|2] → [2|2] → [2|3] → [3|3] → [?|?]', ['[3|4]', '[4|3]', '[4|4]', '[3|5]'], 0, 'Alterna igual y +1 abajo: tras [3|3] sigue [3|4].'),
        ('SIM', 'Inversión + incremento: [0|1] → [2|0] → [0|3] → [4|0] → [?|?]', ['[0|5]', '[5|0]', '[0|4]', '[6|0]'], 0, 'El 0 alterna arriba/abajo y el otro número sube +1 en cada ficha (1,2,3,4 → 5): [0|5].'),
        ('SIM', 'Espejo de 6 fichas: [1|4] · [2|5] · [3|6] · [3|6] · [2|5] · [?|?]', ['[1|4]', '[4|1]', '[3|6]', '[0|3]'], 0, 'Simetría axial exacta respecto al centro: [1|4].'),
        ('SIM', 'Intercambio diagonal (+1): [1|3] → [4|2] → [3|5] → [6|4] → [?|?]', ['[5|0]', '[0|5]', '[5|6]', '[4|0]'], 0, 'Inferior+1 pasa arriba (4+1=5) y Superior+1 pasa abajo (6+1=7≡0): [5|0].'),

        ('MAT', 'Suma horizontal: Fila 1 [1|2] + [3|1] = [4|3] | Fila 2 [2|4] + [1|2] = [?|?]', ['[3|6]', '[3|5]', '[4|6]', '[2|6]'], 0, 'Se suman mitades superiores (2+1=3) e inferiores (4+2=6): [3|6].'),
        ('MAT', 'Resta horizontal: Fila 1 [6|5] - [2|1] = [4|4] | Fila 2 [5|6] - [3|2] = [?|?]', ['[2|4]', '[4|2]', '[2|3]', '[1|4]'], 0, '5-3=2 arriba y 6-2=4 abajo: [2|4].'),
        ('MAT', 'Suma total constante = 7 por ficha: [1|6], [2|5], [4|3], [?|?]', ['[0|0]', '[5|2]', '[3|3]', '[6|0]'], 1, 'Todas las fichas suman 7 (1+6, 2+5, 4+3, 5+2): [5|2].'),
        ('MAT', 'Matriz 2×2 (suma por columna = [6|6]): Col 1 [2|1] + [4|5] | Col 2 [3|4] + [?|?]', ['[3|2]', '[2|3]', '[4|2]', '[3|3]'], 0, '6-3=3 arriba y 6-4=2 abajo: [3|2].'),
        ('MAT', 'Producto mod 7: [2|3] → [4|6] → [1|5] | Siguiente con [2|2]: [2|2] → [4|4] → [?|?]', ['[1|1]', '[6|6]', '[0|0]', '[2|2]'], 0, 'Cada mitad se duplica mod 7: 4×2=8≡1: [1|1].'),
        ('MAT', 'Diferencia vertical: Arriba [5|4] y [2|1] dan [3|3] | [6|3] y [4|2] dan [?|?]', ['[2|1]', '[1|2]', '[2|2]', '[3|1]'], 0, '6-4=2 arriba y 3-2=1 abajo: [2|1].'),
        ('MAT', 'Suma cíclica en fila: [3|4] + [5|4] = [?|?] (módulo 7)', ['[1|1]', '[8|8]', '[1|0]', '[2|1]'], 0, '3+5=8≡1 arriba y 4+4=8≡1 abajo: [1|1].'),
        ('MAT', 'Promedio entero: Fila 1 [2|4] y [6|0] → [4|2] | Fila 2 [1|5] y [5|1] → [?|?]', ['[3|3]', '[4|4]', '[2|2]', '[6|6]'], 0, 'Promedio arriba (1+5)/2=3 y abajo (5+1)/2=3: [3|3].'),
    ]
    upsert_mc_questions(a, dims, items)


def _seed_wonderlic():
    a = upsert_assessment(
        'wonderlic',
        {
            'title': 'Test de Wonderlic (Evaluación Rápida · Forma A)',
            'subtitle': '30 reactivos cronometrados (12 min) con baremo oficial /50, ajuste por edad y diagnóstico.',
            'description': (
                'Basado en la Prueba Wonderlic de Evaluación Rápida (Forma A, Arthur S. Otis / C. F. Wonderlic, 1981). '
                'Evalúa la inteligencia general y agilidad mental en 12 minutos exactos a través de significado de palabras, '
                'analogías verbales, razonamiento lógico, series numéricas, aritmética y atención al detalle. '
                'Incluye proyección a escala oficial de 50 reactivos, ajuste por edad (Tabla 2) y diagnóstico '
                'normativo (Tabla 3 · Baremo Profesionistas). Versión digital de 30 reactivos.'
            ),
            'instructions': 'Responda la mayor cantidad de reactivos con precisión dentro del límite de 12 minutos. No se detenga demasiado en un solo problema.',
            'category': Assessment.Category.COGNITIVE,
            'test_type': Assessment.TestType.WONDERLIC,
            'estimated_minutes': 12,
            'accent_color': 'sky',
            'is_active': True,
            'order': 10,
        },
    )
    dims = upsert_dimensions(
        a,
        [
            {'code': 'LOG', 'name': 'Razonamiento Lógico', 'description': 'Deducción rápida y silogismos.', 'high': 'Alta velocidad de deducción.', 'mid': 'Razonamiento lógico funcional.', 'low': 'Conviene revisar premisas con calma.'},
            {'code': 'MAT', 'name': 'Matemáticas Básicas', 'description': 'Cálculo mental, porcentajes y proporciones.', 'high': 'Cálculo rápido y preciso.', 'mid': 'Manejo adecuado de operaciones cotidianas.', 'low': 'Reforzar cálculo mental bajo tiempo.'},
            {'code': 'VER', 'name': 'Comprensión Verbal', 'description': 'Sinónimos, antónimos y analogías.', 'high': 'Excelente precisión semántica.', 'mid': 'Vocabulario laboral adecuado.', 'low': 'Practicar relaciones verbales.'},
            {'code': 'ATN', 'name': 'Atención al Detalle', 'description': 'Comparación exacta de códigos, fechas y datos.', 'high': 'Muy alta precisión administrativa.', 'mid': 'Atención estable.', 'low': 'Revisar duplicados y dígitos con mayor cuidado.'},
        ],
    )
    items = [
        ('VER', 'AMENO es lo opuesto de:', ['Agradable', 'Tedioso', 'Breve', 'Claro'], 1, 'El antónimo directo de ameno (entretenido) es tedioso.'),
        ('MAT', 'Si 3 cuadernos cuestan $12, ¿cuánto costarán 7 cuadernos al mismo precio?', ['$24', '$28', '$30', '$36'], 1, 'Cada cuaderno cuesta $4; 7 × 4 = $28.'),
        ('LOG', 'En una fila, Ana está delante de Luis y Pedro está delante de Ana. ¿Quién va primero?', ['Ana', 'Luis', 'Pedro', 'No se sabe'], 2, 'Orden: Pedro → Ana → Luis.'),
        ('ATN', '¿Cuántos de estos pares son exactamente iguales? (4829-4829), (7103-7130), (9941-9941), (3052-3025)', ['1', '2', '3', '4'], 1, 'Son iguales el 1.° y el 3.°: 2 pares.'),
        ('MAT', 'Un artículo de $200 tiene un 15% de descuento. ¿Cuál es el precio final?', ['$170', '$180', '$185', '$165'], 0, '15% de 200 = 30; 200 - 30 = $170.'),
        ('VER', 'MÉDICO es a HOSPITAL como JUEZ es a:', ['Ley', 'Tribunal', 'Sentencia', 'Abogado'], 1, 'Relación de profesional a su lugar institucional.'),
        ('LOG', '¿Qué número sigue en la serie: 64, 32, 16, 8, ...?', ['6', '4', '2', '0'], 1, 'Cada término se divide entre 2: 8 / 2 = 4.'),
        ('ATN', 'Observe los siguientes pares de registros y señale cuántos son idénticos: (Calle Norte 418 - Calle Norte 418), (Av. Central 902 - Av. Central 920), (Plaza Sur 115 - Plaza Sur 115), (Pasaje Oeste 74 - Pasaje Este 74)', ['1', '2', '3', '4'], 1, 'Son idénticos el 1.° y el 3.°: 2 pares.'),
        ('MAT', 'Un tren recorre 90 km en 1 hora y 30 minutos. ¿Cuál es su velocidad promedio en km/h?', ['45 km/h', '60 km/h', '75 km/h', '90 km/h'], 1, '90 km / 1.5 horas = 60 km/h.'),
        ('VER', '¿Qué palabra no pertenece al grupo?', ['Trimestre', 'Semestre', 'Década', 'Kilómetro'], 3, 'Trimestre, semestre y década miden tiempo; kilómetro mide longitud.'),
        ('LOG', 'Si todos los documentos aprobados llevan sello, y este documento no lleva sello, entonces:', ['Fue aprobado', 'No fue aprobado', 'Es confidencial', 'Es borrador'], 1, 'Por modus tollens, no fue aprobado.'),
        ('ATN', 'Ordena alfabéticamente y señala cuál palabra queda en segundo lugar: Mesa, Marco, Menta, Muro', ['Marco', 'Menta', 'Mesa', 'Muro'], 1, 'Orden: 1. Marco, 2. Menta, 3. Mesa, 4. Muro.'),
        ('MAT', '¿Cuál es el 25% de 360?', ['75', '80', '90', '120'], 2, '360 / 4 = 90.'),
        ('VER', 'EFÍMERO significa:', ['Eterno', 'Pasajero o de corta duración', 'Pesado', 'Oscuro'], 1, 'Efímero es aquello que dura muy poco tiempo.'),
        ('LOG', 'Si A > B, B > C y D < C, ¿cuál es el menor de todos?', ['A', 'B', 'C', 'D'], 3, 'Orden: A > B > C > D.'),
        ('ATN', '¿Cuál fecha es la más antigua?', ['14/08/2024', '09/11/2023', '29/10/2023', '01/01/2024'], 2, '29/10/2023 es anterior a 09/11/2023 y a 2024.'),
        ('MAT', 'Si 4 telares fabrican 400 metros de tela en 5 horas, ¿cuántos metros fabrican 8 telares en 5 horas?', ['400', '600', '800', '1600'], 2, 'Al duplicar los telares en el mismo tiempo, se duplica la producción: 800.'),
        ('VER', 'PROLÍFICO es lo opuesto de:', ['Fértil', 'Estéril', 'Rápido', 'Amplio'], 1, 'Lo opuesto a prolífico (abundante/productivo) es estéril.'),
        ('LOG', 'Un reloj marca las 6:00. ¿Cuántos grados forman sus agujas?', ['90°', '120°', '150°', '180°'], 3, 'A las 6:00 están en línea recta opuesta: 180°.'),
        ('ATN', 'Cuenta cuántas veces aparece la letra "A" en la frase: "LA CASA BLANCA ESTÁ EN LA MONTAÑA"', ['8', '9', '10', '11'], 1, 'LA(1) CASA(2) BLANCA(2) ESTÁ(1) LA(1) MONTAÑA(2) = 9 veces.'),
        ('MAT', 'Una obra requiere 120 horas de trabajo. Si participan 6 personas por igual, ¿cuántas horas trabaja cada una?', ['15', '18', '20', '24'], 2, '120 / 6 = 20 horas.'),
        ('VER', 'CAPÍTULO es a LIBRO como ESCENA es a:', ['Actor', 'Obra de teatro', 'Cámara', 'Público'], 1, 'Relación parte-todo: capítulo compone un libro; escena compone una obra.'),
        ('LOG', '¿Qué número falta en la serie: 2, 5, 11, 23, 47, ...?', ['71', '89', '95', '94'], 2, 'Cada número se duplica y suma 1 (×2 + 1): 47×2 + 1 = 95.'),
        ('ATN', '¿Cuántos pares de apellidos son exactamente idénticos? (Gómez-Gómez), (Pérez-Peres), (Ríos-Ríos), (Díaz-Dias)', ['1', '2', '3', '4'], 1, 'Solo Gómez y Ríos coinciden exactamente con tilde y ortografía: 2.'),
        ('MAT', 'Si un salario de $800 aumenta un 10% y luego vuelve a aumentar un 10%, ¿cuál es el monto final?', ['$960', '$968', '$980', '$1000'], 1, '800 × 1.10 = 880; 880 × 1.10 = $968.'),
        ('VER', 'INMUTABLE significa:', ['Cambiante', 'Que no cambia o no se altera', 'Silencioso', 'Frágil'], 1, 'Inmutable es aquello que permanece sin cambio.'),
        ('LOG', 'Un niño tiene 5 años y su hermana tiene el doble de edad que él. Cuando el niño tenga 8 años, ¿qué edad tendrá su hermana?', ['16 años', '13 años', '10 años', '15 años'], 1, 'Diferencia de edad = 5 años; cuando el niño tenga 8, la hermana tendrá 8 + 5 = 13 años.'),
        ('ATN', '¿Qué número está exactamente a la mitad entre 17 y 45?', ['29', '30', '31', '32'], 2, '(17 + 45) / 2 = 62 / 2 = 31.'),
        ('MAT', 'Si el 15% de un número es 45, ¿cuál es ese número?', ['250', '300', '350', '450'], 1, '45 / 0.15 = 300.'),
        ('LOG', 'Si ayer fue jueves, ¿qué día será dentro de 10 días?', ['Domingo', 'Lunes', 'Martes', 'Miércoles'], 1, 'Si ayer fue jueves, hoy es viernes. 10 mod 7 = 3 días después de viernes: lunes.'),
    ]
    upsert_mc_questions(a, dims, items)


def _seed_terman():
    a = upsert_assessment(
        'terman-merrill',
        {
            'title': 'Test de Terman-Merrill (10 Series · Inteligencia)',
            'subtitle': '40 reactivos en las 10 subpruebas oficiales con CI Terman, niveles (M.B.–M.A.) y gráfica de rendimiento.',
            'description': (
                'Basado en la Prueba Psicométrica Terman-Merrill de Inteligencia (10 subtests con parámetro de tiempo). '
                'Evalúa Coeficiente Intelectual (CI), capacidad de aprendizaje, diagnóstico e interpretación a través '
                'de Información, Juicio, Vocabulario, Síntesis, Concentración, Análisis, Abstracción, Planeación, '
                'Ordenación y Anticipación. Clasifica cada serie en 7 niveles oficiales (M.B. a M.A.). '
                'Versión digital de 40 reactivos (4 por serie; escala completa oficial: 207 puntos).'
            ),
            'instructions': 'Resuelve cada reactivo de las 10 series seleccionando la única respuesta correcta.',
            'category': Assessment.Category.COGNITIVE,
            'test_type': Assessment.TestType.TERMAN,
            'estimated_minutes': 25,
            'accent_color': 'sky',
            'is_active': True,
            'order': 11,
        },
    )
    series_defs = [
        (
            'S1',
            'I. Información',
            'Nivel de información tomada del medio ambiente y uso de la memoria remota.',
            'Baja ambición intelectual o aprovechamiento limitado de la información del entorno y memoria remota.',
            'Uso funcional de conocimientos generales y memoria remota en situaciones cotidianas.',
            'Gran ambición intelectual, óptimo uso de la memoria remota y rápida asimilación de conceptos culturales.',
        ),
        (
            'S2',
            'II. Juicio',
            'Razonamiento lógico para apreciar situaciones sociales y sentido común.',
            'Dificultad para aplicar sentido común y juicio práctico ante situaciones sociales o normas establecidas.',
            'Criterio práctico adecuado para resolver situaciones cotidianas con objetividad.',
            'Excelente sentido común, juicio lógico y objetividad para comprender y responder en la práctica.',
        ),
        (
            'S3',
            'III. Vocabulario',
            'Capacidad para comprender conceptos expresados en palabras y riqueza del lenguaje.',
            'Vocabulario limitado o dificultad en la comprensión precisa de símbolos verbales y conceptos.',
            'Manejo verbal funcional adecuado para la comprensión y expresión laboral estándar.',
            'Excelente manejo de símbolos verbales, vocabulario amplio, pensamiento abstracto y alto nivel cultural.',
        ),
        (
            'S4',
            'IV. Síntesis',
            'Habilidad para resumir, relacionar información y abstraer ideas esenciales.',
            'Pensamiento concreto con dificultad para conceptualizar principios esenciales y clasificar material.',
            'Capacidad adecuada para identificar elementos esenciales y organizar información.',
            'Alta capacidad para conceptualizar principios, clasificar lógicamente y lograr un análisis profundo.',
        ),
        (
            'S5',
            'V. Concentración',
            'Capacidad de atención, manejo de números y resistencia a la distracción.',
            'Dificultad para sostener atención en operaciones aritméticas o ansiedad ante presión de tiempo.',
            'Manejo adecuado de operaciones cuantitativas básicas con concentración estable.',
            'Gran habilidad aritmética, manejo ágil de proporciones y alta precisión bajo presión de tiempo.',
        ),
        (
            'S6',
            'VI. Análisis',
            'Habilidad para desglosar la información, comprender frases y llegar a causas.',
            'Cultura limitada o dificultad para analizar el sentido de afirmaciones y juicios de realidad.',
            'Comprensión adecuada de enunciados y capacidad funcional para evaluar situaciones.',
            'Cultura amplia, comprensión ágil y juicio acertado de la realidad con memoria activa.',
        ),
        (
            'S7',
            'VII. Abstracción',
            'Capacidad de comprensión de conceptos, ideas y analogías abstractas.',
            'Dificultad para establecer analogías y semejanzas abstractas; toma de decisiones más lenta.',
            'Comprensión funcional de relaciones analógicas y conceptos verbales habituales.',
            'Gran habilidad para hallar analogías abstractas, proporciones y precisión conceptual ágil.',
        ),
        (
            'S8',
            'VIII. Planeación',
            'Anticipar situaciones, organizar material desestructurado y cuidar detalles.',
            'Dificultad para sostener atención fija, organizar material y sintetizar partes en un todo.',
            'Capacidad adecuada para ordenar información y seguir secuencias lógicas estructuradas.',
            'Excelente atención al detalle, organización lógica rápida y soluciones creativas con iniciativa.',
        ),
        (
            'S9',
            'IX. Ordenación',
            'Discriminación lógica, jerarquización de conceptos y seguimiento de procedimientos.',
            'Limitación en la conceptualización y clasificación jerárquica; análisis más superficial.',
            'Ordenación lógica funcional de conceptos y seguimiento adecuado de procedimientos.',
            'Rapidez de conceptualización, precisión para jerarquizar diferencias y organización sistemática.',
        ),
        (
            'S10',
            'X. Anticipación',
            'Análisis cuantitativo, deducción de series numéricas y atención sostenida.',
            'Baja atención a los detalles cuantitativos y dificultad para deducir reglas numéricas bajo presión.',
            'Desempeño promedio en seriación numérica y atención sostenida.',
            'Aptitud especial para razonar con cantidades, abstraer principios numéricos y sostener la concentración.',
        ),
    ]
    dims = upsert_dimensions(
        a,
        [
            {'code': c, 'name': n, 'description': d, 'low': low_i, 'mid': mid_i, 'high': high_i}
            for c, n, d, low_i, mid_i, high_i in series_defs
        ],
    )
    items = [
        ('S1', '[Serie I] ¿Cuál es el órgano encargado de bombear la sangre por todo el cuerpo?', ['Pulmón', 'Corazón', 'Hígado', 'Riñón'], 1, 'El corazón impulsa la circulación sanguínea.'),
        ('S1', '[Serie I] ¿Cuántos días tiene un año bisiesto?', ['364', '365', '366', '360'], 2, 'Un año bisiesto suma el 29 de febrero: 366 días.'),
        ('S1', '[Serie I] ¿Qué gas respiramos principalmente para vivir?', ['Nitrógeno puro', 'Oxígeno', 'Dióxido de carbono', 'Helio'], 1, 'El oxígeno es esencial para la respiración celular.'),
        ('S1', '[Serie I] ¿Cuál es el continente más grande del planeta?', ['África', 'América', 'Asia', 'Europa'], 2, 'Asia es el continente de mayor extensión territorial.'),

        ('S2', '[Serie II] Si encuentras un sobre cerrado con dirección y estampilla en la calle, lo más sensato es:', ['Abrirlo para ver qué tiene', 'Depositarlo en el correo', 'Tirarlo a la basura', 'Guardarlo'], 1, 'Criterio cívico: enviarlo por correo.'),
        ('S2', '[Serie II] ¿Por qué las ambulancias llevan sirena y luces?', ['Por estética', 'Para pedir paso en emergencias', 'Para ahorrar combustible', 'Para medir velocidad'], 1, 'Alertan al tránsito para abrir paso rápidamente.'),
        ('S2', '[Serie II] Si detectas olor a gas al entrar a una habitación cerrada, debes primero:', ['Encender un fósforo', 'Abrir ventanas y cerrar la llave del gas', 'Prender la luz eléctrica', 'Cerrar la puerta y dormir'], 1, 'Ventilar y cortar el suministro sin generar chispas.'),
        ('S2', '[Serie II] ¿Por qué se firman contratos por escrito en los negocios?', ['Para gastar papel', 'Para dejar constancia clara de derechos y deberes', 'Para retrasar el pago', 'Por simple tradición'], 1, 'Brindan seguridad jurídica a ambas partes.'),

        ('S3', '[Serie III] ¿Qué significa "INÉDITO"?', ['Repetido muchas veces', 'Nunca antes publicado o conocido', 'Muy antiguo', 'Fácil de olvidar'], 1, 'Inédito significa no publicado antes.'),
        ('S3', '[Serie III] El sinónimo más cercano de "PRUDENTE" es:', ['Temerario', 'Sensato', 'Ruidoso', 'Impulsivo'], 1, 'Prudente equivale a sensato y precavido.'),
        ('S3', '[Serie III] El antónimo de "ALTRUISTA" es:', ['Generoso', 'Egoísta', 'Amable', 'Valiente'], 1, 'Altruista busca el bien ajeno; egoísta solo el propio.'),
        ('S3', '[Serie III] ¿Qué significa "PERSPICAZ"?', ['Que percibe detalles con agudeza y rapidez', 'Que habla demasiado', 'Que olvida todo', 'Que evita el trabajo'], 0, 'Perspicaz denota agudeza mental y observación.'),

        ('S4', '[Serie IV] ¿Qué tienen en común "Brújula, Reloj y Termómetro"?', ['Todos miden temperatura', 'Son instrumentos de medición u orientación', 'Solo funcionan de noche', 'Son muebles'], 1, 'Instrumentos técnicos de medición u orientación.'),
        ('S4', '[Serie IV] ¿Cuál elemento es indispensable para que exista un "Contrato"?', ['Un viaje', 'Un acuerdo de voluntades', 'Una fotografía', 'Un edificio'], 1, 'Sin acuerdo de partes no hay contrato.'),
        ('S4', '[Serie IV] ¿Qué tienen en común "Democracia, Monarquía y República"?', ['Son formas de gobierno', 'Son idiomas', 'Son continentes', 'Son ciencias'], 0, 'Todas son formas de organización política o gobierno.'),
        ('S4', '[Serie IV] ¿Qué elemento no puede faltar en una "Orquesta"?', ['Músicos / Instrumentos', 'Pinturas al óleo', 'Semáforos', 'Libros contables'], 0, 'Sin músicos o instrumentos no existe orquesta.'),

        ('S5', '[Serie V] A 2 por 5 pesos, ¿cuántos lápices pueden comprarse con 50 pesos?', ['10', '20', '25', '50'], 1, '50 / 5 = 10 grupos de 2 = 20 lápices.'),
        ('S5', '[Serie V] ¿Cuántas horas tardaría un automóvil en recorrer 660 kilómetros a la velocidad de 60 kilómetros por hora?', ['9 horas', '10 horas', '11 horas', '12 horas'], 2, '660 / 60 = 11 horas.'),
        ('S5', '[Serie V] Si un hombre corre 100 metros en 10 segundos, ¿cuántos metros correrá como promedio en 1/5 de segundo?', ['1 metro', '2 metros', '5 metros', '10 metros'], 1, '10 m/s × 0.2 s = 2 metros.'),
        ('S5', '[Serie V] Un hombre gasta 1/4 de su sueldo en casa y alimentos y 4/8 en otros gastos. ¿Qué tanto por ciento de su sueldo ahorra?', ['15%', '20%', '25%', '50%'], 2, '1/4 + 4/8 = 3/4 (75% gastado); ahorra 25%.'),

        ('S6', '[Serie VI] "Todos los metales conducen electricidad; el cobre es un metal." ¿El cobre conduce electricidad?', ['Sí, necesariamente', 'No', 'Solo de noche', 'No puede saberse'], 0, 'Deducción silogística válida: Sí.'),
        ('S6', '[Serie VI] Si hoy es martes, ¿qué día será pasado mañana?', ['Miércoles', 'Jueves', 'Viernes', 'Sábado'], 1, 'Martes + 2 días = Jueves.'),
        ('S6', '[Serie VI] "Ningún mamífero es pez; la ballena es un mamífero." Por lo tanto:', ['La ballena es un pez', 'La ballena no es un pez', 'Todos los peces son ballenas', 'No se puede concluir'], 1, 'Deducción categórica válida.'),
        ('S6', '[Serie VI] Si es falso que "todos los asistentes llegaron tarde", entonces:', ['Ninguno llegó temprano', 'Al menos uno llegó a tiempo', 'Todos faltaron', 'Nadie asistió'], 1, 'La negación de "todos" implica que al menos uno no llegó tarde.'),

        ('S7', '[Serie VII] SEMILLA es a ÁRBOL como HUEVO es a:', ['Nido', 'Ave', 'Pluma', 'Rama'], 1, 'Relación de origen a organismo desarrollado.'),
        ('S7', '[Serie VII] OÍDO es a SONIDO como OJO es a:', ['Color / Luz', 'Olfato', 'Tacto', 'Voz'], 0, 'Órgano sensorial y estímulo percibido.'),
        ('S7', '[Serie VII] TIMÓN es a BARCO como VOLANTE es a:', ['Carretera', 'Automóvil', 'Llanta', 'Semáforo'], 1, 'Elemento de dirección de un vehículo.'),
        ('S7', '[Serie VII] ESCULTOR es a MÁRMOL como PINTOR es a:', ['Lienzo / Pintura', 'Martillo', 'Partitura', 'Plano'], 0, 'Profesional artístico y su soporte o material.'),

        ('S8', '[Serie VIII] Ordena lógicamente: "1. Cosechar  2. Sembrar  3. Regar"', ['1-2-3', '2-3-1', '3-1-2', '2-1-3'], 1, 'Primero sembrar (2), luego regar (3) y finalmente cosechar (1).'),
        ('S8', '[Serie VIII] Ordena para formar una oración coherente: "los / analizan / psicólogos / pruebas / las"', ['psicólogos los analizan las pruebas', 'los psicólogos analizan las pruebas', 'las pruebas los psicólogos analizan', 'analizan los pruebas las psicólogos'], 1, '"Los psicólogos analizan las pruebas".'),
        ('S8', '[Serie VIII] Ordena el proceso clínico: "1. Diagnóstico  2. Entrevista  3. Tratamiento"', ['1-2-3', '2-1-3', '3-2-1', '2-3-1'], 1, 'Entrevista (2) → Diagnóstico (1) → Tratamiento (3).'),
        ('S8', '[Serie VIII] Ordena: "1. Enviar correo  2. Redactar mensaje  3. Verificar destinatario"', ['2-3-1', '1-2-3', '3-1-2', '1-3-2'], 0, 'Redactar (2) → Verificar destinatario (3) → Enviar (1).'),

        ('S9', '[Serie IX] ¿Cuál palabra NO corresponde al grupo: "Enero, Marzo, Jueves, Agosto"?', ['Enero', 'Marzo', 'Jueves', 'Agosto'], 2, 'Jueves es día de la semana; los demás son meses.'),
        ('S9', '[Serie IX] ¿Qué palabra sobra: "Correr, Saltar, Caminar, Silla"?', ['Correr', 'Saltar', 'Caminar', 'Silla'], 3, 'Silla es un objeto; los demás son verbos de desplazamiento.'),
        ('S9', '[Serie IX] ¿Cuál término no pertenece: "Violín, Guitarra, Piano, Pincel"?', ['Violín', 'Guitarra', 'Piano', 'Pincel'], 3, 'Pincel es herramienta de pintura; los demás son instrumentos musicales.'),
        ('S9', '[Serie IX] ¿Qué palabra es distinta: "Rojo, Azul, Verde, Triángulo"?', ['Rojo', 'Azul', 'Verde', 'Triángulo'], 3, 'Triángulo es figura geométrica; los demás son colores.'),

        ('S10', '[Serie X] ¿Qué número continúa: 5, 10, 20, 40, ...?', ['60', '70', '80', '100'], 2, 'Cada término se multiplica por 2: 40 × 2 = 80.'),
        ('S10', '[Serie X] ¿Qué número falta: 100, 95, 85, 70, ...?', ['50', '55', '60', '45'], 0, 'Restas crecientes (-5, -10, -15, -20): 70 - 20 = 50.'),
        ('S10', '[Serie X] ¿Qué número continúa: 1, 4, 9, 16, 25, ...?', ['30', '32', '36', '49'], 2, 'Cuadrados perfectos (1², 2², 3², 4², 5², 6² = 36).'),
        ('S10', '[Serie X] ¿Qué número sigue: 3, 6, 5, 10, 9, 18, ...?', ['17', '20', '27', '36'], 0, 'Alterna ×2 y -1: 18 - 1 = 17.'),
    ]
    upsert_mc_questions(a, dims, items)
