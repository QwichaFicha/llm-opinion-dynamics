"""Validate ratings before unblinding, then aggregate descriptive rubric counts."""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src.argument_review import RUBRIC,validate_ratings
from src.experiment import dump


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset',type=Path,required=True)
    parser.add_argument('--key',type=Path,required=True)
    parser.add_argument('--ratings',type=Path,nargs='+',required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():raise FileExistsError('Choose a new summary file')
    dataset=json.loads(args.dataset.read_text(encoding='utf-8'))
    packages=[json.loads(p.read_text(encoding='utf-8')) for p in args.ratings]
    seen_reviewers=set()
    for package in packages:
        validate_ratings(package,dataset)
        reviewer=package.get('reviewer')
        if not isinstance(reviewer,str) or not reviewer or reviewer in seen_reviewers:raise ValueError('A distinct reviewer alias is required')
        seen_reviewers.add(reviewer)
    key=json.loads(args.key.read_text(encoding='utf-8'))
    if key['dataset_sha256']!=dataset['dataset_sha256']:raise ValueError('Wrong unblinding key')
    reviews=[]
    for package in packages:
        ratings=package['ratings'];groups={}
        for row in ratings:groups.setdefault(key['key'][row['id']]['backend'],[]).append(row)
        by_route={}
        for backend,rows in groups.items():
            criteria={}
            for criterion in RUBRIC:
                counts={label:sum(r['labels'][criterion['id']]==label for r in rows) for label in ('yes','no','uncertain','not_applicable')}
                criteria[criterion['id']]={**counts,'meaning':'positive observed engagement' if criterion['positive'] else 'error flag'}
            by_route[backend]={'items':len(rows),'items_with_any_error':sum(any(r['labels'][c['id']]=='yes' for c in RUBRIC if not c['positive']) for r in rows),
                'criteria':criteria}
        reviews.append({'reviewer':package['reviewer'],'method':package.get('method','unspecified'),
            'reviewer_limitations':package.get('limitations'),'completed_items':len(ratings),'by_route':by_route})
    result={'date':'2026-11-30','dataset_sha256':dataset['dataset_sha256'],'reviewers':reviews,
        'note':'Counts depend on the rubric, sample and reviewer. An assistant initial review is not independent human validation. Do not pool repeated ratings as independent items. No significance test.'}
    dump(args.output,result);print(json.dumps(result,ensure_ascii=True,indent=2))


if __name__=='__main__':main()
