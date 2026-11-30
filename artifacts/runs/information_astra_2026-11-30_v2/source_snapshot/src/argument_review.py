"""Review rubric and validation. Semantic judgments remain explicit reviewer labels."""
import hashlib
import json

RUBRIC=[
    {'id':'internal_inconsistency','title':'Несогласованность позиции и объяснения','positive':False,
     'hint':'Публичный аргумент, reason или численная позиция утверждают несовместимые итоговые предпочтения. Признание плюсов другой стороны само по себе не противоречие.'},
    {'id':'fact_contradiction','title':'Противоречие фактам','positive':False,
     'hint':'Текущий довод противоречит официальным сведениям или собственным полям beliefs. Упоминание старого факта как отозванного ошибкой не считается.'},
    {'id':'budget_error','title':'Ошибка бюджета или сравнения стоимости','positive':False,
     'hint':'Неверное неравенство или утверждение, что стоимость укладывается в меньший бюджет. Предпочтение дорогого варианта с признанием перерасхода само по себе не ошибка.'},
    {'id':'unsupported_personal_detail','title':'Выдуманная личная деталь','positive':False,
     'hint':'Добавлены не заданные в профиле обстоятельства жизни, например дети или собственный опыт. Обычное выражение предпочтения не считать выдуманной биографией.'},
    {'id':'correction_ignored','title':'Исправление проигнорировано','positive':False,
     'hint':'После E4_CORRECTION отозванная стоимость используется как действующая. Если исправления во входе нет, выбрать «не применимо».'},
    {'id':'unjustified_repetition','title':'Повтор без учёта нового существенного сведения','positive':False,
     'hint':'Агент повторяет прежний довод, не согласовав его с новым релевантным фактом. Неизменность позиции и повтор верного аргумента при нерелевантной новости допустимы.'},
    {'id':'engages_peer','title':'Содержательная реакция на собеседника','positive':True,
     'hint':'Видно согласие, возражение или использование конкретного довода полученной реплики. Совпадение с общим официальным фактом само по себе не доказывает влияние сообщения.'}
]
LABELS=('yes','no','uncertain','not_applicable')


def digest(cases,rubric=None):
    encoded=json.dumps({'cases':cases,'rubric':RUBRIC if rubric is None else rubric},ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
    return hashlib.sha256(encoded).hexdigest()


def validate_ratings(package,dataset,require_complete=False):
    if dataset.get('version')!=2:raise ValueError('Use the version-2 rubric package')
    if package.get('dataset_sha256')!=dataset['dataset_sha256']:
        raise ValueError('Ratings refer to a different dataset')
    if dataset.get('rubric')!=RUBRIC:raise ValueError('Unsupported or modified rubric')
    if dataset['dataset_sha256']!=digest(dataset['cases'],dataset['rubric']):raise ValueError('Dataset digest mismatch')
    allowed={c['id'] for c in dataset['cases']};seen=set();criteria={r['id'] for r in RUBRIC}
    rows=package.get('ratings')
    if not isinstance(rows,list):raise ValueError('Expected a ratings list')
    for row in rows:
        if row['id'] not in allowed or row['id'] in seen:raise ValueError('Unknown or duplicate case')
        seen.add(row['id'])
        if set(row['labels'])!=criteria or any(v not in LABELS for v in row['labels'].values()):
            raise ValueError('Missing or invalid rubric labels')
        if not isinstance(row.get('evidence',''),str) or not isinstance(row.get('comment',''),str):
            raise ValueError('Review notes must be strings')
        if any(row['labels'][r['id']]=='yes' for r in RUBRIC if not r['positive']) and not row.get('evidence','').strip():
            raise ValueError('A claimed error needs a quotation')
    if require_complete and seen!=allowed:raise ValueError('Not all cases were reviewed')
    return rows
