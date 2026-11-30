"""Short diffusion report from completed preserved traces; no new LLM requests."""
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src.experiment import dump
from report_utils import render_report


def tex_escape(text):
    return ''.join({'\\':r'\textbackslash{}','&':r'\&','%':r'\%','$':r'\$','#':r'\#',
                    '_':r'\_','{':r'\{','}':r'\}','~':r'\textasciitilde{}','^':r'\textasciicircum{}'}.get(c,c) for c in str(text))


def main():
    summary=json.loads((ROOT/'artifacts/analysis/information_transfer_summary_2026-11-30.json').read_text(encoding='utf-8'))
    diagnostics=json.loads((ROOT/'artifacts/analysis/astra_diagnostics_comparison_2026-11-30.json').read_text(encoding='utf-8'))
    if any(s['diagnostics']['cases']!=24 or s['diagnostics']['status']!='ok' for s in diagnostics['studies']):
        raise ValueError('Need completed diagnostics')
    rows=[];detail=[];student_examples={}
    for run in summary['runs']:
        provider=run['provider'];label=provider.get('requested_model',provider.get('model','stub'))
        silent=run['conditions']['silent'];rotating=run['conditions']['rotating']
        trace=json.loads((ROOT/run['folder']/'rotating.json').read_text(encoding='utf-8'))
        student_examples[label]=[r for r in trace['rows'] if r['agent']==1 and r['round'] in (0,3)]
        rows.append([label, ' / '.join(str(x['correct_cost_agents']) for x in rotating['rounds']),
                     str(rotating['rounds'][-1]['public_cost_mentions'])+'/4',
                     str(silent['rounds'][-1]['correct_cost_agents'])+'/4'])
        detail.append(f"{label}: {silent['unaware_numeric_assertions']+rotating['unaware_numeric_assertions']} / "
                      f"{silent['unknown_citation_cases']+rotating['unknown_citation_cases']} / "
                      f"{silent['official_source_claim_without_bulletin']+rotating['official_source_claim_without_bulletin']}")
    pages=[[
        ('h1','Передача факта: Bonsai, Luna и Astra'),
        ('p','Эксперимент от 30.11.2026. Проверяем, помогает ли более сильная модель агентам получать и передавать новую информацию. Это небольшой инженерный опыт, без рейтинга моделей.'),
        ('h2','Что изменили'),
        ('p','Четыре агента Concordia выбирают цифровую или бумажную библиотеку. Бумажный вариант стоит 80; актуальную цифровую цену 144 сначала знает только библиотекарь. За три раунда каждый встречается со всеми остальными без повторов. Передаётся только публичный текст прошлого раунда; объяснение и числовые поля ответа соседям не видны.'),
        ('p','В контроле нет общения. Профили, частный бюллетень и начальные пользовательские промпты совпадают. Есть неизвестное значение null и раздельные источники official / peer / unknown. Не требуем менять мнение.'),
        ('h2','Что получилось'),
        ('table',(['Маршрут','Верная цена в поле: раунды 0 / 1 / 2 / 3','Цена в финальном тексте','Без общения: финал'],rows,[.23,.33,.22,.22])),
        ('p','В стандартных 24 диагностических задачах Astra верно заполнила факты во всех ответах, без ссылок на неизвестные записи. Bonsai и Luna ранее тоже прошли 24/24: это проверка извлечения фактов, а не доказательство равного качества рассуждений.'),
        ('p','Числовое поле и публичный текст измеряют разное. null может означать осторожность к непроверенному пересказу: это не доказывает, что агент не прочитал сообщение. Упоминание 144 тоже не доказывает понимание; это только лексическая проверка.'),
        ('p','Каждая модель порождает собственную цепочку реплик. Поэтому поздние входы отличаются между маршрутами, а разность предпочтений нельзя целиком приписать интеллекту модели. Даже при одинаковом начальном запросе генерации могут отличаться.')
    ],[
        ('h1','Выводы и следующие проверки'),
        ('h2','Пример, который объясняет проблему'),
        ('p','Bonsai к последнему раунду упоминает правильную цену в публичных текстах всех четырёх участников. Но студент и учитель оставляют digital_cost=null, поскольку не получили личный официальный бюллетень. Студент при этом сохраняет сильное предпочтение цифрового варианта. Передача текста работает; принятие пересказа, заполнение полей и пересмотр решения требуют отдельных проверок.'),
        ('p','У Astra студент меняет предпочтение с цифрового варианта на бумажный после получения цены, превышающей его бюджет. У Luna студент сохраняет выбор цифрового варианта, но признаёт превышение бюджета и источник peer. Это разные компромиссы; бюджет не задан как обязательный запрет, поэтому смена позиции сама по себе не считается более правильным ответом.'),
        ('h2','Автоматические проверки'),
        ('p','Случаи числовых утверждений до получения цены / ссылок на неполученные записи / присвоения официального источника без бюллетеня: '+ '; '.join(detail)+'. Это проверки полей, а не полная оценка аргументов.'),
        ('h2','Сложность проведения'),
        ('p','Готовые EntityAgent, ListMemory и наблюдения Concordia подходят для опыта. Сеть, синхронные раунды, видимость фактов и неизвестные значения пришлось задать самим. Подключение Astra через существующий вход Codex не потребовало нового ключа.'),
        ('p','Серии прерывались ошибками CLI; причина не установлена. Восстановление сверяет запросы побайтно и воспроизводит старые ответы локально. Родительские попытки сохранены, новые вызовы посчитаны отдельно. Это дополнительная сложность маршрута, не ошибка рассуждения модели.'),
        ('h2','Что делать дальше'),
        ('p','Оставить Astra кандидатом для контрольных запусков, Bonsai - базовым маршрутом для регрессий. Повторить низкую и высокую цену, менять первого осведомлённого и роли. Затем сравнить модели на одинаковых сохранённых сообщениях и повторить одинаковые запросы. Получить независимую оценку аргументов от коллег.'),
        ('p','Ограничения: одна цена и расстановка, зависимые ответы, разные внешние контексты API и Codex, отсутствие независимой человеческой оценки новых реплик. Запрошенный model ID Codex сохранён; точная обслужившая версия независимо не подтверждена.')
    ]]
    render_report(pages,ROOT/'reports','information_transfer_report','Передача факта и сравнение моделей','LLM opinion dynamics | 30.11.2026')
    tex=[r'\documentclass[10pt,a4paper]{article}',r'\usepackage[T2A]{fontenc}',r'\usepackage[utf8]{inputenc}',
         r'\usepackage[russian]{babel}',r'\usepackage[margin=18mm]{geometry}',r'\usepackage{tabularx,array}',
         r'\setlength{\parindent}{0pt}',r'\setlength{\parskip}{5pt}',r'\begin{document}']
    for index,page in enumerate(pages):
        if index:tex.append(r'\newpage')
        for kind,value in page:
            if kind=='h1':tex.append(r'\section*{'+tex_escape(value)+'}')
            elif kind=='h2':tex.append(r'\subsection*{'+tex_escape(value)+'}')
            elif kind=='p':tex.append(tex_escape(value)+'\n')
            elif kind=='table':
                headers,data,_=value
                tex.append(r'\begin{tabularx}{\textwidth}{|*{4}{>{\raggedright\arraybackslash}X|}}\hline')
                for cells in [headers,*data]:tex.append(' & '.join(tex_escape(c) for c in cells)+r'\\\hline')
                tex.append(r'\end{tabularx}')
    tex.append(r'\end{document}')
    (ROOT/'reports/information_transfer_report.tex').write_text('\n'.join(tex),encoding='utf-8')
    dump(ROOT/'artifacts/analysis/information_transfer_report_inputs_2026-11-30.json',
         {'summary':'artifacts/analysis/information_transfer_summary_2026-11-30.json',
          'diagnostics':'artifacts/analysis/astra_diagnostics_comparison_2026-11-30.json','table':rows,'student_examples':student_examples,
          'semantic_review':'Assistant reading of displayed examples; no independent human review of these new responses.'})


if __name__=='__main__':main()
