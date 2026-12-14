from django.core.management.base import BaseCommand
from django.db import transaction

from assessments.models import Assessment, Choice, Dimension, Question
from .real_tests_seed import seed_extended_assessments


class Command(BaseCommand):
    help = 'Crea o actualiza la batería completa de 15 tests psicológicos reales (personalidad, cognitivos y proyectivos).'

    @transaction.atomic
    def handle(self, *args, **options):
        self._seed_otis()
        self._seed_big_five()
        self._seed_riasec()
        seed_extended_assessments()
        self.stdout.write(self.style.SUCCESS('Se cargaron correctamente los 3 tests psicológicos.'))

    def _seed_otis(self):
        Assessment.objects.filter(slug='ci').update(slug='otis')
        assessment, _ = Assessment.objects.update_or_create(
            slug='otis',
            defaults={
                'title': 'Test de Inteligencia General · Otis Sencillo (Forma A)',
                'subtitle': 'Filtro rápido (screening) de inteligencia general, comprensión de instrucciones y lógica.',
                'description': (
                    'Basado en Otis Self-Administering Tests of Mental Ability (Arthur S. Otis, Forma A / TEA Ediciones '
                    'y Cuadernillo de Prácticas UNAM). Evalúa inteligencia general en 4 áreas: aritmética comercial, '
                    'silogismos categóricos, analogías verbales y organización/codificación.'
                ),
                'instructions': (
                    'Lee cada pregunta con atención y selecciona la única opción correcta dentro del tiempo estimado (6 min). '
                    'Al finalizar obtendrás tu puntaje estimado de CI, desglose por área y la explicación de cada respuesta.'
                ),
                'test_type': Assessment.TestType.IQ,
                'category': Assessment.Category.COGNITIVE,
                'estimated_minutes': 6,
                'accent_color': 'cyan',
                'is_active': True,
                'order': 1,
            },
        )
        assessment.dimensions.all().delete()

        dims = {}
        dim_specs = [
            ('NUM', 'Razonamiento Numérico y Aritmético', 'Numérico', 'Series numéricas y aritmética comercial práctica.', 1),
            ('LOG', 'Razonamiento Lógico', 'Lógico', 'Silogismos categóricos, relaciones de orden y deducción.', 2),
            ('VER', 'Comprensión y Analogías Verbales', 'Verbal', 'Analogías verbales, clasificación conceptual y vocabulario.', 3),
            ('ANA', 'Organización y Razonamiento Abstracto', 'Analítico', 'Secuencias alfabéticas, ordenamiento sintáctico y codificación.', 4),
        ]
        for code, name, short_label, desc, order in dim_specs:
            dims[code] = Dimension.objects.create(
                assessment=assessment,
                code=code,
                name=name,
                short_label=short_label,
                description=desc,
                high_interpretation=f'Desempeño sobresaliente en {name.lower()}, mostrando gran agilidad y precisión.',
                mid_interpretation=f'Buen nivel funcional en {name.lower()}, con espacio para afinar casos complejos.',
                low_interpretation=f'Área de oportunidad en {name.lower()}; practicar ejercicios de lógica puede mejorar tu rapidez.',
                order=order,
            )

        questions_data = [
            (
                'NUM',
                '¿Qué número continúa la serie: 2, 6, 12, 20, 30, ...?',
                'Diferencias +4, +6, +8, +10, +12 (30 + 12 = 42).',
                [('A', '38', False), ('B', '40', False), ('C', '42', True), ('D', '44', False)],
            ),
            (
                'NUM',
                'Un comerciante compró cajas de mercancía a $4 cada una y las vendió a $6 cada una. Si ganó $50 en total, ¿cuántas cajas vendió?',
                'Ganancia por caja = $2; 50 / 2 = 25 cajas.',
                [('A', '15', False), ('B', '20', False), ('C', '25', True), ('D', '30', False)],
            ),
            (
                'NUM',
                '¿Qué número falta en la serie: 3, 9, 27, 81, ...?',
                'Potencias de 3 (81 × 3 = 243).',
                [('A', '162', False), ('B', '216', False), ('C', '243', True), ('D', '324', False)],
            ),
            (
                'LOG',
                'Todos los vertebrados tienen columna vertebral. Algunos animales acuáticos son vertebrados. Por lo tanto:',
                'Silogismo categórico válido: algunos animales acuáticos tienen columna vertebral.',
                [
                    ('A', 'Todos los animales acuáticos tienen columna vertebral', False),
                    ('B', 'Algunos animales acuáticos tienen columna vertebral', True),
                    ('C', 'Ningún animal acuático tiene columna vertebral', False),
                    ('D', 'Todos los vertebrados son acuáticos', False),
                ],
            ),
            (
                'LOG',
                'Si hoy es miércoles, ¿qué día de la semana será dentro de 16 días?',
                '16 mod 7 = 2; miércoles + 2 días = viernes.',
                [('A', 'Jueves', False), ('B', 'Viernes', True), ('C', 'Sábado', False), ('D', 'Domingo', False)],
            ),
            (
                'LOG',
                'Si "A es mayor que B" y "C es menor que B", ¿cuál afirmación es necesariamente verdadera?',
                'Transitividad: A > B > C, por lo tanto A es mayor que C.',
                [
                    ('A', 'C es mayor que A', False),
                    ('B', 'A es igual a C', False),
                    ('C', 'A es mayor que C', True),
                    ('D', 'No se puede determinar', False),
                ],
            ),
            (
                'VER',
                'LIBRO es a BIBLIOTECA como CUADRO es a:',
                'Relación de objeto a recinto de resguardo/exhibición: museo.',
                [('A', 'Pintor', False), ('B', 'Museo', True), ('C', 'Marco', False), ('D', 'Color', False)],
            ),
            (
                'VER',
                '¿Qué palabra NO pertenece al mismo grupo conceptual que las demás?',
                'El círculo no es un polígono de lados rectos.',
                [('A', 'Triángulo', False), ('B', 'Cuadrado', False), ('C', 'Círculo', True), ('D', 'Pentágono', False)],
            ),
            (
                'VER',
                'EFÍMERO es a DURADERO como ESCASO es a:',
                'Antonimia directa: lo opuesto a escaso es abundante.',
                [('A', 'Raro', False), ('B', 'Abundante', True), ('C', 'Pequeño', False), ('D', 'Costoso', False)],
            ),
            (
                'ANA',
                'Observa la serie de letras del alfabeto: A, C, F, J, O, ... ¿Qué letra continúa?',
                'Incrementos +2, +3, +4, +5, +6 (15 + 6 = 21 -> U).',
                [('A', 'S', False), ('B', 'T', False), ('C', 'U', True), ('D', 'V', False)],
            ),
            (
                'ANA',
                'Si las palabras "siempre / un / oración / una / tiene / verbo" se ordenan para formar una frase verdadera, ¿con qué letra termina la última palabra?',
                '"Una oración siempre tiene un verbo" (termina en "o").',
                [('A', 'a', False), ('B', 'o', True), ('C', 'e', False), ('D', 'n', False)],
            ),
            (
                'ANA',
                'Si el código numérico de CASA es 3-1-19-1, ¿cuál es el código de SOL?',
                'Posición alfabética: S=19, O=15, L=12 -> 19-15-12.',
                [('A', '19-15-12', True), ('B', '18-14-11', False), ('C', '19-16-12', False), ('D', '20-15-13', False)],
            ),
        ]

        for idx, (dim_code, text, explanation, choices) in enumerate(questions_data, start=1):
            q = Question.objects.create(
                assessment=assessment,
                dimension=dims[dim_code],
                text=text,
                question_type=Question.QuestionType.MULTIPLE_CHOICE,
                explanation=explanation,
                order=idx,
            )
            for c_idx, (label, c_text, is_correct) in enumerate(choices, start=1):
                Choice.objects.create(
                    question=q,
                    label=label,
                    text=c_text,
                    is_correct=is_correct,
                    order=c_idx,
                )

    def _seed_big_five(self):
        assessment, _ = Assessment.objects.update_or_create(
            slug='personalidad',
            defaults={
                'title': 'Marcadores Big Five de Goldberg (IPIP-50)',
                'subtitle': '50 reactivos públicos del International Personality Item Pool (IPIP-50) en 5 factores.',
                'description': (
                    'Instrumento basado en los Marcadores Big Five de Lewis R. Goldberg (IPIP-50, Oregon Research Institute) '
                    'y su validación hispanohablante. Evalúa Extraversión (E), Amabilidad (A), Responsabilidad (C), '
                    'Estabilidad Emocional (N) e Intelecto / Apertura (O).'
                ),
                'instructions': (
                    'Indica qué tan preciso te describe cada enunciado habitualmente, desde 1 (Muy impreciso) '
                    'hasta 5 (Muy preciso). Responde con sinceridad; no hay respuestas buenas ni malas.'
                ),
                'test_type': Assessment.TestType.BIG_FIVE,
                'estimated_minutes': 10,
                'accent_color': 'indigo',
                'is_active': True,
                'order': 2,
            },
        )
        assessment.dimensions.all().delete()

        dim_specs = [
            (
                'E',
                'Extraversión',
                'Extraversión',
                'Energía social, iniciativa comunicativa, gregarismo y asertividad interpersonal.',
                'Presentas alta energía interpersonal, iniciativa comunicativa, entusiasmo grupal y facilidad para dinamizar equipos.',
                'Te adaptas con soltura tanto al trabajo colaborativo y social como a espacios de concentración individual.',
                'Prefieres entornos serenos, interacciones selectivas y trabajo autónomo donde dosificar tu energía social.',
                1,
            ),
            (
                'A',
                'Amabilidad',
                'Amabilidad',
                'Empatía, consideración hacia los demás, cooperación y calidez interpersonal.',
                'Sobresales por tu trato cordial, disposición genuina a ayudar, escucha activa y búsqueda de acuerdos justos.',
                'Combinas cooperación y tacto interpersonal con firmeza objetiva cuando es necesario fijar límites claros.',
                'Priorizas la franqueza directa, la competencia individual y el criterio analítico por encima del consenso.',
                2,
            ),
            (
                'C',
                'Responsabilidad',
                'Responsabilidad',
                'Organización, orden, cumplimiento de deberes, atención al detalle y constancia.',
                'Destacas por tu alta organización, perseverancia, cumplimiento riguroso de compromisos y cuidado del detalle.',
                'Mantienes un balance funcional entre planificación ordenada y flexibilidad adaptativa frente a imprevistos.',
                'Tiendes a un estilo más espontáneo y flexible, evitando rutinas rígidas o planificación minuciosa.',
                3,
            ),
            (
                'N',
                'Estabilidad Emocional',
                'Estabilidad',
                'Serenidad bajo presión, resiliencia y regulación afectiva frente al estrés.',
                'Conservas la calma ante escenarios exigentes, regulas con eficacia la frustración y mantienes estabilidad anímica.',
                'Afrontas el estrés cotidiano de manera estable, requiriendo pausas puntuales solo ante presiones acumuladas.',
                'Experimentas mayor sensibilidad emocional frente a la incertidumbre, la crítica o la sobrecarga de demandas.',
                4,
            ),
            (
                'O',
                'Intelecto / Apertura',
                'Apertura',
                'Curiosidad intelectual, riqueza léxica, imaginación y comprensión de ideas abstractas.',
                'Perfil marcadamente abierto, curioso y analítico; disfrutas explorar ideas complejas y planteamientos originales.',
                'Equilibras la apertura hacia nuevas ideas y mejoras con un enfoque práctico orientado a resultados concretos.',
                'Prefieres entornos estructurados, métodos probados y soluciones concretas antes que abstracciones teóricas.',
                5,
            ),
        ]
        dims = {}
        for code, name, short_label, desc, high_i, mid_i, low_i, order in dim_specs:
            dims[code] = Dimension.objects.create(
                assessment=assessment,
                code=code,
                name=name,
                short_label=short_label,
                description=desc,
                high_interpretation=high_i,
                mid_interpretation=mid_i,
                low_interpretation=low_i,
                order=order,
            )

        items = [
            ('E', 'Soy el alma de la fiesta.', False),
            ('A', 'Siento poca preocupación por los demás.', True),
            ('C', 'Siempre estoy preparado/a.', False),
            ('N', 'Me estreso con facilidad.', True),
            ('O', 'Tengo un vocabulario rico.', False),
            ('E', 'No hablo mucho.', True),
            ('A', 'Me interesa la gente.', False),
            ('C', 'Dejo mis pertenencias tiradas por todas partes.', True),
            ('N', 'Estoy relajado/a la mayor parte del tiempo.', False),
            ('O', 'Tengo dificultad para entender ideas abstractas.', True),
            ('E', 'Me siento cómodo/a rodeado/a de gente.', False),
            ('A', 'Insulto a las personas.', True),
            ('C', 'Presto atención a los detalles.', False),
            ('N', 'Me preocupo por las cosas.', True),
            ('O', 'Tengo una imaginación muy viva.', False),
            ('E', 'Me mantengo en segundo plano.', True),
            ('A', 'Simpatizo con los sentimientos de los demás.', False),
            ('C', 'Hago un desorden de las cosas.', True),
            ('N', 'Rara vez me siento triste o desanimado/a.', False),
            ('O', 'No me interesan las ideas abstractas.', True),
            ('E', 'Inicio conversaciones.', False),
            ('A', 'No me interesan los problemas de los demás.', True),
            ('C', 'Hago las tareas domésticas o pendientes de inmediato.', False),
            ('N', 'Me altero o perturbo con facilidad.', True),
            ('O', 'Tengo excelentes ideas.', False),
            ('E', 'Tengo poco que decir.', True),
            ('A', 'Tengo un corazón blando y compasivo.', False),
            ('C', 'A menudo olvido volver a poner las cosas en su lugar.', True),
            ('N', 'Me disgusto con facilidad.', True),
            ('O', 'No tengo buena imaginación.', True),
            ('E', 'Hablo con muchas personas diferentes en las reuniones o fiestas.', False),
            ('A', 'No me intereso realmente por los demás.', True),
            ('C', 'Me gusta el orden.', False),
            ('N', 'Cambio de estado de ánimo con frecuencia.', True),
            ('O', 'Entiendo las cosas con rapidez.', False),
            ('E', 'No me gusta llamar la atención sobre mí mismo/a.', True),
            ('A', 'Dedico tiempo a los demás.', False),
            ('C', 'Eludo mis deberes o responsabilidades.', True),
            ('N', 'Tengo cambios de humor frecuentes.', True),
            ('O', 'Uso palabras difíciles o precisas.', False),
            ('E', 'No me importa ser el centro de atención.', False),
            ('A', 'Siento las emociones de los demás.', False),
            ('C', 'Sigo un horario o plan establecido.', False),
            ('N', 'Me irrito con facilidad.', True),
            ('O', 'Dedico tiempo a reflexionar sobre las cosas.', False),
            ('E', 'Soy callado/a alrededor de desconocidos.', True),
            ('A', 'Hago que la gente se sienta cómoda.', False),
            ('C', 'Soy exigente en mi trabajo y tareas.', False),
            ('N', 'A menudo me siento triste.', True),
            ('O', 'Estoy lleno/a de ideas.', False),
        ]

        for idx, (dim_code, text, is_reversed) in enumerate(items, start=1):
            Question.objects.create(
                assessment=assessment,
                dimension=dims[dim_code],
                text=text,
                question_type=Question.QuestionType.LIKERT,
                is_reversed=is_reversed,
                order=idx,
            )

    def _seed_riasec(self):
        assessment, _ = Assessment.objects.update_or_create(
            slug='orientacion-profesional',
            defaults={
                'title': 'Explorador de Intereses Vocacionales (O*NET Interest Profiler · RIASEC)',
                'subtitle': '36 reactivos oficiales en español (O*NET / Mi Próximo Paso) en las 6 áreas de Holland.',
                'description': (
                    'Basado en la teoría tipológica RIASEC de John Holland y los reactivos oficiales de O*NET Interest '
                    'Profiler Short Form (U.S. Department of Labor). Evalúa el ajuste motivacional persona-puesto en '
                    'Realista (R), Investigador (I), Artístico (A), Social (S), Emprendedor (E) y Convencional (C).'
                ),
                'instructions': (
                    'Valora cuánto te atrae o te gustaría desempeñar cada actividad del 1 (Nada) al 5 (Me gusta mucho). '
                    'Al finalizar obtendrás tu código Holland de 3 letras, perfil gráfico y áreas recomendadas.'
                ),
                'test_type': Assessment.TestType.RIASEC,
                'estimated_minutes': 8,
                'accent_color': 'emerald',
                'is_active': True,
                'order': 3,
            },
        )
        assessment.dimensions.all().delete()

        dim_specs = [
            (
                'R',
                'Realista',
                'Realista',
                'Campos Mecánico-Manual, Agropecuario, Construcción, Seguridad y Operación Práctica.',
                'Presentas marcada afinidad por actividades tangibles, manejo técnico de herramientas o maquinaria, producción agropecuaria, construcción o trabajo de campo con resultados visibles.',
                'Disfrutas combinar tareas prácticas o técnicas concretas con otras áreas de planificación o análisis.',
                'Prefieres actividades conceptuales, administrativas, sociales o creativas antes que labores manuales o de campo.',
                [
                    'Ingeniería Mecánica / Civil / Industrial',
                    'Ingeniería Agronómica / Veterinaria / Zootecnia',
                    'Arquitectura, Construcción y Gastronomía',
                    'Electromecánica, Logística Operativa y Seguridad',
                ],
                1,
            ),
            (
                'I',
                'Investigador',
                'Investigador',
                'Campos Científico-Experimental, Científico-Técnico y Científico-Sanitario.',
                'Te atrae profundamente investigar fenómenos naturales, médicos o sociales, formular hipótesis, analizar evidencia clínica o científica y resolver problemas complejos.',
                'Valoras respaldar tus decisiones con datos, investigación y análisis lógico riguroso.',
                'Prefieres la ejecución práctica inmediata, el trato comercial o la expresión artística antes que el estudio teórico prolongado.',
                [
                    'Medicina, Bioanálisis y Ciencias de la Salud',
                    'Biología, Química, Física y Farmacia',
                    'Economía, Estadística y Matemática Aplicada',
                    'Ingeniería de Procesos, Metalurgia e Investigación',
                ],
                2,
            ),
            (
                'A',
                'Artístico',
                'Artístico',
                'Campos Artístico-Plástico, Artístico-Musical, Literario y Comunicación Estética.',
                'Buscas espacios donde crear obras, diseñar experiencias visuales o sonoras, redactar contenidos originales y expresarte con libertad creativa.',
                'Aprecias la estética, el lenguaje y la creatividad como complementos valiosos en tu desempeño profesional.',
                'Te sientes más cómodo con procedimientos estandarizados y criterios objetivos que con ambigüedad creativa.',
                [
                    'Diseño Gráfico, Industrial y de Interiores',
                    'Comunicación Social, Periodismo y Literatura',
                    'Bellas Artes, Música y Producción Audiovisual',
                    'Arquitectura y Publicidad Creativa',
                ],
                3,
            ),
            (
                'S',
                'Social',
                'Social',
                'Campos Psicopedagógico, Asistencial-Sanitario, Educativo y Político-Social.',
                'Te motiva acompañar el desarrollo humano, enseñar, orientar vocacional o emocionalmente, cuidar la salud de las personas y fortalecer comunidades.',
                'Disfrutas colaborar e interactuar con personas manteniendo equilibrio con tareas individuales.',
                'Rindes mejor en funciones técnicas, financieras o analíticas autónomas que en atención continua al público.',
                [
                    'Psicología, Psicopedagogía y Orientación',
                    'Educación, Pedagogía y Docencia Universitaria',
                    'Enfermería, Fisioterapia, Nutrición y Trabajo Social',
                    'Gestión de Talento Humano y Desarrollo Comunitario',
                ],
                4,
            ),
            (
                'E',
                'Emprendedor',
                'Emprendedor',
                'Campos Económico-Empresarial, Persuasivo-Comercial y Dirección Institucional.',
                'Destacas por tu empuje para planificar negocios, dirigir equipos, negociar acuerdos comerciales, persuadir audiencias y liderar iniciativas de crecimiento.',
                'Puedes asumir liderazgo o negociación cuando el proyecto lo exige, sin depender únicamente de roles comerciales.',
                'Prefieres desempeñarte en roles especialistas, científicos o administrativos sin presión constante de ventas o dirección.',
                [
                    'Administración de Empresas y Gerencia General',
                    'Derecho, Ciencias Políticas y Relaciones Públicas',
                    'Mercadeo, Ventas Corporativas y Comercio Exterior',
                    'Dirección de Proyectos y Emprendimiento',
                ],
                5,
            ),
            (
                'C',
                'Convencional',
                'Convencional',
                'Campos Administrativo, Económico-Contable, Banca, Auditoría y Control de Calidad.',
                'Sobresales por tu precisión numérica, orden documental, seguimiento de normativas, gestión financiera y optimización de procesos administrativos.',
                'Aceptas normas, métricas y registros como herramientas útiles para mantener el control operativo.',
                'Te resultan poco atractivos los procedimientos repetitivos o la revisión minuciosa de expedientes y cifras.',
                [
                    'Contaduría Pública, Finanzas y Asesoría Fiscal',
                    'Administración Bancaria, Seguros y Auditoría',
                    'Gestión Administrativa, Archivo y Control de Calidad',
                    'Comercio, Presupuesto y Operaciones Corporativas',
                ],
                6,
            ),
        ]
        dims = {}
        for code, name, short_label, desc, high_i, mid_i, low_i, careers, order in dim_specs:
            dims[code] = Dimension.objects.create(
                assessment=assessment,
                code=code,
                name=name,
                short_label=short_label,
                description=desc,
                high_interpretation=high_i,
                mid_interpretation=mid_i,
                low_interpretation=low_i,
                recommended_careers=careers,
                order=order,
            )

        items = [
            ('R', 'Construir gabinetes o muebles de madera.'),
            ('R', 'Colocar ladrillos o azulejos en una construcción.'),
            ('R', 'Reparar electrodomésticos o motores mecánicos.'),
            ('R', 'Criar peces, ganado o cuidar cultivos agrícolas.'),
            ('R', 'Armar componentes electrónicos o instalaciones eléctricas.'),
            ('R', 'Conducir un camión de carga o maquinaria pesada para entregas.'),
            ('I', 'Desarrollar una nueva medicina o tratamiento clínico.'),
            ('I', 'Estudiar formas de reducir la contaminación del agua o del aire.'),
            ('I', 'Realizar experimentos químicos o biológicos en un laboratorio.'),
            ('I', 'Inventar un sustituto sintético para un material natural.'),
            ('I', 'Examinar muestras de sangre o tejidos con un microscopio.'),
            ('I', 'Investigar la causa de una epidemia o enfermedad.'),
            ('A', 'Escribir libros, cuentos u obras de teatro.'),
            ('A', 'Tocar un instrumento musical o cantar en público.'),
            ('A', 'Componer o arreglar piezas musicales.'),
            ('A', 'Dibujar, pintar o crear ilustraciones artísticas.'),
            ('A', 'Crear efectos especiales o escenografía para películas o teatro.'),
            ('A', 'Diseñar decorados, vestuario o espacios interiores.'),
            ('S', 'Enseñar una rutina de ejercicios físicos o deportes a otras personas.'),
            ('S', 'Ayudar a personas con problemas personales o emocionales.'),
            ('S', 'Dar orientación profesional o educativa a estudiantes.'),
            ('S', 'Realizar trabajo voluntario en una organización sin fines de lucro.'),
            ('S', 'Enseñar a niños o adultos a leer y escribir.'),
            ('S', 'Ayudar a personas mayores o con discapacidad en sus actividades diarias.'),
            ('E', 'Comprar y vender acciones, bienes o mercancías con fines comerciales.'),
            ('E', 'Administrar una tienda minorista o negocio propio.'),
            ('E', 'Dirigir una empresa o departamento operativo.'),
            ('E', 'Vender mercancía al por mayor o representar productos ante clientes.'),
            ('E', 'Negociar contratos comerciales o representar a una organización.'),
            ('E', 'Iniciar y lanzar un proyecto o emprendimiento nuevo.'),
            ('C', 'Desarrollar una hoja de cálculo para llevar registros financieros.'),
            ('C', 'Revisar documentos, facturas o registros para detectar errores.'),
            ('C', 'Llevar los registros de envíos, recepción e inventario de mercancía.'),
            ('C', 'Calcular y registrar los salarios y deducciones de los empleados.'),
            ('C', 'Clasificar, archivar y organizar expedientes administrativos.'),
            ('C', 'Realizar el inventario periódico de suministros usando formularios estándar.'),
        ]

        for idx, (dim_code, text) in enumerate(items, start=1):
            Question.objects.create(
                assessment=assessment,
                dimension=dims[dim_code],
                text=text,
                question_type=Question.QuestionType.LIKERT,
                is_reversed=False,
                order=idx,
            )
