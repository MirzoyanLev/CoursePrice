"""Согласованность комплектных файлов моделей и метаданных выборки."""
import joblib
from courseprice.db import Database
from courseprice.ml import FEATURES, model_info


def test_bundled_artifacts_match_training_run(environment):
    info = model_info(Database(environment[0]))
    for score in info['scores']:
        artifact = joblib.load(environment[1] / score['artifact'])
        assert artifact['dataset_hash'] == info['run']['dataset_hash']
        assert artifact['features'] == FEATURES
        assert artifact['radius'] == score['details']['residual_p90']
