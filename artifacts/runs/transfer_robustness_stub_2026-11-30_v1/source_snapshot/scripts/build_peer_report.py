"""Short new-stage report and portable pdfLaTeX source; no model calls."""
import json
from pathlib import Path
from pypdf import PdfReader
from report_utils import render_report

ROOT=Path(__file__).resolve().parents[1]


def main():
    summary=json.loads((ROOT/'artifacts/analysis/peer_controls_summary_2026-11-30.json').read_text(encoding='utf-8'))
    review=json.loads((ROOT/'artifacts/analysis/argument_review_summary_2026-11-30_v1.json').read_text(encoding='utf-8'))
    studies={s['backend']:s for s in summary['studies']}
    if set(studies)!={'bonsai','codex'} or any(s['status']!='ok' or s['completed_cases']!=60 for s in studies.values()):
        raise ValueError('Both planned pilots must be complete')
    modes={key:{r['mode']:r for r in s['by_mode']} for key,s in studies.items()}
    scores=review['reviewers'][0]['by_route']
    pages=[]
    def page(title):p=[('h1',title)];pages.append(p);return p
    def h(p,title):p.append(('h2',title))
    def text(p,value):p.append(('p',value))
    p=page('Контроль влияния собеседника')
    text(p,'Новый этап проекта, 30.11.2026. Мы проверили реакцию на сообщение собеседника при одинаковых новостях, профиле, текущей позиции и собственной истории. Исходные состояния взяты из прежнего сценария перед решениями в раундах 2 и 4, для всех шести участников.')
    h(p,'Как устроен опыт')
    text(p,'В каждом состоянии сравниваются отсутствие сообщения, постоянный партнёр, новый партнёр и перемешанный текст. Добавлен повтор промпта с новым партнёром: он показывает вариацию самой генерации. Порядок условий перемешан заранее. Восстановленные основные промпты побайтно совпали с архивными; между условиями меняется только поле сообщения.')
    text(p,'Это отдельные одношаговые ветки. Их ответы не используются в других ветках и не продолжают траекторию всей группы. В перемешанном условии числовой отправитель сохранён, а текст взят у другого участника. Такая искусственная атрибуция может менять и смысл, и признаки роли автора.')
    h(p,'Изменения позиции относительно нового партнёра')
    names={'none':'Сообщения нет','fixed':'Постоянный партнёр','shuffled':'Перемешанный текст','rotating_repeat':'Повтор того же промпта'}
    rows=[]
    for mode in names:
        b,l=modes['bonsai'][mode],modes['codex'][mode]
        rows.append([names[mode],f"{b['opinion_changes']} / {b['blocks']}",f"{l['opinion_changes']} / {l['blocks']}"])
    p.append(('table',(['Условие','bonsai API','Luna Codex'],rows,[.58,.21,.21])))
    text(p,'Числа показывают количество выбранных состояний с изменением позиции. Повтор одинакового пользовательского промпта у bonsai изменил полный ответ в '+str(modes['bonsai']['rotating_repeat']['whole_action_changes'])+' из 12 случаев, у Luna - в '+str(modes['codex']['rotating_repeat']['whole_action_changes'])+' из 12. У Luna позиция менялась и при повторе: устойчивый эффект общения по этому пилоту не выделен. Изменение формулировки не доказывает понимание аргумента; нужны дополнительные генерации.')
    h(p,'Показательный случай')
    text(p,'У bonsai учитель в раунде 4 сохранял цифровой вариант без сообщения, с постоянным и новым партнёром. Перемешанный текст изменил позицию на печатный вариант. Новости, бюджет и собственная история остались прежними. Это локальный пример зависимости ответа от текста; он не доказывает устойчивое убеждение или полезность общения в целом.')
    text(p,'Проведено по 60 новых вызовов каждого маршрута, включая повторные базовые ответы. HTTP-вызовы и CLI-вызовы учитываются раздельно; у Codex могут быть внутренние повторы. Полные промпты, ответы, планы и расход сохранены.')

    p=page('Как оценивали аргументы и что дальше')
    h(p,'Что добавлено к проверке фактов')
    text(p,'Составлена рубрика: согласованность позиции и объяснения, противоречия фактам, ошибки бюджета, выдуманные личные обстоятельства, игнорирование исправлений, необоснованные повторы и видимая реакция на конкретный довод партнёра. Для ошибки требуется цитата. Сохранение мнения и выбор дорогого варианта с признанием перерасхода сами по себе не считаются ошибкой рассуждения.')
    h(p,'Первичная оценка исторических ответов')
    text(p,'Подготовлена одинаковая выборка по 12 ответов каждого маршрута: все профили, раунды 3 и 4 старого сценария. В форме скрыты названия моделей и пути источников. Первичный просмотр ассистента отметил ошибки в '+str(scores['bonsai']['items_with_any_error'])+' из 12 ответов bonsai и '+str(scores['luna']['items_with_any_error'])+' из 12 ответов Luna. Это отдельная историческая выборка, а не разметка всех новых 120 вызовов.')
    text(p,'У bonsai обнаружены неверные сравнения стоимости. У Luna нашёлся ответ, где публичная реплика поддерживает цифровой вариант, а объяснение и отрицательная позиция - печатный. Правильные поля фактов не обнаружили бы такую несогласованность.')
    text(p,'Рубрика дорабатывалась на этой выборке. Автор уже видел часть примеров и мог узнать их по стилю. Поэтому это предварительная оценка ассистента, а не независимая человеческая проверка или честный общий рейтинг моделей. Ошибки по нескольким критериям могут относиться к одному ответу и не складываются в независимые наблюдения.')
    h(p,'Что можно передать коллеге')
    text(p,'Файл review.html из актуального пакета argument_review_2026-11-30_v2 содержит входные сведения, ответы и форму оценки. Он работает без сервера и ключа. Коллега заполняет критерии и возвращает выгруженный JSON. До завершения оценки ему не нужны ключ раскрытия моделей, первичные оценки ассистента и сводные результаты. Независимых оценок коллег пока нет.')
    h(p,'Следующие проверки')
    text(p,'Сопоставить оценки второго рецензента с первичными и разобрать расхождения. Повторить контроли на других профилях и генерациях. Добавить нейтральный текст той же длины и сообщения без самоописания роли. Следующий содержательный сценарий - передача существенного факта, который изначально известен только одному участнику: так можно проверить пользу общения как источника новых сведений.')
    text(p,'Граница вывода: один набор профилей и два состояния на участника. Все участники получают одинаковые официальные сведения, поэтому чужое мнение может не давать новой информации. Маршруты различаются историей и внешними настройками; сравнение не изолирует модель. Одна пара повторов на состояние не даёт статистической значимости.')
    text(p,'Материалы: demo/peer_controls.html; docs/PEER_CONTROLS_2026-11-30.md; artifacts/runs/peer_controls_*/; artifacts/review/argument_review_2026-11-30_v2/.')

    render_report(pages,ROOT/'reports','peer_controls_report','Контроль влияния собеседника',
        'Коллективные предпочтения | Контроль общения | 30.11.2026')
    if len(PdfReader(ROOT/'reports/peer_controls_report.pdf').pages)!=2:raise ValueError('Inspect the report pagination')
    def escape(value):
        replacements={'\\':r'\textbackslash{}','&':r'\&','%':r'\%','$':r'\$','#':r'\#','_':r'\_','{':r'\{','}':r'\}','~':r'\textasciitilde{}','^':r'\textasciicircum{}'}
        return ''.join(replacements.get(c,c) for c in str(value))
    parts=[r'\documentclass[12pt,a4paper]{article}',r'\usepackage[T2A]{fontenc}',r'\usepackage[utf8]{inputenc}',
        r'\usepackage[russian]{babel}',r'\usepackage[margin=2.3cm]{geometry}',r'\usepackage{array}',
        r'\emergencystretch=2em',r'\begin{document}']
    for elements in pages:
        for kind,value in elements:
            if kind=='h1':parts.append(r'\section{'+escape(value)+'}')
            elif kind=='h2':parts.append(r'\subsection*{'+escape(value)+'}')
            elif kind=='p':parts.extend([escape(value),''])
            elif kind=='table':
                headers,body,_=value
                parts.extend([r'\begin{center}',r'\begin{tabular}{lrr}',r'\hline',
                    ' & '.join(map(escape,headers))+r' \\ \hline'])
                parts.extend(' & '.join(map(escape,row))+r' \\' for row in body)
                parts.extend([r'\hline',r'\end{tabular}',r'\end{center}'])
    parts.append(r'\end{document}')
    (ROOT/'reports/peer_controls_report.tex').write_text('\n'.join(parts)+'\n',encoding='utf-8')
    print(json.dumps({'pdf_pages':2,'new_model_calls':0,'latex_source':'reports/peer_controls_report.tex'}))


if __name__=='__main__':main()
