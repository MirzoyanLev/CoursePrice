"""При расчетах используется модель именно выбранного запуска."""
from unittest.mock import patch
import pytest
from courseprice.db import Database
from courseprice.ml import predict, model_info


def test_mismatched_metadata_is_rejected(environment):
    db = Database(environment[0])
    run = model_info(db)['run']
    features = {'school':'Skillbox','category':'Python-разработка','duration_months':6}
    with patch('courseprice.ml.joblib.load', return_value={'dataset_hash':'other','features':[]}):
        with pytest.raises(ValueError, match='не соответствует'):
            predict(db, environment[1], 1, features, run_id=run['id'])
