"""Выбор модели использует CV, а не показатели отложенной выборки."""
from courseprice.db import Database
from courseprice.ml import model_info


def test_seed_model_selection_and_test_sample_consistency(environment):
    result = model_info(Database(environment[0]))
    run, scores = result['run'],result['scores']
    assert run['best_name'] == min(scores,key=lambda score:score['cv_mae'])['name']
    baseline = scores[0]['details']['course_ids']
    assert len(baseline) == run['test_count']
    assert all(score['details']['course_ids']==baseline for score in scores)
