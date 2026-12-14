from assessments.models import Assessment, Choice, Dimension, Question


def upsert_assessment(slug: str, defaults: dict) -> Assessment:
    assessment, _ = Assessment.objects.update_or_create(slug=slug, defaults=defaults)
    return assessment


def upsert_dimensions(assessment: Assessment, dims: list[dict]) -> dict[str, Dimension]:
    dim_map = {}
    for order, d in enumerate(dims, start=1):
        obj, _ = Dimension.objects.update_or_create(
            assessment=assessment,
            code=d['code'],
            defaults={
                'name': d['name'],
                'short_label': d.get('short_label', d['name'][:40]),
                'description': d['description'],
                'high_interpretation': d.get('high', ''),
                'mid_interpretation': d.get('mid', ''),
                'low_interpretation': d.get('low', ''),
                'order': order,
            },
        )
        dim_map[d['code']] = obj
    return dim_map


def upsert_mc_questions(assessment: Assessment, dim_map: dict, items: list[tuple]) -> None:
    """Create or update multiple-choice questions: (dim_code, text, options, correct_idx, explanation)."""
    orders = []
    for idx, (dim_code, text, options, correct_idx, explanation) in enumerate(items, start=1):
        orders.append(idx)
        q, _ = Question.objects.update_or_create(
            assessment=assessment,
            order=idx,
            defaults={
                'dimension': dim_map[dim_code],
                'text': text,
                'question_type': Question.QuestionType.MULTIPLE_CHOICE,
                'is_reversed': False,
                'explanation': explanation,
            },
        )
        q.choices.all().delete()
        labels = ['A', 'B', 'C', 'D', 'E', 'F']
        Choice.objects.bulk_create(
            [
                Choice(
                    question=q,
                    label=labels[i],
                    text=opt,
                    is_correct=(i == correct_idx),
                    order=i + 1,
                )
                for i, opt in enumerate(options)
            ]
        )
    assessment.questions.exclude(order__in=orders).delete()


def upsert_trichotomous_questions(assessment: Assessment, dim_map: dict, items: list[tuple]) -> None:
    """Create or update Sí / ? / No items, or objective 3-choice items (Factor B in 16PF-5)."""
    orders = []
    labels = ['A', 'B', 'C', 'D', 'E']
    for idx, item in enumerate(items, start=1):
        orders.append(idx)
        if len(item) == 5:
            dim_code, text, options, correct_idx, explanation = item
            q, _ = Question.objects.update_or_create(
                assessment=assessment,
                order=idx,
                defaults={
                    'dimension': dim_map[dim_code],
                    'text': text,
                    'question_type': Question.QuestionType.MULTIPLE_CHOICE,
                    'is_reversed': False,
                    'explanation': explanation,
                },
            )
            q.choices.all().delete()
            Choice.objects.bulk_create(
                [
                    Choice(
                        question=q,
                        label=labels[i],
                        text=opt,
                        is_correct=(i == correct_idx),
                        order=i + 1,
                    )
                    for i, opt in enumerate(options)
                ]
            )
        else:
            dim_code, text, is_reversed = item
            q, _ = Question.objects.update_or_create(
                assessment=assessment,
                order=idx,
                defaults={
                    'dimension': dim_map[dim_code],
                    'text': text,
                    'question_type': Question.QuestionType.TRICHOTOMOUS,
                    'is_reversed': is_reversed,
                    'explanation': '',
                },
            )
            q.choices.all().delete()
    assessment.questions.exclude(order__in=orders).delete()


def upsert_forced_choice_blocks(assessment: Assessment, dim_map: dict, blocks: list[list[tuple[str, str]]]) -> None:
    """Create or update 4-word forced-choice blocks for DISC / Cleaver."""
    first_dim = next(iter(dim_map.values()))
    orders = []
    for idx, words in enumerate(blocks, start=1):
        orders.append(idx)
        q, _ = Question.objects.update_or_create(
            assessment=assessment,
            order=idx,
            defaults={
                'dimension': first_dim,
                'text': f'Grupo {idx} de {len(blocks)}: Selecciona el descriptor que MÁS te representa (+) y el que MENOS te representa (-).',
                'question_type': Question.QuestionType.FORCED_CHOICE,
                'is_reversed': False,
                'explanation': '',
            },
        )
        q.choices.all().delete()
        Choice.objects.bulk_create(
            [
                Choice(question=q, label=dim_code, text=word, is_correct=False, order=i)
                for i, (dim_code, word) in enumerate(words, start=1)
            ]
        )
    assessment.questions.exclude(order__in=orders).delete()


def seed_personality_tests() -> None:
    _seed_disc()
    _seed_cleaver()
    _seed_16pf()
    _seed_ipv()


def _seed_disc():
    a = upsert_assessment(
        'disc',
        {
            'title': 'Test Conductual DISC',
            'subtitle': 'Modelo DISC (Marston / ICL): 24 grupos ipsativos para Dominancia, Influencia, Estabilidad y Cumplimiento.',
            'description': (
                'Evaluación conductual basada en el Modelo DISC de William Marston y el marco de diagnóstico '
                'de perfiles primarios y secundarios (Dominancia, Influencia, Estabilidad y Cumplimiento). '
                'Identifica tu estilo de acción, comunicación, ritmo de trabajo y apego a normas.'
            ),
            'instructions': (
                'Lea con atención y elija en cada grupo la frase que MÁS se ajusta a su forma de pensar, sentir o actuar en el trabajo (+); '
                'después revise las tres frases restantes y escoja la que MENOS se ajusta (-).'
            ),
            'category': Assessment.Category.PERSONALITY,
            'test_type': Assessment.TestType.DISC,
            'estimated_minutes': 10,
            'accent_color': 'teal',
            'is_active': True,
            'order': 4,
        },
    )
    dims = upsert_dimensions(
        a,
        [
            {
                'code': 'D',
                'name': 'Dominancia',
                'description': 'Orientación a desafíos, control de situaciones, toma de decisiones rápida y foco en resultados.',
                'high': 'Perfil decidido, directo, competitivo y orientado al logro inmediato de metas; asume el liderazgo con firmeza ante retos.',
                'mid': 'Equilibrio funcional entre asertividad ejecutiva y apertura al consenso del equipo.',
                'low': 'Estilo reflexivo, prudente y colaborador que evita confrontaciones innecesarias y mide riesgos antes de actuar.',
            },
            {
                'code': 'I',
                'name': 'Influencia',
                'description': 'Orientación a la interacción social, persuasión, optimismo, expresividad y motivación del entorno.',
                'high': 'Comunicación entusiasta, carismática y persuasiva; genera redes de confianza y dinamiza entornos grupales.',
                'mid': 'Trato cordial y comunicativo que adapta el nivel de expresividad según el contexto profesional.',
                'low': 'Estilo reservado, objetivo y centrado en hechos concretos más que en la interacción social continua.',
            },
            {
                'code': 'S',
                'name': 'Estabilidad (Serenidad)',
                'description': 'Orientación al ritmo constante, solidez, paciencia, lealtad y armonía en el equipo.',
                'high': 'Alta estabilidad, escucha activa, paciencia y cooperación sostenida; aporta calma y continuidad operativa.',
                'mid': 'Combina constancia en procesos con disposición gradual hacia los cambios cuando están bien comunicados.',
                'low': 'Ritmo ágil e inquieto, con marcada preferencia por la variedad, la urgencia y los cambios frecuentes.',
            },
            {
                'code': 'C',
                'name': 'Cumplimiento (Conciencia)',
                'description': 'Orientación a la precisión, análisis sistemático, calidad técnica y respeto a normas y procedimientos.',
                'high': 'Alta rigurosidad analítica, atención al detalle, método y apego estricto a estándares de calidad.',
                'mid': 'Respeta normas y procedimientos manteniendo flexibilidad práctica cuando la situación lo requiere.',
                'low': 'Enfoque independiente, intuitivo y orientado a la visión global por encima de reglas rígidas.',
            },
        ],
    )
    blocks = [
        [('S', 'Amigable, gentil'), ('I', 'Persuasivo, convincente'), ('C', 'Humilde, reservado, modesto'), ('D', 'Original, innovador, diferente')],
        [('I', 'Atractivo, simpático, agradable'), ('C', 'Cooperativo, está de acuerdo'), ('D', 'Terco, combativo'), ('S', 'Dulce, complaciente')],
        [('C', 'Fácil de guiar, seguidor'), ('D', 'Directo, retador'), ('S', 'Leal, devoto, fiel'), ('I', 'Encantador')],
        [('C', 'Abierto de mente, receptivo'), ('S', 'Considerado, le gusta ayudar'), ('D', 'Voluntarioso, carácter fuerte'), ('I', 'Alegre, divertido')],
        [('I', 'Jovial, bromista'), ('C', 'Preciso, exacto'), ('D', 'Decidido, determinado, audaz'), ('S', 'Estable, temperamento tranquilo')],
        [('D', 'Competitivo, busca ganar'), ('C', 'Considerado, con tacto'), ('I', 'Extrovertido'), ('S', 'Armonioso, busca el acuerdo')],
        [('C', 'Exigente, difícil de satisfacer'), ('S', 'Obediente, acomedido'), ('D', 'Dedicado, determinado'), ('I', 'Bromista, divertido')],
        [('D', 'Valiente, temerario'), ('I', 'Inspirador, motivador'), ('S', 'Obediente, cede fácilmente'), ('C', 'Tímido, callado')],
        [('I', 'Sociable'), ('S', 'Paciente, tolerante, estable'), ('D', 'Autosuficiente, independiente'), ('C', 'De bajo perfil, reservado')],
        [('D', 'Aventurero, toma riesgos'), ('C', 'Receptivo, abierto'), ('I', 'Cordial, cálido, amistoso'), ('S', 'Moderado, evita extremos')],
        [('I', 'Expresivo, habla mucho'), ('C', 'Controlado, poco expresivo'), ('S', 'Sistemático, rutinario'), ('D', 'Decidido, firme en decisiones')],
        [('I', 'Refinado, elegante al hablar'), ('D', 'Busca retos, toma riesgos'), ('C', 'Diplomático, con tacto'), ('S', 'Satisfecho, contento, cómodo')],
        [('D', 'Agresivo, desafiante'), ('I', 'Entretenido'), ('S', 'Ingenuo'), ('C', 'Temeroso, preocupado')],
        [('C', 'Cuidadoso, cauteloso'), ('D', 'Determinado, decidido, firme'), ('I', 'Convincente, seguro'), ('S', 'Busca satisfacer a los demás')],
        [('I', 'Entusiasta, le pone ganas'), ('D', 'Impaciente, ansioso'), ('S', 'Amistoso, logra acuerdos'), ('C', 'Enérgico, vivaz, entusiasta')],
        [('I', 'Tiene autoconfianza'), ('S', 'Comprensivo, compasivo'), ('C', 'Tolerante'), ('D', 'Asertivo, agresivo, directo')],
        [('C', 'Muy disciplinado'), ('S', 'Generoso, comparte'), ('I', 'Animado, expresivo'), ('D', 'No le gusta perder')],
        [('I', 'Admirable'), ('S', 'Amable, deseoso de ayudar'), ('C', 'Resignado, no lucha'), ('D', 'Fuerte de carácter, poderoso')],
        [('C', 'Respetuoso'), ('D', 'Explorador, innovador'), ('I', 'Optimista, positivo'), ('S', 'Complaciente, ayuda')],
        [('D', 'Polémico, confrontante'), ('C', 'Adaptable, flexible'), ('S', 'Relajado, calmado, tranquilo'), ('I', 'Despreocupado, descomplicado')],
        [('I', 'Confiado, tiene fe'), ('S', 'Contento, satisfecho'), ('D', 'Positivo, no duda'), ('C', 'Pacífico, tranquilo')],
        [('I', 'Socialmente hábil'), ('C', 'Educado, culto, conocedor'), ('D', 'Vigoroso, enérgico'), ('S', 'Tolerante, comprensivo')],
        [('I', 'Agradable'), ('C', 'Exacto, correcto, preciso'), ('D', 'Tiene opiniones claras'), ('S', 'Reservado, controlado, parco')],
        [('D', 'Impaciente, no descansa'), ('S', 'Sociable, amable'), ('I', 'Popular, apreciado'), ('C', 'Ordenado, organizado')],
    ]
    upsert_forced_choice_blocks(a, dims, blocks)


def _seed_cleaver():
    a = upsert_assessment(
        'cleaver',
        {
            'title': 'Test de Cleaver (Comportamiento Laboral)',
            'subtitle': 'Técnica Cleaver (J.P. Cleaver): 24 grupos ipsativos de Autodescripción (T, M y L).',
            'description': (
                'Técnica Cleaver auténtica en 24 grupos de cuatro términos de elección forzada. '
                'Evalúa el comportamiento diario natural (T), la motivación proyectada (M) y la reacción bajo presión (L) '
                'en los factores Dominio/Empuje (D), Influencia (I), Constancia (S) y Apego a Normas (C).'
            ),
            'instructions': (
                'Examine las cuatro palabras de cada serie y seleccione la que MEJOR lo describa (+) '
                'y una distinta que MENOS lo describa (-). Asegúrese de marcar exactamente una (+) y una (-) por grupo.'
            ),
            'category': Assessment.Category.PERSONALITY,
            'test_type': Assessment.TestType.CLEAVER,
            'estimated_minutes': 12,
            'accent_color': 'indigo',
            'is_active': True,
            'order': 5,
        },
    )
    dims = upsert_dimensions(
        a,
        [
            {'code': 'D', 'name': 'Dominio o Empuje (D)', 'description': 'Capacidad de liderazgo, lograr resultados, aceptar retos, superar problemas y tener iniciativa.', 'high': 'Atraído por los retos, directo, competitivo y orientado al logro; asume el mando rápidamente ante situaciones difíciles.', 'mid': 'Equilibra iniciativa ejecutiva con prudencia y apertura al criterio del equipo.', 'low': 'Reflexivo, modesto y cauteloso; prefiere ambientes seguros, análisis previo y evitar confrontaciones.'},
            {'code': 'I', 'name': 'Influencia (I)', 'description': 'Habilidad para relacionarse con la gente, persuadir y motivarla hacia objetivos específicos.', 'high': 'Persuasivo, sociable, optimista y cálido; construye relaciones rápidas y motiva mediante el contacto humano.', 'mid': 'Comunicación cordial y adaptable según las necesidades del entorno laboral.', 'low': 'Objetivo, lógico y reservado; prefiere trabajar con hechos concretos o en tareas técnicas individuales.'},
            {'code': 'S', 'name': 'Constancia (S)', 'description': 'Capacidad para realizar trabajos de manera continua, estable y con ritmo sostenido.', 'high': 'Paciente, leal, predecible y estable; mantiene la calma y la continuidad operativa incluso en tareas rutinarias.', 'mid': 'Combina constancia en sus funciones con capacidad de ajuste gradual ante cambios.', 'low': 'Activo, flexible y orientado a la variedad; se adapta rápido a múltiples actividades y cambios frecuentes.'},
            {'code': 'C', 'name': 'Apego a Normas (C)', 'description': 'Habilidad para desarrollar trabajos respetando normas, procedimientos y estándares de calidad.', 'high': 'Sistemático, ordenado, preciso y diplomático; sigue procedimientos establecidos y cuida cada detalle.', 'mid': 'Respeta lineamientos y controles manteniendo sentido práctico ante imprevistos.', 'low': 'Independiente, desinhibido y orientado a resultados; prefiere autonomía y enfoques poco convencionales.'},
        ],
    )
    blocks = [
        [('I', 'Persuasivo'), ('S', 'Gentil'), ('C', 'Humilde'), ('D', 'Original')],
        [('D', 'Agresivo'), ('I', 'Alma de la fiesta'), ('S', 'Comodino'), ('C', 'Temeroso')],
        [('S', 'Agradable'), ('C', 'Temeroso de Dios'), ('D', 'Tenaz'), ('I', 'Atractivo')],
        [('C', 'Cauteloso'), ('D', 'Determinado'), ('I', 'Convincente'), ('S', 'Bonachón')],
        [('C', 'Dócil'), ('D', 'Atrevido'), ('S', 'Leal'), ('I', 'Encantador')],
        [('S', 'Dispuesto'), ('D', 'Deseoso'), ('C', 'Consecuente'), ('I', 'Entusiasta')],
        [('D', 'Fuerza de voluntad'), ('C', 'Mente abierta'), ('S', 'Complaciente'), ('I', 'Animoso')],
        [('I', 'Confiado'), ('S', 'Simpatizador'), ('C', 'Tolerante'), ('D', 'Afirmativo')],
        [('S', 'Ecuánime'), ('C', 'Preciso'), ('D', 'Nervioso'), ('I', 'Jovial')],
        [('C', 'Disciplinado'), ('S', 'Generoso'), ('I', 'Animoso y activo'), ('D', 'Persistente')],
        [('D', 'Competitivo'), ('I', 'Alegre'), ('S', 'Considerado'), ('C', 'Armonioso')],
        [('I', 'Admirable'), ('S', 'Bondadoso'), ('C', 'Resignado'), ('D', 'Carácter firme')],
        [('S', 'Obediente'), ('C', 'Quisquilloso'), ('D', 'Inconquistable'), ('I', 'Juguetón')],
        [('C', 'Respetuoso'), ('D', 'Emprendedor'), ('I', 'Optimista'), ('S', 'Servicial')],
        [('D', 'Valiente'), ('I', 'Inspirador'), ('S', 'Sumiso'), ('C', 'Tímido')],
        [('C', 'Adaptable'), ('D', 'Disputador'), ('S', 'Indiferente'), ('I', 'Sangre liviana')],
        [('I', 'Amiguero'), ('S', 'Paciente'), ('D', 'Confianza en sí mismo'), ('C', 'Mesurado para hablar')],
        [('S', 'Conforme'), ('C', 'Confiable'), ('I', 'Pacífico'), ('D', 'Positivo')],
        [('D', 'Aventurero'), ('C', 'Receptivo'), ('I', 'Cordial'), ('S', 'Moderado')],
        [('S', 'Indulgente'), ('C', 'Esteta'), ('D', 'Vigoroso'), ('I', 'Sociable')],
        [('I', 'Parlanchín'), ('C', 'Controlado'), ('S', 'Convencional'), ('D', 'Decisivo')],
        [('S', 'Cohibido'), ('C', 'Exacto'), ('D', 'Franco'), ('I', 'Buen compañero')],
        [('C', 'Diplomático'), ('D', 'Audaz'), ('I', 'Refinado'), ('S', 'Satisfecho')],
        [('D', 'Inquieto'), ('I', 'Popular'), ('S', 'Buen vecino'), ('C', 'Devoto')],
    ]
    upsert_forced_choice_blocks(a, dims, blocks)


def _seed_16pf():
    a = upsert_assessment(
        '16pf',
        {
            'title': 'Cuestionario Factorial de Personalidad 16PF-5 (Forma Abreviada)',
            'subtitle': '16 escalas primarias (Factor B objetivo), 5 dimensiones globales y 3 estilos de respuesta en decatipos.',
            'description': (
                'Basado en el 16PF-5 de R. B. Cattell, A. K. S. Cattell y H. E. P. Cattell '
                '(adaptación española de Nicolás Seisdedos Cubero, TEA Ediciones). '
                'Evalúa 16 rasgos bipolares de primer orden (con Factor B objetivo de razonamiento), 5 dimensiones globales '
                '(Extraversión, Ansiedad, Dureza, Independencia y Autocontrol) y 3 índices de estilos de respuesta '
                '(MI, IN, AQ) en escala de decatipos (media 5,5; DT 2,0). Forma abreviada de 64 reactivos.'
            ),
            'instructions': 'Responde cada afirmación seleccionando Sí, ? (Término medio) o No, y elige la respuesta correcta en los reactivos de razonamiento.',
            'category': Assessment.Category.PERSONALITY,
            'test_type': Assessment.TestType.PF16,
            'estimated_minutes': 18,
            'accent_color': 'teal',
            'is_active': True,
            'order': 6,
        },
    )
    # (code, name, short_label [low <-> high], official COP description, low_interp, mid_interp, high_interp)
    factors = [
        (
            'A', 'Afabilidad', 'Reservada <-> Afable',
            'Tendencia desde una persona social e interpersonalmente reservada hasta estar cálidamente implicada.',
            'Polo bajo (-) [Reservada, fría, distante]: prefiere trabajar en solitario, mantiene distancia emocional y prioriza la objetividad sobre la cercanía social.',
            'Rango medio [Equilibrio interpersonal]: combina cordialidad y trato cercano cuando la situación lo requiere con capacidad para mantener distancia profesional.',
            'Polo alto (+) [Afable, cálida, generosa]: disfruta el contacto interpersonal, expresa cercanía con facilidad y se orienta naturalmente hacia las personas.',
        ),
        (
            'B', 'Razonamiento', 'Pensamiento concreto <-> Abstracto',
            'Capacidad del individuo para resolver problemas; el estilo cognitivo actúa como variable moduladora de la personalidad.',
            'Polo bajo (-) [Pensamiento concreto]: prefiere soluciones prácticas, directas y aprendidas mediante experiencia inmediata antes que abstracciones teóricas.',
            'Rango medio [Razonamiento funcional]: alterna con eficacia entre el análisis conceptual y la aplicación práctica cotidiana.',
            'Polo alto (+) [Pensamiento abstracto]: identifica con rapidez reglas lógicas, patrones complejos y relaciones conceptuales.',
        ),
        (
            'C', 'Estabilidad', 'Reactiva <-> Emocionalmente estable',
            'Estilo de afrontamiento de los problemas cotidianos de la vida y sus retos.',
            'Polo bajo (-) [Reactiva, cambiante]: tiende a verse afectada con mayor intensidad por contratiempos, frustraciones o cambios de ánimo ante la presión.',
            'Rango medio [Estabilidad adaptativa]: maneja la mayoría de los retos cotidianos con serenidad, aunque situaciones de alta carga pueden generar tensión puntual.',
            'Polo alto (+) [Estable, madura, ecuánime]: afronta dificultades, críticas e imprevistos con calma, realismo y autocontrol emocional.',
        ),
        (
            'E', 'Dominancia', 'Deferente <-> Dominante',
            'Tendencia a ejercer la voluntad de uno mismo sobre la de los demás.',
            'Polo bajo (-) [Deferente, cooperativa, sumisa]: evita conflictos, cede con facilidad y prefiere acompañar decisiones antes que imponer su criterio.',
            'Rango medio [Asertividad equilibrada]: defiende sus puntos de vista con firmeza moderada sin dejar de escuchar y negociar con otros.',
            'Polo alto (+) [Dominante, asertiva, competitiva]: expresa sus ideas con determinación, asume el liderazgo con naturalidad y defiende su postura.',
        ),
        (
            'F', 'Animación', 'Seria <-> Animosa',
            'Grado de espontaneidad y sociabilidad del individuo frente a la seriedad e inhibición.',
            'Polo bajo (-) [Seria, prudente, contenida]: mantiene un estilo sobrio, reflexivo y reservado; prefiere la mesura frente a la expresividad espontánea.',
            'Rango medio [Expresividad moderada]: dosifica el entusiasmo y la seriedad según las exigencias del entorno social o laboral.',
            'Polo alto (+) [Animosa, espontánea, entusiasta]: aporta energía, humor y dinamismo; se motiva fácilmente ante planes y actividades grupales.',
        ),
        (
            'G', 'Atención a las normas', 'Inconformista <-> Atenta a las normas',
            'Grado en que las normas culturales de lo correcto/incorrecto se han interiorizado para gobernar la conducta.',
            'Polo bajo (-) [Inconformista, pragmática]: prioriza la conveniencia práctica o el criterio propio por encima de reglas formales o convenciones.',
            'Rango medio [Apego normativo flexible]: respeta acuerdos y deberes generales, adaptándose cuando las circunstancias justifican flexibilidad.',
            'Polo alto (+) [Atenta a las normas, cumplidora]: interioriza el deber, respeta procedimientos y mantiene un alto sentido de responsabilidad.',
        ),
        (
            'H', 'Atrevimiento', 'Tímida <-> Atrevida',
            'Grado de atrevimiento, seguridad en las relaciones sociales y carácter emprendedor frente a la timidez.',
            'Polo bajo (-) [Tímida, cautelosa, retraída]: experimenta incomodidad ante desconocidos o exposición pública; prefiere entornos conocidos y discretos.',
            'Rango medio [Soltura social selectiva]: participa con normalidad en grupos habituales aunque evalúa el terreno antes de exponerse en contextos nuevos.',
            'Polo alto (+) [Atrevida, emprendedora, socialmente segura]: se desenvuelve con naturalidad frente a grupos grandes, retos nuevos y situaciones de visibilidad.',
        ),
        (
            'I', 'Sensibilidad', 'Objetiva <-> Sensible',
            'Grado de empatía, sentimentalismo y gusto por lo estético frente a la objetividad utilitaria.',
            'Polo bajo (-) [Objetiva, utilitaria, práctica]: fundamenta sus juicios en hechos verificables y eficiencia antes que en consideraciones afectivas.',
            'Rango medio [Equilibrio empático-racional]: integra el análisis objetivo con la consideración hacia los sentimientos y matices humanos.',
            'Polo alto (+) [Sensible, empática, intuitiva]: muestra alta receptividad estética y emocional, considerando el impacto humano en cada decisión.',
        ),
        (
            'L', 'Vigilancia', 'Confiada <-> Vigilante',
            'Grado de suspicacia, escepticismo y desconfianza frente a la confianza abierta.',
            'Polo bajo (-) [Confiada, tolerante, sin sospechas]: tiende a aceptar las intenciones ajenas con apertura y buena fe sin buscar segundas intenciones.',
            'Rango medio [Cautela prudente]: mantiene una actitud abierta pero verifica información relevante cuando el contexto lo amerita.',
            'Polo alto (+) [Vigilante, escéptica, precavida]: analiza motivaciones ocultas, contrasta datos por cuenta propia y protege sus intereses con recelo.',
        ),
        (
            'M', 'Abstracción', 'Práctica <-> Abstraída',
            'Orientación hacia los procesos mentales e ideas frente a los aspectos pragmáticos y realistas.',
            'Polo bajo (-) [Práctica, realista, con los pies en la tierra]: se enfoca en hechos concretos, ejecución inmediata y detalles tangibles.',
            'Rango medio [Balance ideacional-práctico]: combina capacidad para proyectar ideas nuevas con sentido de realidad operativa.',
            'Polo alto (+) [Abstraída, imaginativa, idealista]: se absorbe en hipótesis, conceptos creativos y escenarios futuros más allá de lo inmediato.',
        ),
        (
            'N', 'Privacidad', 'Abierta <-> Privada',
            'Tendencia a la naturalidad y apertura frente a la privacidad emocional y la diplomacia.',
            'Polo bajo (-) [Abierta, llana, espontánea]: expresa lo que piensa y siente de manera directa, transparente y sin filtros elaborados.',
            'Rango medio [Discreción contextual]: comparte información personal de forma selectiva manteniendo naturalidad en el trato.',
            'Polo alto (+) [Privada, calculadora, diplomática]: resguarda su intimidad, dosifica lo que comunica y cuida estratégicamente su imagen.',
        ),
        (
            'O', 'Aprensión', 'Segura <-> Aprensiva',
            'Grado de seguridad y despreocupación frente a la inseguridad, preocupación y autocrítica.',
            'Polo bajo (-) [Segura, satisfecha, despreocupada]: confía en sus decisiones, rara vez experimenta remordimientos y mantiene calma ante errores.',
            'Rango medio [Autocrítica moderada]: evalúa sus aciertos y fallos con realismo sin caer en preocupación excesiva.',
            'Polo alto (+) [Aprensiva, insegura, autocrítica]: tiende a anticipar fallos, cuestionar su desempeño y experimentar preocupación frecuente.',
        ),
        (
            'Q1', 'Apertura al cambio', 'Tradicional <-> Abierta al cambio',
            'Diferenciación entre individuos tradicionales apegados a lo familiar frente a mentalidad abierta e innovadora.',
            'Polo bajo (-) [Tradicional, conservadora]: valora métodos probados, estabilidad operativa y rutinas conocidas antes que cambios frecuentes.',
            'Rango medio [Apertura selectiva]: acepta innovaciones cuando demuestran utilidad clara, respetando lo que ya funciona.',
            'Polo alto (+) [Abierta al cambio, analítica, innovadora]: cuestiona esquemas establecidos, explora alternativas nuevas y promueve mejoras.',
        ),
        (
            'Q2', 'Autosuficiencia', 'Seguidora <-> Autosuficiente',
            'Mantenimiento del contacto y proximidad con los otros frente al individualismo autónomo.',
            'Polo bajo (-) [Seguidora, integrada al grupo]: prefiere trabajar en equipo, consultar consensos y apoyarse en la dinámica grupal.',
            'Rango medio [Autonomía colaborativa]: trabaja bien de forma independiente pero valora coordinar y contrastar con el equipo.',
            'Polo alto (+) [Autosuficiente, individualista]: prefiere decidir, planificar y avanzar por cuenta propia sin depender de aprobación externa.',
        ),
        (
            'Q3', 'Perfeccionismo', 'Flexible <-> Perfeccionista',
            'Flexibilidad y tolerancia con el desorden frente a la organización, autodisciplina y control.',
            'Polo bajo (-) [Flexible, tolerante al desorden]: se adapta con soltura a la improvisación y no se incomoda por la falta de estructura estricta.',
            'Rango medio [Organización funcional]: mantiene orden suficiente para cumplir objetivos sin rigidez excesiva.',
            'Polo alto (+) [Perfeccionista, organizada, autodisciplinada]: planifica al detalle, cuida la pulcritud de su trabajo y sigue estándares exigentes.',
        ),
        (
            'Q4', 'Tensión', 'Relajada <-> Tensa',
            'Nivel de tensión nerviosa, impaciencia e intranquilidad frente a la relajación.',
            'Polo bajo (-) [Relajada, tranquila, paciente]: conserva un ritmo sereno ante plazos o demoras, con baja activación por estrés.',
            'Rango medio [Activación moderada]: experimenta urgencia proporcional a la demanda laboral sin desbordarse.',
            'Polo alto (+) [Tensa, impaciente, enérgica]: reacciona con premura e irritabilidad ante retrasos o interrupciones, mostrando alta activación.',
        ),
    ]
    dims = upsert_dimensions(
        a,
        [
            {
                'code': c,
                'name': n,
                'short_label': sl,
                'description': desc,
                'low': low_i,
                'mid': mid_i,
                'high': high_i,
            }
            for c, n, sl, desc, low_i, mid_i, high_i in factors
        ],
    )
    items = [
        ('A', 'Disfruto conversar e iniciar contacto cordial con personas que acabo de conocer.', False),
        ('A', 'Prefiero realizar mis actividades completamente a solas sin interactuar con otros.', True),
        ('A', 'Me resulta fácil demostrar afecto y cercanía hacia quienes aprecio.', False),
        ('A', 'Las personas suelen describirme como alguien frío o distante en el trato inicial.', True),

        ('B', '"Cansado" es a "Dormir" como "Sediento" es a:', ['Comer', 'Beber', 'Correr'], 1, 'Analogía verbal objetiva, Manual 16PF-5 Factor B.'),
        ('B', 'Si todos los árboles tienen raíces y el pino es un árbol, entonces:', ['Todos los seres con raíces son pinos', 'El pino tiene raíces', 'Ningún árbol es un pino'], 1, 'Deducción lógica objetiva, Manual 16PF-5 Factor B.'),
        ('B', '¿Qué número continúa la serie: 2, 4, 8, 16, ...?', ['24', '32', '36'], 1, 'Serie numérica objetiva, Manual 16PF-5 Factor B.'),
        ('B', '¿Cuál palabra NO pertenece al grupo: "Mesa, Silla, Cama, Manzana"?', ['Silla', 'Manzana', 'Cama'], 1, 'Clasificación conceptual objetiva, Manual 16PF-5 Factor B.'),

        ('C', 'Mantengo la calma incluso cuando surgen imprevistos importantes en mi vida diaria.', False),
        ('C', 'Los contratiempos cotidianos suelen alterar mi estado de ánimo con facilidad.', True),
        ('C', 'Afronto las críticas con serenidad y sin tomarlas como ataques personales.', False),
        ('C', 'Cuando tengo muchas responsabilidades juntas, siento que mis emociones me desbordan.', True),

        ('E', 'Defiendo mis ideas con firmeza aunque la mayoría de las personas opine distinto.', False),
        ('E', 'Prefiero ceder rápidamente para evitar cualquier desacuerdo.', True),
        ('E', 'Me siento cómodo/a tomando el mando cuando un grupo está indeciso.', False),
        ('E', 'Me cuesta decir "no" incluso cuando me piden algo poco razonable.', True),

        ('F', 'Suelo aportar energía, humor y entusiasmo a las reuniones con amigos o familiares.', False),
        ('F', 'Me considero una persona más bien seria y poco dada a celebraciones.', True),
        ('F', 'Me animo con facilidad ante planes nuevos o actividades sociales.', False),
        ('F', 'Prefiero mantener un semblante sobrio y reservado la mayor parte del tiempo.', True),

        ('G', 'Cumplo las normas y compromisos incluso cuando nadie me observa.', False),
        ('G', 'Considero que las reglas están para saltarse si resultan incómodas.', True),
        ('G', 'Siento responsabilidad moral de terminar cada compromiso con puntualidad.', False),
        ('G', 'A menudo dejo obligaciones para última hora si no hay sanciones claras.', True),

        ('H', 'Me siento cómodo/a hablando frente a un grupo grande de personas.', False),
        ('H', 'Siento timidez al tener que presentarme ante desconocidos.', True),
        ('H', 'Me atrevo a participar activamente en entornos nuevos sin cohibirme.', False),
        ('H', 'Evito situaciones donde pueda ser el centro de atención.', True),

        ('I', 'Tomo en cuenta los sentimientos de los demás antes de emitir un juicio.', False),
        ('I', 'Me guío únicamente por datos fríos dejando de lado lo emocional.', True),
        ('I', 'Me conmueven con facilidad las historias artísticas o humanas.', False),
        ('I', 'Considero que la sensibilidad excesiva estorba para tomar decisiones firmes.', True),

        ('L', 'Suelo analizar las intenciones ocultas antes de confiar en alguien.', False),
        ('L', 'Confío fácilmente en la buena voluntad de casi todo el mundo.', True),
        ('L', 'Prefiero verificar por mi cuenta lo que otros me aseguran.', False),
        ('L', 'Rara vez dudo de las promesas que me hacen las personas de mi entorno.', True),

        ('M', 'A menudo me absorben ideas creativas o reflexiones imaginativas.', False),
        ('M', 'Me centro exclusivamente en hechos concretos y cotidianos.', True),
        ('M', 'Suelo imaginar escenarios futuros o hipótesis abstractas mientras realizo mis tareas.', False),
        ('M', 'Me resulta poco útil teorizar si no tiene una utilidad práctica inmediata.', True),

        ('N', 'Prefiero mantener mis asuntos personales en reserva y actuar con diplomacia.', False),
        ('N', 'Expreso sin filtro todo lo que pienso en el momento.', True),
        ('N', 'Cuido cuidadosamente qué información personal comparto según con quién hable.', False),
        ('N', 'La gente siempre sabe exactamente lo que siento porque no sé disimular.', True),

        ('O', 'Me preocupo con frecuencia por si pude haber cometido algún error.', False),
        ('O', 'Rara vez siento inseguridad o remordimiento tras tomar una decisión.', True),
        ('O', 'Ante situaciones nuevas suelo dudar de si estaré a la altura.', False),
        ('O', 'Me siento tranquilo/a y seguro/a conmigo mismo/a casi todo el tiempo.', True),

        ('Q1', 'Busco experimentar formas nuevas de hacer las cosas aunque impliquen cambiar la rutina.', False),
        ('Q1', 'Prefiero mantener las costumbres tradicionales que ya han funcionado.', True),
        ('Q1', 'Cuestiono normas antiguas si creo que pueden mejorarse.', False),
        ('Q1', 'Me incomodan los cambios frecuentes en mi rutina diaria.', True),

        ('Q2', 'Prefiero tomar decisiones y avanzar por mi cuenta antes que depender del grupo.', False),
        ('Q2', 'Necesito consultar con otros antes de sentirme seguro/a de una decisión.', True),
        ('Q2', 'Disfruto realizar mis actividades de manera autónoma organizando mis propios tiempos.', False),
        ('Q2', 'Me siento más motivado/a cuando hago las cosas acompañado/a en cada paso.', True),

        ('Q3', 'Organizo mis asuntos con listas, horarios claros y alto nivel de detalle.', False),
        ('Q3', 'No me incomoda vivir o actuar en medio del desorden o la improvisación.', True),
        ('Q3', 'Reviso lo que hago varias veces para asegurarme de que esté impecable.', False),
        ('Q3', 'A menudo dejo cosas sin terminar o fuera de su lugar.', True),

        ('Q4', 'Me siento impaciente y tenso/a cuando las cosas avanzan lento.', False),
        ('Q4', 'Generalmente me mantengo relajado/a y sin prisas ante los compromisos.', True),
        ('Q4', 'Cuando me interrumpen o hay retrasos, siento irritación rápidamente.', False),
        ('Q4', 'Rara vez experimento presión física o nerviosismo en mi día a día.', True),
    ]
    upsert_trichotomous_questions(a, dims, items)


def _seed_ipv():
    a = upsert_assessment(
        'ipv',
        {
            'title': 'IPV · Inventario de Personalidad para Vendedores',
            'subtitle': 'DGV, Receptividad (R), Agresividad Comercial (A) y 9 rasgos en decatipos (1–10).',
            'description': (
                'Basado en el Inventario de Personalidad para Vendedores (IPV) de Les Editions du Centre de '
                'Psychologie Appliquée (París, 1977; adapt. española TEA Ediciones y mexicana Manual Moderno, 2001). '
                'Evalúa la Disposición General para la Venta (DGV), las dimensiones amplias de Receptividad (R: escalas I-IV) '
                'y Agresividad Comercial (A: escalas V-VIII), y 9 rasgos de personalidad (I. Comprensión a IX. Sociabilidad) '
                'en escala de decatipos (media 5,5; D.E. 2,0). Versión digital de 36 reactivos en formato tricotómico.'
            ),
            'instructions': 'Responde Sí, Término medio o No según tu reacción habitual frente a clientes, objeciones y metas comerciales.',
            'category': Assessment.Category.PERSONALITY,
            'test_type': Assessment.TestType.IPV,
            'estimated_minutes': 12,
            'accent_color': 'emerald',
            'is_active': True,
            'order': 7,
        },
    )
    # (code, name, short_label, description, low_interp, mid_interp, high_interp)
    traits = [
        (
            'COM',
            'I. Comprensión',
            'Receptividad (R) · Escala I',
            'Aptitud para la empatía, saber escuchar, intuición y atención a los detalles para detectar necesidades del cliente.',
            'Decatipo bajo (1-3): enfoque centrado en el producto o argumento propio; requiere reforzar la escucha activa y lectura de señales del cliente.',
            'Decatipo promedio (4-7): escucha adecuadamente al interlocutor y capta necesidades explícitas en interacciones comerciales habituales.',
            'Decatipo alto (8-10): alta empatía e intuición interpersonal; interpreta con agudeza mensajes verbales y no verbales del cliente.',
        ),
        (
            'ADA',
            'II. Adaptabilidad',
            'Receptividad (R) · Escala II',
            'Capacidad de adaptación a situaciones y personas diferentes; flexibilidad intelectual y relacional.',
            'Decatipo bajo (1-3): estilo comercial rígido o uniforme; tiende a mantener el mismo discurso aunque cambie el perfil del comprador.',
            'Decatipo promedio (4-7): ajusta su comunicación con flexibilidad funcional ante distintos tipos de clientes.',
            'Decatipo alto (8-10): gran versatilidad relacional; modula con naturalidad tono, ritmo y argumentos según cada interlocutor.',
        ),
        (
            'CON',
            'III. Control de sí mismo',
            'Receptividad (R) · Escala III',
            'Disciplina personal, estabilidad emocional, perseverancia, administración del potencial psicológico y autocontrol.',
            'Decatipo bajo (1-3): mayor reactividad emocional o impaciencia frente a clientes difíciles, objeciones o presión de cierre.',
            'Decatipo promedio (4-7): mantiene compostura adecuada en negociaciones cotidianas, con tensión puntual ante provocaciones.',
            'Decatipo alto (8-10): notable serenidad, tenacidad y dominio emocional; administra sus impulsos y proyecta calma bajo presión.',
        ),
        (
            'TOL',
            'IV. Tolerancia a la frustración',
            'Receptividad (R) · Escala IV',
            'Capacidad para soportar acciones frustrantes, comprender fracasos provisionales y no personalizar el rechazo.',
            'Decatipo bajo (1-3): el rechazo frecuente o la pérdida de una operación impacta su ánimo y ritmo de prospección.',
            'Decatipo promedio (4-7): asimila los rechazos habituales de la venta sin desmotivarse de forma prolongada.',
            'Decatipo alto (8-10): alta resiliencia comercial; no personaliza las negativas y mantiene constancia tras objeciones reiteradas.',
        ),
        (
            'CMB',
            'V. Combatividad',
            'Agresividad (A) · Escala V',
            'Capacidad para afrontar desacuerdos, sostener argumentos y luchar por persuadir con afán de vencer.',
            'Decatipo bajo (1-3): evita el debate de objeciones y cede con rapidez cuando el cliente cuestiona precio o condiciones.',
            'Decatipo promedio (4-7): defiende su propuesta comercial con firmeza equilibrada sin generar fricción innecesaria.',
            'Decatipo alto (8-10): marcado empuje persuasivo y disposición para rebatir objeciones y competir activamente por el cierre.',
        ),
        (
            'DOM',
            'VI. Dominio',
            'Agresividad (A) · Escala VI',
            'Voluntad de dominio, personalidad persuasiva y ascendencia natural (autoridad no imponente) para conducir acuerdos.',
            'Decatipo bajo (1-3): tiende a ceder la iniciativa de la reunión al cliente y postergar la solicitud directa del cierre.',
            'Decatipo promedio (4-7): guía la conversación comercial de manera colaborativa y propone avances cuando ve apertura.',
            'Decatipo alto (8-10): ejerce liderazgo natural y ascendencia persuasiva; estructura la entrevista y conduce con decisión al cierre.',
        ),
        (
            'SEG',
            'VII. Seguridad',
            'Agresividad (A) · Escala VII',
            'Seguridad en sí mismo ante situaciones nuevas o inesperadas y disposición para enfrentar riesgos comerciales.',
            'Decatipo bajo (1-3): inseguridad al negociar con tomadores de decisión exigentes o en escenarios comerciales desconocidos.',
            'Decatipo promedio (4-7): confianza adecuada en contextos conocidos, aunque evalúa con cautela situaciones de alto riesgo.',
            'Decatipo alto (8-10): sólida autoconfianza; disfruta retos nuevos, negocia con convicción y asume riesgos calculados.',
        ),
        (
            'ACT',
            'VIII. Actividad',
            'Agresividad (A) · Escala VIII',
            'Dinamismo físico y mental, entusiasmo, vigor y rechazo a la pasividad en la gestión diaria.',
            'Decatipo bajo (1-3): ritmo comercial pausado o reactivo; requiere estructura externa para sostener prospección intensa.',
            'Decatipo promedio (4-7): nivel constante de actividad comercial compatible con ciclos regulares de seguimiento.',
            'Decatipo alto (8-10): alto vigor, iniciativa y ritmo de ejecución; impulsa prospección continua y seguimiento dinámico.',
        ),
        (
            'SOC',
            'IX. Sociabilidad',
            'Independiente · Escala IX',
            'Extroversión, facilidad para crear nuevos contactos, inteligencia social y don de gentes (base de la actividad comercial).',
            'Decatipo bajo (1-3): prefiere relaciones comerciales acotadas o gestión remota antes que prospección social abierta.',
            'Decatipo promedio (4-7): establece vínculos cordiales con clientes habituales manteniendo un trato profesional equilibrado.',
            'Decatipo alto (8-10): notable don de gentes y extroversión; genera nuevos contactos con facilidad y construye redes duraderas.',
        ),
    ]
    dims = upsert_dimensions(
        a,
        [
            {
                'code': c,
                'name': n,
                'short_label': sl,
                'description': desc,
                'low': low_i,
                'mid': mid_i,
                'high': high_i,
            }
            for c, n, sl, desc, low_i, mid_i, high_i in traits
        ],
    )
    items = [
        ('COM', 'Escucho atentamente al cliente para detectar lo que realmente necesita antes de ofrecerle algo.', False),
        ('COM', 'Suelo interrumpir al comprador porque ya sé lo que le conviene.', True),
        ('COM', 'Capto rápidamente el estado de ánimo e interés real de la persona que atiendo.', False),
        ('COM', 'Me cuesta ponerme en el lugar del cliente cuando tiene dudas.', True),

        ('ADA', 'Adapto mi tono y argumentos rápidamente según la personalidad de cada comprador.', False),
        ('ADA', 'Me cuesta cambiar mi explicación cuando un cliente plantea una situación distinta.', True),
        ('ADA', 'Me siento cómodo/a tratando tanto con compradores detallistas como con personas impulsivas.', False),
        ('ADA', 'Prefiero repetir siempre las mismas frases estándar sin improvisar.', True),

        ('CON', 'Mantengo la serenidad si un cliente se muestra molesto o impaciente.', False),
        ('CON', 'Cuando un trato se complica, suelo perder la paciencia.', True),
        ('CON', 'Pienso antes de responder ante una queja injusta hacia mi atención.', False),
        ('CON', 'Si un comprador me provoca, respondo de forma impulsiva.', True),

        ('TOL', 'Después de recibir varios rechazos seguidos, sigo ofreciendo mis productos con el mismo ánimo.', False),
        ('TOL', 'Perder una venta importante suele desmotivarme el resto del día.', True),
        ('TOL', 'Veo cada objeción o negativa como una oportunidad para mejorar mi trato.', False),
        ('TOL', 'Me frustro fácilmente cuando un cliente tarda mucho en decidirse.', True),

        ('CMB', 'Respondo con argumentos sólidos cuando un cliente cuestiona el precio o la calidad.', False),
        ('CMB', 'Si el comprador duda, prefiero retirarme antes que debatir sus objeciones.', True),
        ('CMB', 'Disfruto defender las ventajas de lo que ofrezco frente a otras opciones del mercado.', False),
        ('CMB', 'Evito insistir cuando alguien dice inicialmente que lo va a pensar.', True),

        ('DOM', 'Tomo la iniciativa en la conversación para guiar al cliente hacia una decisión clara.', False),
        ('DOM', 'Dejo que el comprador lleve toda la conversación sin proponerle cerrar el trato.', True),
        ('DOM', 'Pido el cierre de la compra de forma directa cuando noto interés.', False),
        ('DOM', 'Me incomoda dirigir el rumbo de una negociación.', True),

        ('SEG', 'Me siento seguro/a tratando con personas exigentes o con autoridad.', False),
        ('SEG', 'Siento nerviosismo cuando debo defender precios o condiciones de pago.', True),
        ('SEG', 'Transmito convicción al hablar de los beneficios de lo que vendo.', False),
        ('SEG', 'Dudo de mi capacidad cuando me toca presentar un producto frente a varios compradores.', True),

        ('ACT', 'Prefiero mantener un ritmo activo de visitas, llamadas y atención al público todo el día.', False),
        ('ACT', 'Prefiero esperar tranquilamente a que los clientes vengan a buscarme.', True),
        ('ACT', 'Busco nuevos compradores todos los días sin esperar a que me lo pidan.', False),
        ('ACT', 'Me agota rápidamente tener una jornada comercial de mucho movimiento.', True),

        ('SOC', 'Me resulta natural iniciar conversaciones con desconocidos para ofrecer ayuda o productos.', False),
        ('SOC', 'Evito las reuniones sociales o lugares con mucha gente.', True),
        ('SOC', 'Construyo relaciones cordiales y duraderas con las personas que atiendo.', False),
        ('SOC', 'Prefiero trabajar solo/a en silencio antes que tratar cara a cara con el público.', True),
    ]
    upsert_trichotomous_questions(a, dims, items)


def seed_extended_assessments() -> None:
    from .cognitive_tests_seed import seed_cognitive_tests

    Assessment.objects.filter(category=Assessment.Category.PROJECTIVE).delete()
    seed_personality_tests()
    seed_cognitive_tests()
