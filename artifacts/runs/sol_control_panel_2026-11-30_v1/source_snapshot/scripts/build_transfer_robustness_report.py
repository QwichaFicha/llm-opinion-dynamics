"""Short PDF/HTML/pdfLaTeX account of completed repeated price trajectories."""
from datetime import datetime
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src.experiment import dump
from report_utils import render_report


def fmt(x):return f'{x:+.2f}'.replace('.',',') if abs(x)>1e-9 else '0'
def tex_escape(text):
    return ''.join({'\\':r'\textbackslash{}','&':r'\&','%':r'\%','$':r'\$','#':r'\#','_':r'\_',
                    '{':r'\{','}':r'\}','~':r'\textasciitilde{}','^':r'\textasciicircum{}'}.get(c,c) for c in str(text))


def main():
    source=ROOT/'artifacts/analysis/transfer_robustness_summary_2026-11-30.json'
    summary=json.loads(source.read_text(encoding='utf-8'));table=[];paragraphs=[];repeat_rows=[];time_notes=[]
    if len(summary['studies'])!=2 or any(s['status']!='ok' or len(s['cases'])!=9 for s in summary['studies']):
        raise ValueError('Need both completed real routes')
    for study in summary['studies']:
        name='Bonsai / API' if study['backend']=='bonsai' else 'Luna / Codex'
        for holder,label in ((0,'Библиотекарь'),(1,'Студент')):
            paired=[next(c for c in study['price_contrasts'] if c['holder']==holder and c['repeat']==r) for r in (1,2)]
            table.append([name,label,*[fmt(c['mean_contrast']) for c in paired]])
        active=[c for c in study['cases'].values() if c['case']['communication']]
        counts=[c['rounds'][-1]['correct_cost_agents'] for c in active]
        positive=sum(c['mean_contrast']>1e-9 for c in study['price_contrasts'])
        changes=sum(any(abs(x)>1e-9 for x in c['opinion_changes']) for c in active)
        scope=f'{min(counts)} из 4 во всех обсуждениях' if min(counts)==max(counts) else f'от {min(counts)} до {max(counts)} из 4'
        paragraphs.append(('p',f'{name}: положительная реакция на низкую цену в {positive} из 4 пар; '
            f'изменения позиции по ходу обсуждения есть в {changes} из 8 траекторий. '
            f'Правильную цену к концу указали в числовом поле {scope}.'))
        max_difference=max(c['max_abs_final_opinion_difference'] for c in study['repeat_comparisons'])
        identical=sum(c['all_public_messages_identical'] for c in study['repeat_comparisons'])
        repeat_rows.append([name,str(identical)+' / 4',f'{max_difference:.2f}'.replace('.',',')])
        protocol=json.loads((ROOT/study['folder']/'protocol.json').read_text(encoding='utf-8'))
        execution=json.loads((ROOT/study['folder']/'execution.json').read_text(encoding='utf-8'))
        minutes=(datetime.fromisoformat(execution['finished_utc'])-datetime.fromisoformat(protocol['created_utc'])).total_seconds()/60
        time_notes.append(f'{name}: около {round(minutes)} мин., {study["new_invocation_attempts"]} запусков, ошибок попыток {len(study["errors"])}')
    bonsai=next(s for s in summary['studies'] if s['backend']=='bonsai')
    direct=sum(c['holder_initial_opinion_low_minus_high']>1e-9 for c in bonsai['price_contrasts'])
    controls=[f'{"Bonsai" if s["backend"]=="bonsai" else "Luna"}: '+str(s['cases']['silent_price44_holder1']['rounds'][-1]['correct_cost_agents'])+'/4'
              for s in summary['studies']]
    pages=[[
        ('h1','Цена, источник и повторяемость'),
        ('p','Повторная серия от 30.11.2026. Цель - проверить устойчивость реакции на новую цену при смене первого осведомлённого участника и повторе генерации. Результат относится к небольшому сценарию, а не к общему качеству моделей.'),
        ('h2','Что проверили'),
        ('p','Четыре агента Concordia: библиотекарь, студент, родитель и учитель. Цифровая библиотека стоит 44 или 144, бумажная - 80. Первым цену знает библиотекарь либо студент. По два независимых прогона каждого сочетания. После начального ответа проходят две встречи без повторения пар. Отдельный контроль без общения выполнен при цене 44 и источнике-студенте.'),
        ('h2','Реакция получателей на цену'),
        ('p','Позиция: от -1 (бумажная библиотека) до +1 (цифровая). Сравниваем сдвиг от начала к концу при 44 со сдвигом при 144. Положительный результат означает больший сдвиг к цифровому варианту при низкой цене. Среднее - по трём первоначально неосведомлённым агентам; владелец уже начинает с известной ценой и исключён.'),
        ('table',(['Маршрут','Первый осведомлённый','Повтор 1','Повтор 2'],table,[.25,.33,.21,.21])),
        *paragraphs,
        ('p',f'У Bonsai исходный выбор самого владельца бюллетеня реагирует на цену в {direct} из 4 пар. Следовательно, важно отдельно проверять обработку прямого официального сведения и чужого пересказа.'),
        ('p','Неизменное мнение само по себе не ошибка: бюджет не задан как жёсткий запрет, а потребности участников различаются.')
    ],[
        ('h1','Что означает результат'),
        ('h2','Повторы и контроль'),
        ('table',(['Маршрут','Совпали все публичные тексты между повторами','Максимальное расхождение финальной позиции'],repeat_rows,[.25,.4,.35])),
        ('p','Тексты сравниваются дословно, без оценки смысла. У Luna это новая генерация при тех же пользовательских запросах и сети; seed генерации и внешний контекст Codex не контролируются.'),
        ('p','Без общения верная цена осталась в поле у первого владельца: '+ '; '.join(controls)+'. Это проверка видимости факта, а не контроль для каждой ячейки матрицы.'),
        ('h2','Ограничение измерения'),
        ('p','Поле digital_cost смешивает «мне сообщили число» и «я считаю его подтверждённым». null после пересказа не доказывает, что сообщение не прочитано. Нужны отдельные reported_cost и verified_cost; передача текста, уверенность и выбор измеряются раздельно.'),
        ('p','Смена владельца меняет также роль, путь передачи и текст. Изолированный эффект доверия к профессии здесь не измерен. Два повтора, одна сеть и зависимые ответы не дают статистического рейтинга. Независимой человеческой оценки новых реплик нет.'),
        ('h2','Сложность проведения'),
        ('p','Добавлены параметры владельца и числа встреч. Запуск прост; основная сложность - проверка утечек, сравнимости входов, доставки и учёта повторов. План и исходники записаны до вызовов, анализ дорабатывался после первых ответов. Внешней предварительной регистрации нет.'),
        ('p','Наблюдаемое время всей серии с ожиданиями: '+ '; '.join(time_notes)+'. Запуски CLI не равны гарантированному числу серверных инференсов.'),
        ('h2','Следующие шаги'),
        ('p','Уточнить схему «пересказ / подтверждённый факт» и явно определить статус бюджета. Проверить эту правку на одинаковых сохранённых сообщениях. Затем получить независимую разметку аргументов и вернуться к шести агентам с несколькими сетями и расстановками ролей.')
    ]]
    render_report(pages,ROOT/'reports','transfer_robustness_report','Повторная проверка реакции на цену','LLM opinion dynamics | 30.11.2026')
    tex=[r'\documentclass[10pt,a4paper]{article}',r'\usepackage[T2A]{fontenc}',r'\usepackage[utf8]{inputenc}',r'\usepackage[russian]{babel}',
         r'\usepackage[margin=18mm]{geometry}',r'\usepackage{tabularx,array}',r'\setlength{\parindent}{0pt}',r'\setlength{\parskip}{5pt}',r'\begin{document}']
    for index,page in enumerate(pages):
        if index:tex.append(r'\newpage')
        for kind,value in page:
            if kind in ('h1','h2'):tex.append(('\\section*{' if kind=='h1' else '\\subsection*{')+tex_escape(value)+'}')
            elif kind=='p':tex.append(tex_escape(value)+'\n')
            elif kind=='table':
                headers,rows,_=value
                tex.append(r'\begin{tabularx}{\textwidth}{|*{'+str(len(headers))+r'}{>{\raggedright\arraybackslash}X|}}\hline')
                for cells in [headers,*rows]:tex.append(' & '.join(tex_escape(c) for c in cells)+r'\\\hline')
                tex.append(r'\end{tabularx}')
    tex.append(r'\end{document}');(ROOT/'reports/transfer_robustness_report.tex').write_text('\n'.join(tex),encoding='utf-8')
    dump(ROOT/'artifacts/analysis/transfer_robustness_report_inputs_2026-11-30.json',{'summary':source.relative_to(ROOT).as_posix(),
        'price_table':table,'repeat_table':repeat_rows,'interpretation':'Assistant exploratory interpretation; no independent human ratings.'})


if __name__=='__main__':main()
