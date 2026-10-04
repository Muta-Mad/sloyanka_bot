WORKSHOPS = {
    'pampushki': 'Пампушки',
}

POSITIONS = {
    'pampushki': 'Пампушки',
    'white_glaze': 'Заварные в белой глазури',
    'sugar': 'Заварные в сахаре/Заварные мини',
    'milovashka': 'Миловашка/сладкая феерия',
    'cereal': 'Заварные в злаке/хлебец к чаю',
    'lux': 'Люкс в кунжуте',
}

ROLES = {
    'assembly': 'Сборка',
    'trays': 'Противни',
    'depositor': 'Отсадник',
    'glazer': 'Глазировщик',
    'baker': 'Пекарь',
}

# позиция -> должность -> (сколько человек, расценка за 1 кг в рублях на всех)
RATES = {
    'white_glaze': {
        'assembly': (4, 10),
        'trays': (1, 2.7),
        'depositor': (1, 3.15),
        'glazer': (1, 3.15),
        'baker': (1, 2.45),
    },
    'sugar': {
        'assembly': (3, 10),
        'trays': (1, 3.8),
        'depositor': (1, 4.5),
        'baker': (1, 3.45),
    },
    'pampushki': {
        'assembly': (4, 5.9),
        'trays': (1, 1.6),
        'depositor': (1, 1.95),
        'glazer': (1, 1.85),
        'baker': (1, 1.45),
    },
    'lux': {
        'assembly': (1, 4.2),
        'trays': (1, 4.7),
        'depositor': (1, 5.4),
    },
}

ADD_SHIFT = 'Добавить смену'
MONTH_TOTAL = 'Заработок за месяц'
NEW_MONTH = 'Начать новый месяц'
ADVANCE = 'Вычесть аванс'
